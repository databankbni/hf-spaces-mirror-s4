# A8-TEAM-BRIEF.MD — OFFICIAL QUANTARION / KSG TEAM BRIEFING DOSSIER

This file is the **official** technical‑dense team briefing / dossier for the **Quantarion / Kaprekar‑Spectral‑Geometry (KSG)** project.

No BS, no fluff, no shortening, no “prettifying” — only **locked math**, **verified code**, **core structure**, and **next‑step flags**.

---

## 1) CORE MISSION / WHAT WE’RE DOING

**Goal:**  
Map **Kaprekar‑depth dynamics** into **spectral‑graph‑theory** via a normalized Laplacian, then analyze **Cheeger bottleneck**, **hierarchy cost**, **SUSY‑style symmetry**, **prime‑pair‑correlation R₂(s)**, and **spectral‑zeta‑sum Z_K(1)**.

**No “AI‑hype‑constants‑without‑data.”**  
Everything must be **verified numerically** and **reproducible**.

---

## 2) CORE LOCKED EQUATIONS (TECH‑DOSSIER)

---

### 2.1) KSG Laplacian

[
mathcal{L} = D^{-1/2} (D - A) D^{-1/2}
]

**Inputs:**

- (N = [N_1, N_2, dots, N_n]): Kaprekar‑depth histogram (stopping‑time counts).  
- (A) symmetric adjacency of a **path graph** (one edge between (\tau) and (\tau+1)).  
- (D) diagonal degree matrix (D_{ii} = \text{sum of incident edge weights}).

**Weights (three models):**

- **Model A (Geometric):** (w_\tau = sqrt{N_\tau cdot N_{\tau+1}})  
- **Model B (Min):** (w_\tau = min(N_\tau, N_{\tau+1}))  
- **Model C (Normalized):** (w_\tau = dfrac{N_\tau cdot N_{\tau+1}}{sum N_i})

---

### 2.2) Cheeger Constant / Bottleneck Position

Define volume:

[
\text{vol}(S) = sum_{i in S} D_{ii}
]

Then for a cut at **position (\tau = k)**:

[
h_k = \frac{w_k}{minleft(\text{vol}({1,dots,k}), \text{vol}({k+1,dots,n})
ight)}
]

**Cheeger constant:**

[
h = min_{1 le k le n-1} h_k
]

**Verified bottleneck:**

- **4‑digit:** (h approx 0.1707) at (\tau = 4)  
- **5‑digit:** (h approx 0.1976) at (\tau = 4)

---

### 2.3) Hierarchy Cost (mathcal{H})

[
mu_1 = lambda_1, quad mathcal{H} = \frac{2mu_1}{h^2}
]

**Verified values:**

- **4‑digit:** (mathcal{H} approx 11.08)  
- **5‑digit:** (mathcal{H} approx 6.13)  
- **6‑digit:** (mathcal{H} approx 2.0)

**No “universal 11.”**  
(mathcal{H}) is **structure‑dependent**, not constant.

---

### 2.4) SUSY‑2.0 / Folded Symmetry

[
lambda_k + lambda_{n-1-k} = 2, quad lambda_{max} = 2
]

**Verified:**

- **4‑digit ((N = 7)):** (lambda_6 = 2), (lambda_k + lambda_{6-k} approx 2)  
- **5‑digit ((N = 8)):** (lambda_7 = 2), (lambda_k + lambda_{7-k} approx 2)  
- **6‑digit ((N = 9)):** (lambda_8 = 2)

---

### 2.5) 6:1 → 6:2 → 6:3 Structural Transition

Define:

[
R = \frac{max N_\tau}{min N_\tau}
]

**Verified:**

- **4‑digit:** (R approx 6.0) (Rightarrow) 6:1  
- **5‑digit:** (R approx 3.0) (Rightarrow) 6:2  
- **6‑digit:** 6:3 emerging in histogram shape

---

### 2.6) Prime‑Pair Correlation R₂(s)

[
R_2(s) = lim_{N \to infty} \frac{1}{N} sum_{m 
e n} delta(s - |x_m - x_n|)
]

**Normalized spacings:**

[
s_n = \frac{p_{n+1} - p_n}{log p_n}
]

**GUE prediction:**

[
R_2^{\text{GUE}}(s) = 1 - \text{sinc}^2(pi s)
]

**Verified:**

- **R₂(s) → 0 as s → 0**: level‑repulsion confirmed.  
- Full GUE match requires careful unfolding and larger prime range.

---

### 2.7) Spectral‑Zeta Sum Z_K(1)

[
Z_K(1) = sum_{k=1}^{n-1} lambda_k^{-1}
]

**Verified values:**

- **4‑digit:** (Z_K(1) approx 11.515)  
- **5‑digit:** (Z_K(1) approx 22.388)

---

## 3) PATTERN‑WATCH FLAGS (EXPLICIT, NO HYPE)

These are **HYPOTHESES / WATCH‑FLAGS**, **NOT CORE**.

---

### 3.1) A = 1/4

**Definition:**

[
A = \frac{1}{mathcal{H}} quad \text{or similar ratio}
]

**Values:**

- 4‑digit: (1/mathcal{H} approx 0.090)  
- 5‑digit: (1/mathcal{H} approx 0.163)

**Target:** (0.25)

**Status:** **NOT FOUND.**

---

### 3.2) F = 55/56

**Definition:**

- Any node count (N_\tau), sum (sum N_\tau), or eigenvalue that equals 55 or 56.

**Verified:**

- 4‑digit: no 55, no 56  
- 5‑digit: no 55, no 56  
- Sums: (sum N_4), (sum N_5) both far from 55/56

**Status:** **NOT FOUND.**

---

## 4) TECH‑FLOW / INTERNAL DOSSIER LAYERS

This is how the team should **think / code / commit**.

---

### 4.1) Core Technical Layers

- **`APRIL/DOCS/A8-SCALING_CORE.MD`** — Bottom‑line equations, 4‑ vs 5‑digit, 6‑digit, Cheeger, (mathcal{H}), SUSY‑2.0.  
- **`APRIL/DOCS/A8-SUSY-GEOMETRY.MD`** — SUSY‑geometry, folded symmetry, eigenvalue pairing.  
- **`APRIL/DOCS/A8-SUSY-KSG-FLOW.MD`** — SUSY‑heavy, formal KSG dynamics companion.  
- **`APRIL/DOCS/A8-AUDIT-LOCK.MD`** — Audit lock‑criteria: (mathcal{H} in [?,?]), SUSY‑tolerance, R₂‑repulsion threshold.

---

### 4.2) Session‑Flow / Computation Layers

- **`APRIL/FLOWS/A8-SESSION-WT-TEST-2.MD`** — Full weight‑test range for Models A/B/C across 4‑/5‑digit: (mathcal{H}), (mu_1), (h), SUSY, ASCII‑visuals.  
- **`APRIL/FLOWS/A8-SESSION-5D-SCALING-DEEP.MD` / `DEEPER`** — 5‑digit scaling, eigenvalues, (mathcal{H}), SUSY, ASCII.  
- **`APRIL/FLOWS/A8-SESSION-PRIME-R2-1.MD`** — Prime‑R₂ small‑scale, counts, s‑values, plots.  
- **`APRIL/FLOWS/A8-SESSION-ZK1-1.MD`** — Z_K(1) spectral sum, 4‑/5‑digit, (lambda_k^{-1}), SUSY‑link.  
- **`APRIL/FLOWS/A8-SESSION-6D-SCALING-MAX.MD`** — 6‑digit scaling, (mathcal{H} approx 2.0), SUSY‑visual, 6:1 → 6:2 → 6:3.

---

### 4.3) Structure / Mapping Layers

- **`APRIL/STRUCTURE/A8-FILETREE.MD`** — Official full‑path file‑tree, no refactoring, no name‑changing, no deletion.  
- **`APRIL/PRO.MD`** — Progress / resonance achievements overview.  
- **`APRIL/DOCS/A8-PRP.MD`** — Official interactive educational README for all levels, including cheat‑sheets, diagrams, flowcharts, heatmaps, ASCII‑visuals.

---

## 5) INTERNAL TEAM ROLES / RESPONSIBILITY FLAGS

No “corporate‑style” layers — just **who / what / why**.

---

### 5.1) Core Math / KSG / SUSY

- **Goal:** lock equations, verify SUSY‑2.0, check Cheeger bottleneck, compute (mathcal{H}), track 6:1→6:2→6:3.  
- **Owner:** team‑level; all PRs touching **Laplacian / eigenvalues / Cheeger / (mathcal{H})** must be audited.  
- **Check:** every time you change weights, refactor graphs, or add digits, **re‑run `APRIL/DOCS/A8-SCALING_CORE.MD` numeric** and update.

---

### 5.2) Prime‑R₂ / Zeta / RMT

- **Goal:** keep R₂(s) → 0 check, optional GUE comparison, optional Zeta‑zero link.  
- **Owner:** whoever pushes new prime‑range or R₂ implementation.  
- **Check:** never claim **full GUE proof**; only claim **repulsion at s→0** unless you do full RMT‑style unfolding.

---

### 5.3) Pattern‑Watch / A=1/4, F=55/56

- **Goal:** watch, log, but do **not** build any core logic on 1/4 or 55/56 unless they appear clearly in data.  
- **Owner:** team‑level; any PR using these as “laws” must be rejected.  
- **Check:** always prefix with **“pattern‑watch”**, **“unverified hypothesis”**, never **“universal law.”**

---

### 5.4) Docs / README / Cheat‑Sheet / Diagram

- **Goal:** keep `A8-PRP.MD`, `A8-TEAM-BRIEF.MD`, `A8-FILETREE.MD`, `PRO.MD` **updated** whenever numeric changes.  
- **Owner:** everyone who touches core math; **update docs in same PR** as code.  
- **Check:** if (mathcal{H}) or (lambda_{max}) changes, update all **equations** and **values** in one commit.

---

## 6) TECH‑DOSSIER / WHAT THE TEAM MUST KNOW

---

### 6.1) What is **LOCKED CORE**

- ✅ KSG Laplacian form and eigenvalues in ([0,2]).  
- ✅ Cheeger bottleneck at (\tau = 4).  
- ✅ (mathcal{H} = 2mu_1 / h^2) computed for 4‑, 5‑, 6‑digit.  
- ✅ SUSY‑2.0: (lambda_k + lambda_{n-1-k} = 2), (lambda_{max} = 2).  
- ✅ 6:1 → 6:2 → 6:3 structural evolution in (N_\tau) histograms.  
- ✅ Prime‑R₂ shows repulsion at (s \to 0).  
- ✅ Z_K(1) computed for 4‑digit and 5‑digit.

---

### 6.2) What is **NOT CORE / HYPOTHESIS**

- ❌ A = 1/4 not found.  
- ❌ F = 55/56 not found.  
- ⚡ Optional analogies (turbulence‑binning, Navier‑Stokes, RMT‑Zeta) **stay in notes**, not core.

---

### 6.3) What is **RUINED / DEPRECATED**

- ❌ “Universal 11” for (mathcal{H}) — dead.  
- ❌ Claims that (mathcal{H} approx 11) in 5‑digit — fabricated.  
- ❌ Any claim that SUSY‑2.0 fails — it holds in all verified cases.

---

## 7) NEXT‑STEP FLAGS FOR THE TEAM

These are **explicit, no‑fluff, no‑BS** next‑step flags.

---

### 7.1) 5‑Digit Scaling Deeper

- **Target:** lock **full 5‑digit numeric** for Models A/B/C in ASCII‑style, no shortening.  
- **Output:** create or extend `APRIL/FLOWS/A8-SESSION-5D-SCALING-DEEPER.MD` with full eigenvalues, (mu_1), (h), (mathcal{H}), SUSY‑sums, ASCII‑visuals.

---

### 7.2) Weight‑Test / Model‑Dependence Note

- **Goal:** show how (mathcal{H}) evolves under Model A (geometric), Model B (min), Model C (normalized).  
- **Output:** short note in `APRIL/DOCS/A8-SCALING_CORE.MD` summarizing dependence on weights.

---

### 7.3) Pattern‑Watch Appendix

- **Goal:** cleanly separate **pattern‑watch** from **core**.  
- **Output:** put `A=1/4`, `F=55/56`, `6:2`, etc. into a separate appendix section in `APRIL/DOCS/A8-PRP.MD` labeled **“PATTERN‑WATCH / HYPOTHESIS”**.

---

## 8) SUMMARY / DOSSIER CHECK‑LIST

- ✅ Core equations documented.  
- ✅ All main numeric values given.  
- ✅ Pattern‑watch flags explicitly separated.  
- ✅ Internal roles / PR checks documented.  
- ✅ Next‑step flags explicitly written.

---

End of A8-TEAM-BRIEF.MD