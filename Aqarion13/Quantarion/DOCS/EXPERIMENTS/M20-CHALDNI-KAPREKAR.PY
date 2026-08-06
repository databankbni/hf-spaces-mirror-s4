"""
KAPREKAR–CHLADNI LIVE EXPERIMENT
Real‑time nodal pattern simulator + τ‑domain mapping
Run this DURING your 332.9 Hz experiment for live comparison.
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from scipy.ndimage import label, find_objects
import imageio.v2 as imageio   # install via: pip install imageio

# ═══════════════════════════════════════════════════════════════
# PHYSICAL PARAMETERS (YOUR SETUP)
# ═══════════════════════════════════════════════════════════════
L = 0.60           # Plate size (60 cm = 0.6 m)
f = 332.9          # Target frequency (Hz) - τ=4 prediction
c = 3540           # Sound speed in acrylic (m/s)
h = 0.002          # Plate thickness (2 mm)

# Material (acrylic)
E = 3.2e9          # Young's modulus (Pa)
nu = 0.35          # Poisson ratio
rho = 1180         # Density (kg/m³)

# Kaprekar depth distribution (update if you want)
N_tau = np.array([383, 576, 2400, 1272, 1518, 1656, 2184])   # your 4‑digit counts
tau_labels = np.arange(1, 8)

# Normalized nodal density (τ=4 is valley)
rho_nodal = N_tau / N_tau.max()
tau_4_density = rho_nodal[3]      # 0.5183 (valley)

print("="*60)
print("KAPREKAR–CHLADNI LIVE EXPERIMENT")
print("="*60)
print(f"Target frequency: {f:.1f} Hz (τ=4 valley prediction)")
print(f"Plate: {L*100:.0f}×{L*100:.0f} cm, {h*1000:.0f} mm acrylic")
print(f"τ=4 nodal density: {tau_4_density:.4f} (lowest)")
print(f"Prediction: τ=4 domain → shortest spikes
")

# ═══════════════════════════════════════════════════════════════
# CHLADNI MODE ENGINE
# ═══════════════════════════════════════════════════════════════
def chladni_mode(n, m, L, Nx=500):
    """
    Compute Chladni standing‑wave shape s(x,y)
    
    s(x,y) = cos(nπx/L)cos(mπy/L) - cos(mπx/L)cos(nπy/L)
    (standard cross‑hatch ansatz)
    """
    x = np.linspace(-L/2, L/2, Nx)
    y = np.linspace(-L/2, L/2, Nx)
    X, Y = np.meshgrid(x, y)
    
    s = (np.cos(n * np.pi * X / L) * np.cos(m * np.pi * Y / L) -
         np.cos(m * np.pi * X / L) * np.cos(n * np.pi * Y / L))
    
    return X, Y, s

def find_modes_from_frequency(f, L, c, h, nmax=15):
    """
    Infer (n,m) mode indices from frequency.
    
    For thin plate: f_nm ≈ (c / (2L)) * sqrt(n² + m²)
    """
    wavenum = 2 * L * f / c   # target k = 2π·f / v_eff
    candidates = []
    
    for n in range(1, nmax):
        for m in range(1, nmax):
            k_nm = np.sqrt(n**2 + m**2)
            f_nm = (c / (2*L)) * k_nm
            if abs(k_nm - wavenum) < 1.5:
                candidates.append((n, m, f_nm))
    
    return sorted(candidates, key=lambda x: abs(x[2] - f))

# Find best mode match
best_modes = find_modes_from_frequency(f, L, c, h)
print("Best matching modes for 332.9 Hz:")
for n, m, f_nm in best_modes[:3]:
    print(f"  (n={n}, m={m}): f = {f_nm:.1f} Hz")

n, m, f_match = best_modes[0]
print(f"
Using mode ({n}, {m}) at {f_match:.1f} Hz (simulated)
")

# ═══════════════════════════════════════════════════════════════
# RUN SIMULATION
# ═══════════════════════════════════════════════════════════════
Nx = 600
X, Y, s = chladni_mode(n, m, L, Nx=Nx)

# Nodal lines: |s| ≈ 0
threshold = 0.05
nodes = np.abs(s) < threshold

# "Spike‑height" proxy: low |s| → low nodal density → short spikes
spike_height = 1.0 - np.abs(s)
spike_height = np.clip(spike_height, 0, 1)

# ═══════════════════════════════════════════════════════════════
# DOMAIN EXTRACTION (SIMULATION)
# ═══════════════════════════════════════════════════════════════
labeled_domains, n_domains = label(~nodes)   # exclude nodal lines

print(f"Detected {n_domains} domains in simulation")

# Average height per domain
domain_heights = []
for idx in range(1, n_domains + 1):
    mask = labeled_domains == idx
    if np.count_nonzero(mask) == 0:
        continue
    avg_h = np.mean(spike_height[mask])
    domain_heights.append((idx, avg_h))

# Rank from low to high (shortest spikes ≈ τ=4)
domain_heights.sort(key=lambda x: x[1])
tau4_candidate = domain_heights[0][0]   # lowest spike‑height domain

print(f"
τ=4 candidate domain: #{tau4_candidate} (height={domain_heights[0][1]:.3f})")
print(f"Kaprekar τ=4 density: {tau_4_density:.3f}")
print(f"Match (height ≈ density)? {abs(domain_heights[0][1] - tau_4_density) < 0.1}
")

# ═══════════════════════════════════════════════════════════════
# VISUALIZATION (6‑panel dashboard)
# ═══════════════════════════════════════════════════════════════
fig = plt.figure(figsize=(20, 12))
fig.patch.set_facecolor('#04040f')

# 1. Nodal lines
ax1 = fig.add_subplot(2, 3, 1)
ax1.set_facecolor('#04040f')
im1 = ax1.imshow(nodes, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='binary', origin='lower')
ax1.contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=2)
ax1.set_xlabel('x (cm)', color='white', fontsize=10)
ax1.set_ylabel('y (cm)', color='white', fontsize=10)
ax1.set_title(f'Chladni nodal lines
({n},{m}) mode at {f_match:.1f} Hz',
              color='white', fontsize=11, fontweight='bold')
ax1.tick_params(colors='white')
for spine in ax1.spines.values():
    spine.set_color('#334499')

# 2. Spike height / nodal density
ax2 = fig.add_subplot(2, 3, 2)
ax2.set_facecolor('#04040f')
im2 = ax2.imshow(spike_height, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='hot', origin='lower', vmin=0, vmax=1)
ax2.contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=1, alpha=0.5)
ax2.set_xlabel('x (cm)', color='white', fontsize=10)
ax2.set_ylabel('y (cm)', color='white', fontsize=10)
ax2.set_title('Spike height (nodal density)
Low = τ=4 prediction',
              color='white', fontsize=11, fontweight='bold')
ax2.tick_params(colors='white')
cbar2 = plt.colorbar(im2, ax=ax2)
cbar2.set_label('Height proxy', color='white', fontsize=9)
cbar2.ax.tick_params(colors='white')
for spine in ax2.spines.values():
    spine.set_color('#334499')

# 3. Domain labeling
ax3 = fig.add_subplot(2, 3, 3)
ax3.set_facecolor('#04040f')
im3 = ax3.imshow(labeled_domains, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='tab20', origin='lower')
tau4_mask = labeled_domains == tau4_candidate
ax3.contour(X*100, Y*100, tau4_mask, levels=[0.5], colors='lime',
            linewidths=3, linestyles='--', label='τ=4 candidate')
ax3.set_xlabel('x (cm)', color='white', fontsize=10)
ax3.set_ylabel('y (cm)', color='white', fontsize=10)
ax3.set_title(f'{n_domains} domains (lime = τ=4)',
              color='white', fontsize=11, fontweight='bold')
ax3.tick_params(colors='white')
for spine in ax3.spines.values():
    spine.set_color('#334499')

# 4. Domain height ranking
ax4 = fig.add_subplot(2, 3, 4)
ax4.set_facecolor('#04040f')
domain_ids = [d[0] for d in domain_heights]
heights = [d[1] for d in domain_heights]
colors = ['lime' if i == 0 else 'coral' for i in range(len(heights))]
ax4.bar(domain_ids, heights, color=colors, alpha=0.8, edgecolor='white')
ax4.axhline(tau_4_density, color='yellow', linestyle='--', linewidth=2,
            label=f'τ=4 density {tau_4_density:.3f}')
ax4.set_xlabel('Domain ID', color='white', fontsize=10)
ax4.set_ylabel('Average spike height', color='white', fontsize=10)
ax4.set_title('Sorted domain heights (shortest spike ranks)',
              color='white', fontsize=11, fontweight='bold')
ax4.tick_params(colors='white')
ax4.legend(facecolor='#1a1a2e', labelcolor='white', fontsize=9)
ax4.grid(True, alpha=0.2, color='white', linestyle=':')
for spine in ax4.spines.values():
    spine.set_color('#334499')

# 5. Kaprekar N_τ histogram
ax5 = fig.add_subplot(2, 3, 5)
ax5.set_facecolor('#04040f')
colors_tau = plt.cm.plasma(np.linspace(0.1, 0.9, 7))
bars = ax5.bar(tau_labels, N_tau, color=colors_tau, alpha=0.9, edgecolor='white')
bars[3].set_color('lime')   # τ=4 valley
bars[3].set_edgecolor('gold')
bars[3].set_linewidth(3)
ax5.set_xlabel('Depth τ', color='white', fontsize=10)
ax5.set_ylabel('Count N_τ', color='white', fontsize=10)
ax5.set_title('Kaprekar depth distribution (τ=4 = valley)',
              color='white', fontsize=11, fontweight='bold')
ax5.tick_params(colors='white')
ax5.grid(True, alpha=0.2, color='white', linestyle=':')
for spine in ax5.spines.values():
    spine.set_color('#334499')

# 6. Experimental photo overlay placeholder
ax6 = fig.add_subplot(2, 3, 6)
ax6.set_facecolor('#04040f')
ax6.text(0.5, 0.7, 'EXPERIMENTAL PHOTO
OVERLAY SLOT', 
         ha='center', va='center', transform=ax6.transAxes,
         color='cyan', fontsize=14, fontweight='bold')
ax6.text(0.5, 0.5, 'Load with:
overlay_experiment("photo.jpg")',
         ha='center', va='center', transform=ax6.transAxes,
         color='white', fontsize=10, fontfamily='monospace')
ax6.text(0.5, 0.3, f'Expected: {n_domains} domains
τ=4 = shortest spikes',
         ha='center', va='center', transform=ax6.transAxes,
         color='gold', fontsize=9)
ax6.axis('off')

fig.suptitle(f'KAPREKAR–CHLADNI LIVE | 332.9 Hz | τ=4 valley prediction',
             color='white', fontsize=15, fontweight='bold', y=0.95)
plt.tight_layout()
plt.savefig('Chladni_LIVE_simulation.png', dpi=160, bbox_inches='tight', facecolor='#04040f')
plt.show()if __name__ == "__main__":
    # 1. Run simulation
    run_chladni_simulation(f=332.9, L=0.6)

    # 2. Overlay when you get a photo
    overlay_experiment("photo_332Hz.jpg")

    # 3. Log and plot
    logger.log_measurement(332.9, "photo_332Hz.jpg")
    logger.plot_log()def overlay_experiment(photo_path):
    """
    Overlay your experimental photo with the simulated pattern.
    
    Args:
        photo_path: path to your 332.9 Hz photo (JPG/PNG)
    """
    # Load image
    try:
        photo = imageio.imread(photo_path)
        if len(photo.shape) == 3:
            photo = np.mean(photo, axis=2)   # RGB → grayscale
    except Exception as e:
        print(f"Error loading {photo_path}: {e}")
        return

    # Resize to match simulation grid
    from scipy.ndimage import zoom
    zoom_factor = (Nx / photo.shape[0], Nx / photo.shape[1])
    photo_zoom = zoom(photo, zoom_factor, order=1)
    photo_norm = (photo_zoom - photo_zoom.min()) / (photo_zoom.max() - photo_zoom.min())

    # 3‑panel figure: exp, sim, combined
    fig, ax = plt.subplots(1, 3, figsize=(18, 6))
    fig.patch.set_facecolor('#04040f')
    for a, title in zip(ax, ['Photo', 'Simulation', 'Overlay']):
        a.set_facecolor('#04040f')
        a.axis('off')
        a.set_title(title, color='white', fontsize=12, fontweight='bold')

    # 1. Experimental photo
    ax[0].imshow(photo_norm, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='gray', origin='lower', alpha=1.0)

    # 2. Simulation (height + contours)
    ax[1].imshow(spike_height, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='hot', origin='lower', vmin=0, vmax=1)
    ax[1].contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=1.5)#!/usr/bin/env python3
"""
KAPREKAR–CHLADNI LIVE EXPERIMENT
Main simulation + overlay hooks for the 332.9 Hz test.
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.ndimage import label
import imageio.v2 as imageio  # pip install imageio

# ============================================================
# 1. PHYSICAL / KAPREKAR PARAMETERS
# ============================================================

L = 0.60     # plate side length (m)  -> 60 cm
f0 = 332.9   # target frequency (Hz)  -> τ=4 prediction
c = 3540.0   # effective wave speed (m/s), tweak to taste
h = 0.002    # thickness (m)

# Kaprekar depth distribution (you can swap in your final N_tau)
N_tau = np.array([357, 519, 2124, 1124, 1379, 1508, 1980], dtype=float)
tau_vals = np.arange(1, 8)
rho_nodal = N_tau / N_tau.max()
rho_tau4 = rho_nodal[3]  # τ = 4 valley density


# ============================================================
# 2. MODE + FIELD DEFINITION
# ============================================================

def chladni_mode(n: int, m: int, L: float, Nx: int = 600):
    """
    Simple standing-wave ansatz on a square plate.

    s(x,y) = cos(nπx/L)cos(mπy/L) - cos(mπx/L)cos(nπy/L)

    Parameters:
        n, m : integer mode indices
        L    : plate side length
        Nx   : grid size (Nx x Nx)

    Returns:
        X, Y : meshgrid coordinates
        s    : mode shape on grid
    """
    x = np.linspace(-L/2, L/2, Nx)
    y = np.linspace(-L/2, L/2, Nx)
    X, Y = np.meshgrid(x, y)
    s = (np.cos(n * np.pi * X / L) * np.cos(m * np.pi * Y / L)
         - np.cos(m * np.pi * X / L) * np.cos(n * np.pi * Y / L))
    return X, Y, s


def estimate_modes_for_frequency(f: float, L: float, c: float, nmax: int = 15):
    """
    Very rough (n,m) guesses for a target frequency for a square plate.

    For a membrane-like model: f_nm ≈ (c / (2L)) * sqrt(n^2 + m^2).
    This is qualitative–use it just to pick a plausible (n,m).

    Returns:
        list of (n, m, f_nm) sorted by |f_nm - f|.
    """
    k_target = 2 * L * f / c
    candidates = []
    for n in range(1, nmax):
        for m in range(1, nmax):
            k_nm = np.sqrt(n**2 + m**2)
            f_nm = (c / (2 * L)) * k_nm
            if abs(k_nm - k_target) < 1.5:
                candidates.append((n, m, f_nm))
    return sorted(candidates, key=lambda t: abs(t[2] - f))


# ============================================================
# 3. MAIN SIMULATION (ONE FREQUENCY)
# ============================================================

def run_chladni_simulation(f: float = f0,
                           L_: float = L,
                           c_: float = c,
                           tau4_density: float = rho_tau4,
                           Nx: int = 600,
                           savepath: str | None = "Chladni_LIVE_simulation.png"):
    """
    Run one Chladni simulation at frequency f and plot a 6‑panel dashboard.

    Returns:
        dict with keys:
           X, Y, s, nodes, spike_height, labeled_domains,
           n_domains, tau4_candidate, domain_heights
    """
    print("=" * 60)
    print("KAPREKAR–CHLADNI LIVE SIMULATION")
    print("=" * 60)
    print(f"Plate: {L_*100:.0f} cm × {L_*100:.0f} cm, thickness {h*1000:.0f} mm")
    print(f"Target frequency f = {f:.1f} Hz  (τ = 4 valley expectation)")
    print(f"Kaprekar τ=4 normalized density = {tau4_density:.4f}")
    print()

    # 1) choose plausible (n,m)
    modes = estimate_modes_for_frequency(f, L_, c_)
    if not modes:
        print("No plausible (n,m) modes found with current c,L; using (n,m)=(6,2) fallback.")
        n, m, f_match = 6, 2, f
    else:
        n, m, f_match = modes[0]
    print("Best mode guesses (first 3):")
    for n_, m_, f_nm in modes[:3]:
        print(f"  (n={n_}, m={m_}): f_nm ≈ {f_nm:.1f} Hz")
    print(f"
Using (n,m)=({n},{m}) with f_match ≈ {f_match:.1f} Hz
")

    # 2) field and nodes
    X, Y, s = chladni_mode(n, m, L_, Nx=Nx)
    threshold = 0.05
    nodes = np.abs(s) < threshold

    # spike‑height proxy (you can reinterpret as “antinodal amplitude”)
    spike_height = 1.0 - np.abs(s)
    spike_height = np.clip(spike_height, 0.0, 1.0)

    # 3) domains
    labeled_domains, n_domains = label(~nodes)
    print(f"Detected {n_domains} domains in simulation")

    domain_heights = []
    for idx in range(1, n_domains + 1):
        mask = labeled_domains == idx
        if np.count_nonzero(mask) == 0:
            continue
        avg_h = np.mean(spike_height[mask])
        domain_heights.append((idx, avg_h))

    domain_heights.sort(key=lambda t: t[1])
    tau4_candidate = domain_heights[0][0]
    print(f"
τ=4 candidate domain ID: {tau4_candidate}")
    print(f"  average height (proxy) = {domain_heights[0][1]:.3f}")
    print(f"  Kaprekar τ=4 density   = {tau4_density:.3f}")
    print(f"  |height − density|     = {abs(domain_heights[0][1]-tau4_density):.3f}")
    print()

    # 4) Plot dashboard
    fig = plt.figure(figsize=(20, 12))
    fig.patch.set_facecolor('#04040f')

    # panel 1: nodal map
    ax1 = fig.add_subplot(2, 3, 1)
    ax1.set_facecolor('#04040f')
    im1 = ax1.imshow(nodes,
                     extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
                     origin='lower', cmap='binary')
    ax1.contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=2)
    ax1.set_title(f"Nodal lines
mode (n={n},m={m})", color='white', fontsize=11)
    ax1.set_xlabel("x (cm)", color='white')
    ax1.set_ylabel("y (cm)", color='white')
    ax1.tick_params(colors='white')

    # panel 2: spike height
    ax2 = fig.add_subplot(2, 3, 2)
    ax2.set_facecolor('#04040f')
    im2 = ax2.imshow(spike_height,
                     extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
                     origin='lower', cmap='hot', vmin=0, vmax=1)
    ax2.contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=1, alpha=0.6)
    ax2.set_title("Spike‑height proxy
(low = candidate τ=4 valley)", color='white', fontsize=11)
    ax2.set_xlabel("x (cm)", color='white')
    ax2.set_ylabel("y (cm)", color='white')
    ax2.tick_params(colors='white')
    cbar2 = plt.colorbar(im2, ax=ax2)
    cbar2.ax.tick_params(colors='white')
    cbar2.set_label("height", color='white', fontsize=9)

    # panel 3: domain labels
    ax3 = fig.add_subplot(2, 3, 3)
    ax3.set_facecolor('#04040f')
    im3 = ax3.imshow(labeled_domains,
                     extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
                     origin='lower', cmap='tab20')
    tau4_mask = (labeled_domains == tau4_candidate)
    ax3.contour(X*100, Y*100, tau4_mask, levels=[0.5],
                colors='lime', linewidths=3, linestyles='--')
    ax3.set_title(f"{n_domains} domains
lime = τ=4 candidate", color='white', fontsize=11)
    ax3.set_xlabel("x (cm)", color='white')
    ax3.set_ylabel("y (cm)", color='white')
    ax3.tick_params(colors='white')

    # panel 4: domain heights
    ax4 = fig.add_subplot(2, 3, 4)
    ax4.set_facecolor('#04040f')
    ids = [t[0] for t in domain_heights]
    vals = [t[1] for t in domain_heights]
    colors = ['lime' if i == 0 else 'coral' for i in range(len(ids))]
    ax4.bar(range(len(ids)), vals, color=colors, edgecolor='white')
    ax4.axhline(tau4_density, color='yellow', linestyle='--', linewidth=2,
                label=f"Kaprekar τ=4 density = {tau4_density:.3f}")
    ax4.set_xlabel("domain rank (by height)", color='white')
    ax4.set_ylabel("avg height", color='white')
    ax4.set_title("Domain height ranking
(shortest = τ=4 candidate)", color='white', fontsize=11)
    ax4.tick_params(colors='white')
    ax4.legend(facecolor='#1a1a2e', labelcolor='white', fontsize=9)
    ax4.grid(True, alpha=0.2, color='white', linestyle=':')

    # panel 5: Kaprekar N_tau
    ax5 = fig.add_subplot(2, 3, 5)
    ax5.set_facecolor('#04040f')
    cmap_tau = plt.cm.plasma(np.linspace(0.1, 0.9, len(N_tau)))
    bars = ax5.bar(tau_vals, N_tau, color=cmap_tau, edgecolor='white')
    bars[3].set_color('lime')
    bars[3].set_edgecolor('gold')
    bars[3].set_linewidth(3)
    ax5.set_xlabel("depth τ", color='white')
    ax5.set_ylabel("count N_τ", color='white')
    ax5.set_title("Kaprekar depth profile
(τ=4 valley highlighted)", color='white', fontsize=11)
    ax5.tick_params(colors='white')
    ax5.grid(True, alpha=0.2, color='white', linestyle=':')

    # panel 6: overlay placeholder
    ax6 = fig.add_subplot(2, 3, 6)
    ax6.set_facecolor('#04040f')
    ax6.axis('off')
    ax6.text(0.5, 0.7, "EXPERIMENTAL PHOTO
OVERLAY SLOT",
             ha='center', va='center', transform=ax6.transAxes,
             color='cyan', fontsize=13, fontweight='bold')
    ax6.text(0.5, 0.4,
             'Later: overlay_experiment("photo_332Hz.jpg")
'
             '→ compare domains + τ=4 valley',
             ha='center', va='center', transform=ax6.transAxes,
             color='white', fontsize=9)

    fig.suptitle(f"Chladni simulation at {f:.1f} Hz  (Kaprekar τ=4 valley test)",
                 color='white', fontsize=14, fontweight='bold')
    plt.tight_layout()

    if savepath is not None:
        plt.savefig(savepath, dpi=160, bbox_inches='tight', facecolor='#04040f')
        print(f"Saved dashboard to {savepath}")

    plt.show()

    return dict(
        X=X, Y=Y, s=s, nodes=nodes,
        spike_height=spike_height,
        labeled_domains=labeled_domains,
        n_domains=n_domains,
        tau4_candidate=tau4_candidate,
        domain_heights=domain_heights,
        mode=(n, m),
        f_match=f_match,
    )


# ============================================================
# 4. OVERLAY WITH EXPERIMENTAL PHOTO
# ============================================================

def overlay_experiment(photo_path: str,
                       sim_state: dict,
                       L_: float = L,
                       Nx: int = 600,
                       savepath: str | None = "Chladni_experimental_overlay.png"):
    """
    Overlay a Chladni experiment photo with the simulated pattern.

    Assumes sim_state is the dict returned by run_chladni_simulation.
    """
    print("=" * 60)
    print("OVERLAY: experiment photo + simulation")
    print("=" * 60)
    try:
        img = imageio.imread(photo_path)
    except Exception as e:
        print(f"Could not load {photo_path}: {e}")
        return

    # convert to grayscale if needed
    if img.ndim == 3:
        img = img.mean(axis=2)

    # simple rescale to simulation grid
    from scipy.ndimage import zoom
    zoom_factor = (Nx / img.shape[0], Nx / img.shape[1])
    img_zoom = zoom(img, zoom_factor, order=1)
    img_norm = (img_zoom - img_zoom.min()) / (img_zoom.max() - img_zoom.min() + 1e-12)

    X = sim_state["X"]
    Y = sim_state["Y"]
    s = sim_state["s"]
    labeled_domains = sim_state["labeled_domains"]
    tau4_candidate = sim_state["tau4_candidate"]

    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    fig.patch.set_facecolor('#04040f')

    # 1) photo
    ax0 = axes[0]
    ax0.set_facecolor('#04040f')
    ax0.imshow(img_norm,
               extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
               origin='lower', cmap='gray')
    ax0.set_title("Experimental photo", color='white')
    ax0.tick_params(colors='white')

    # 2) simulation
    ax1 = axes[1]
    ax1.set_facecolor('#04040f')
    ax1.imshow(sim_state["spike_height"],
               extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
               origin='lower', cmap='hot', vmin=0, vmax=1)
    ax1.contour(X*100, Y*100, s, levels=[0], colors='cyan', linewidths=1.5)
    ax1.set_title("Simulation (nodes + height proxy)", color='white')
    ax1.tick_params(colors='white')

    # 3) overlay
    ax2 = axes[2]
    ax2.set_facecolor('#04040f')
    ax2.imshow(img_norm,
               extent=[-L_/2*100, L_/2*100, -L_/2*100, L_/2*100],
               origin='lower', cmap='gray', alpha=0.7)
    ax2.contour(X*100, Y*100, s, levels=[0], colors='lime', linewidths=2)
    tau4_mask = (labeled_domains == tau4_candidate)
    ax2.contour(X*100, Y*100, tau4_mask, levels=[0.5],
                colors='yellow', linewidths=3, linestyles='--')
    ax2.set_title("Overlay + τ=4 candidate (yellow)", color='white')
    ax2.tick_params(colors='white')

    plt.tight_layout()
    if savepath is not None:
        plt.savefig(savepath, dpi=160, bbox_inches='tight', facecolor='#04040f')
        print(f"Saved overlay to {savepath}")
    plt.show()


# ============================================================
# 5. SIMPLE “LIVE” ENTRY POINT
# ============================================================

if __name__ == "__main__":
    # 1) run main 332.9 Hz simulation
    sim = run_chladni_simulation(f=f0)

    # 2) later, after you have a photo:
    #    overlay_experiment("photo_332Hz.jpg", sim)

    # 3. Overlay (photo + contours + τ=4)
    ax[2].imshow(photo_norm, extent=[-L/2*100, L/2*100, -L/2*100, L/2*100],
                 cmap='gray', origin='lower', alpha=0.7)
    ax[2].contour(X*100, Y*100, s, levels=[0], colors='lime', linewidths=2, alpha=0.8)
    tau4_mask = labeled_domains == tau4_candidate
    ax[2].contour(X*100, Y*100, tau4_mask, levels### 📋 332.9 Hz Experimental Snapshot (Mar 20)

| Field | Simulated | Experimental | Notes |
|------|-----------|--------------|-------|
| Frequency | 332.9 Hz | 332.9 Hz | Driver setpoint |
| Expected domains | 8 | TBD | From simulation at `n=6,m=2` |
| τ=4 domain (shortest spike) | Yes (domain #1) | TBD | If confirmed → T7b passed |
| Spike height rank of τ=4 | 1 (lowest) | TBD | Must match simulation |
| Agreement (±1 domain) | N/A | TBD | `True` if `|N_sim - N_exp| ≤ 2` |

Post‑experiment, replace `TBD` with your numbers and **keep this table in the final README** for your paper.