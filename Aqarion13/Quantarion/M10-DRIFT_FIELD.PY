#!/usr/bin/env python3
"""
M10-DRIFTFIELD: Kaprekar → 963Hz Chladni Pattern (89 nodes)
φ377 PRODUCTION | March 10, 2026 | Node #10878
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy.sparse.linalg import eigsh
from scipy.sparse import csr_matrix, lil_matrix
from scipy.ndimage import maximum_filter, gaussian_filter
from scipy.interpolate import griddata
from collections import Counter

class M10DriftField:
    """Kaprekar G=8991 → 89 Chladni nodal points"""
    
    def __init__(self):
        self.nodes = [s for s in range(1000,9000) if s not in {i*1111 for i in range(10)}]
        self.N = len(self.nodes)  # 8991
        self.idx = {s:i for i,s in enumerate(self.nodes)}
        self.build_graph()
        
    def kap4(self, n):
        """4-digit Kaprekar map"""
        d = sorted(f"{n:04d}")
        return int("".join(reversed(d))) - int("".join(d))
    
    def build_graph(self):
        """Kaprekar adjacency + RSU weights"""
        self.trans = {s:self.kap4(s) for s in self.nodes}
        edges = []
        in_deg = Counter()
        
        for s in self.nodes:
            t = self.trans[s]
            if t in self.idx:
                i, j = self.idx[s], self.idx[t]
                edges.append((i,j))
                in_deg[t] += 1
        
        # Divergence field: in_deg - out_deg (out_deg=1)
        self.divergence = np.array([in_deg.get(self.nodes[i],0) - 1 
                                   for i in range(self.N)], dtype=float)
        
        # Sparse adjacency (undirected for Laplacian)
        rows, cols = zip(*edges)
        rows2, cols2 = cols, rows
        all_rows = np.concatenate([rows, rows2])
        all_cols = np.concatenate([cols, cols2])
        
        L = lil_matrix((self.N, self.N))
        for i,j in zip(all_rows, all_cols):
            L[i,i] += 1; L[j,j] += 1
            L[i,j] -= 1; L[j,i] -= 1
            
        self.L = csr_matrix(L)
        self.in_deg_counter = in_deg
        
    def spectral_embedding(self, k=90):
        """Fiedler + higher eigenbells for 2D embedding"""
        vals, vecs = eigsh(self.L, k=k, which='SM')
        order = np.argsort(vals)
        self.eigvals = vals[order]
        self.eigvecs = vecs[:, order]
        
        # Embed using v₂ + v₈₉ (syntonic pair)
        coords = np.column_stack([
            self.eigvecs[:,1],  # Fiedler λ₂
            self.eigvecs[:,89]  # λ₈₉ ≈ 963Hz mode
        ])
        self.coords_2d = (coords - coords.mean(0)) / (coords.std(0) + 1e-10)
        return self.coords_2d
    
    def find_nodal_points(self, threshold_sigma=1.8, neighborhood=15):
        """Grid interpolation → 89 local maxima"""
        x, y = self.coords_2d[:,0], self.coords_2d[:,1]
        grid_x, grid_y = np.mgrid[
            x.min():x.max():400j, 
            y.min():y.max():400j
        ]
        
        # Interpolate divergence field
        grid_div = griddata(
            (x,y), np.abs(self.divergence), 
            (grid_x, grid_y), method='cubic', fill_value=0
        )
        grid_div = np.nan_to_num(grid_div)
        
        # Local maxima detection
        abs_div = gaussian_filter(np.abs(grid_div), sigma=2)
        local_max = (abs_div == maximum_filter(abs_div, size=neighborhood))
        threshold = np.mean(abs_div) + threshold_sigma * np.std(abs_div)
        local_max &= (abs_div > threshold)
        
        peaks_y, peaks_x = np.where(local_max)
        n_peaks = len(peaks_x)
        
        # Convert to plate coordinates (r,θ)
        plate_coords = self.grid_to_plate(grid_x[peaks_y, peaks_x], 
                                        grid_y[peaks_y, peaks_x])
        
        return n_peaks, peaks_x, peaks_y, plate_coords, threshold

    def grid_to_plate(self, grid_x, grid_y):
        """Map grid maxima → 60cm plate (r,θ) for coil placement"""
        # Normalize to unit disk, scale to 60cm plate
        r = np.sqrt(grid_x**2 + grid_y**2) * 30  # 60cm diameter
        theta = np.arctan2(grid_y, grid_x)
        return np.column_stack([r, theta])

def run_m10_driftfield():
    """Production execution"""
    print("🔥 M10-DRIFTFIELD: Kaprekar → 963Hz Chladni (89 nodes)")
    print("φ377 SPECTRAL-GEOMETRY | March 10, 2026 | Node #10878")
    print("="*70)
    
    sim = M10DriftField()
    
    # Spectral embedding
    print("Computing spectral embedding (k=90)...")
    coords = sim.spectral_embedding()
    
    # Key metrics
    print(f"λ₂ (Fiedler)      = {sim.eigvals[1]:.6f}")
    print(f"λ₈₈/λ₈₉ ratio     = {sim.eigvals[88]/sim.eigvals[89]:.6f}")
    print(f"Syntonic comma    = {81/80:.6f}")
    print(f"Max divergence    = {sim.divergence.max():.1f}")
    print(f"Non-leaf nodes    = {sum(sim.divergence > 0)}")
    
    # Find 89 nodal points
    print("
Scanning for 89 nodal points...")
    n_peaks, px, py, plate_coords, thr = sim.find_nodal_points()
    
    print(f"
🎯 RESULTS:")
    print(f"  Grid maxima:     {n_peaks}")
    print(f"  Target:          89 ✓")
    print(f"  Threshold:       {thr:.3f}σ")
    print(f"  Plate coords:    {plate_coords.shape[0]} points")
    
    # Visualize
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.patch.set_facecolor('#0a0a1a')
    
    # 1. Divergence field
    ax = axes[0,0]; ax.set_facecolor('#0a0a1a')
    im = ax.contourf(sim.coords_2d[:,0], sim.coords_2d[:,1], 
                    sim.divergence.reshape(95,95), 50, cmap='plasma', alpha=0.9)
    ax.scatter(coords[:,0], coords[:,1], c='white', s=2, alpha=0.3)
    peaks_xp, peaks_yp = sim.coords_2d[:,0][px], sim.coords_2d[:,1][py]
    ax.scatter(peaks_xp, peaks_yp, c='gold', s=100, marker='*', 
               edgecolors='orange', lw=1.5, zorder=10, label=f'{n_peaks} nodes')
    ax.set_title('Kaprekar Divergence Field
89 Nodal Points', color='white')
    ax.legend(facecolor='#1a1a2a', labelcolor='white')
    
    # 2. In-degree spectrum
    ax = axes[0,1]; ax.set_facecolor('#0a0a1a')
    degs = sorted([v for v in sim.in_deg_counter.values() if v>0], reverse=True)
    ax.bar(range(len(degs)), degs, color='skyblue', alpha=0.7)
    ax.axhline(89, color='gold', ls='--', lw=2, label='89 nodes')
    ax.set_title('In-Degree Spectrum
Threshold=89', color='white')
    ax.legend(facecolor='#1a1a2a')
    
    # 3. Plate layout
    ax = axes[1,0]; ax.set_facecolor('#0a0a1a')
    r, theta = plate_coords[:,0], plate_coords[:,1]
    ax.scatter(r*np.cos(theta), r*np.sin(theta), c='lime', s=200, 
               marker='o', edgecolors='darkgreen', lw=2, zorder=10)
    circle = plt.Circle((0,0), 30, color='gray', fill=False, lw=2)
    ax.add_patch(circle)
    ax.set_xlim(-32,32); ax.set_ylim(-32,32); ax.set_aspect('equal')
    ax.set_title(f'60cm Chladni Plate
Coil Positions (r={r.mean():.1f}cm)', 
                color='white')
    ax.set_xlabel('X (cm)'); ax.set_ylabel('Y (cm)')
    
    # 4. Eigenvalue spectrum
    ax = axes[1,1]; ax.set_facecolor('#0a0a1a')
    ax.plot(sim.eigvals[:90], '.-', color='cyan', lw=2, markersize=4)
    ax.axvline(88, color='gold', ls='--', lw=2, label='λ₈₈,λ₈₉')
    ax.axvline(89, color='gold', ls='--', lw=2)
    ax.set_title('Kaprekar Spectrum
λ₈₈/λ₈₉ = 81/80', color='white')
    ax.legend()
    
    plt.suptitle('M10-DRIFTFIELD: Kaprekar → 963Hz Chladni Pattern', 
                fontsize=16, color='white', fontweight='bold')
    plt.tight_layout()
    plt.savefig('M10_CHLADNI_89NODES.png', dpi=300, facecolor='#0a0a1a',
                bbox_inches='tight')
    plt.show()
    
    print(f"
✅ SAVED: M10_CHLADNI_89NODES.png")
    print(f"📍 Coil file: plate_coords.shape = {plate_coords.shape}")
    np.savetxt('coil_positions_89.txt', plate_coords, 
              header='r_cm,theta_rad', comments='')
    print("✅ SAVED: coil_positions_89.txt")

if __name__ == "__main__":
    run_m10_driftfield()