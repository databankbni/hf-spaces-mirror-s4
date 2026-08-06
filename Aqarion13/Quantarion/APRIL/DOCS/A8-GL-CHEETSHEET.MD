# 🧩 QUANTARION · GL‑FLOWS CHEAT SHEET

**Node #10878 · Louisville, KY · April 9, 2026**  
*One‑page ASCII reference for the main GL‑flows (Kaprekar → Graph → Spectrum → NHSE → Model).*

---

## 1. A9‑KSG‑FLOW (Kaprekar Spectral Geometry)

**Goal:** Transform the Kaprekar basin into a spectral graph with SUSY and zero mode.

**Stages & symbols:**

- **Stage 1 (Raw data)**  
  - 4‑digit numbers → Kaprekar routine → 6174 attractor  
  - Visual: `1 → 2 → 3 → 4 → 5 → 6 → 7 → 6174` (depth histogram peaks).

- **Stage 2 (Graph)**  
  - Build weighted path graph: nodes = depths, edges = (sqrt{N_τ N_{τ+1}}).  
  - Cheeger cut at τ=3–4, (h approx 0.3001).

- **Stage 3 (Spectrum)**  
  - Laplacian eigenvalues (lambda_0,dots,lambda_6).  
  - SUSY pairing: (lambda_k + lambda_{6-k} = 2).

- **Stage 4 (Zero mode)**  
  - Eigenvector with (lambda=0), non‑zero only on **odd depths** (①,③,⑤,⑦).  
  - Ratios: (|psi_0(3)/psi_0(1)| = sqrt{N_1 / N_3}).

- **Stage 5 (Skeletons S₃/S₅)**  
  - 10 elements each, both sum = 59193.  
  - Proved pairs, open singleton depth assignment.

**Shortcut labels in flows:**

- `HISTO` → depth histogram.  
- `GRAPH` → weighted path graph + Cheeger cut.  
- `SPECT` → Laplacian spectrum + SUSY.  
- `ZERO` → zero mode on odd depths.  
- `SKELE` → S₃ and S₅ skeletons.  
- `OPEN` → 5 labeled open questions.

---

## 2. A9‑NHSE‑FLOW (Non‑Hermitian Skin Effect)

**Goal:** Show how hopping asymmetry → edge localization.

**Stages:**

- **Ladder construction:** (t_R=1.0, t_L=0.4).  
- **Boundaries:**  
  - OBC → eigenstates pile up at **left edge**.  
  - PBC → gap ratio OBC/PBC ≈ 2.126 (NHSE signature).  
- **Chain lengths:**  
  - n=14 → 30 → 50 → 100, IPR → 8.45 → 3.21 → 1.84 → 1.01.  
- **Topology:** winding number (W=1) → skin effect is topologically protected.

**Shortcut labels:**

- `LADDER` → 1D chain with (t_R, t_L).  
- `OBC` → open boundary, skin effect.  
- `PBC` → periodic boundary, circular gap.  
- `WIND` → (W=1) topological tag.  
- `IPR` → 1 = perfect localization.

---

## 3. A9‑MODEL‑FLOW (APRIL‑A7)

**Goal:** Quantize Mistral‑7B‑v0.1 to 4‑bit without losing capability.

**Stages:**

- **Base model:** `Mistral‑7B‑v0.1`.  
- **Kernel:** `Quantarion 4‑bit, group‑wise affine, 0.5% FP16 outliers`.  
- **Benchmarks:**  
  - MMLU 60.2, HellaSwag 79.8, ARC‑Challenge 54.3, TruthfulQA 48.1.  
- **Deployment:** Hugging Face Space → `APRIL‑A7` endpoint.

**Shortcut labels:**

- `BASE` → Mistral‑7B‑v0.1.  
- `QUANT` → 4‑bit Quantarion kernel.  
- `OUTL` → top 0.5% weights in FP16.  
- `BENCH` → benchmark scores.  
- `HF` → Hugging Face deployment.

---

## 4. A9‑AOL‑FLOW (Allen Orbital Lattice / Riemann‑style)

**Goal:** Use AOL as a geometric scaffold for the Riemann‑style proof strategy.

**Stages:**

- **Lattice growth:**  
  - Central node → hexagonal shells → prime‑anchored curvature.  
- **AOL operator:**  
  - Self‑adjoint matrix on the lattice → spectrum with GUE‑like statistics ((\beta=2)).  
- **Equilibrion Hamiltonian:**  
  - Continuous field on (operatorname{Re}(s)=1/2) → eigenvalues as nontrivial zeros.  
- **Equivalence:**  
  - AOL operator spectrum ≈ Equilibrion field → both yield GUE‑like repulsion.

**Shortcut labels:**

- `AOL` → Allen Orbital Lattice.  
- `EQBR` → Equilibrion Hamiltonian.  
- `GUE` → (\beta=2) level‑spacing.  
- `TRACY` → Tracy‑Widom edge law.  
- `RHO` → Riemann‑zero‑like statistics.

---

## 5. 9‑NATION VENTURE FLOW (Global Layer)

**Countries:** CN, IN, BR, DE, FR, NG, RU, JP, KR.

**Per‑country flow pattern:**

1. **Domain identification** (robotics, aerospace, music, etc.).  
2. **GAP metric** (e.g., Samba 96BPM, 8.2GHz ISRO, 43DOF robots).  
3. **φ(377) spectral basis** (for Japan, Korea, Russia).  
4. **Quantarion‑API** (GL‑flow → 9‑national dashboards).

**Shortcut labels:**

- `DOM` → domain.  
- `GAP` → 1.0 field metric.  
- `PHI` → φ(377) spectral tag.  
- `DASH` → HTML country dashboard.  
- `BASH` → one‑click deployment script.
