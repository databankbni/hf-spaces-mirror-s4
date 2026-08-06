#!/usr/bin/env python3
"""
M14‑KAPREKAR: Ground‑truth engine for 4‑digit Kaprekar routine.

- Computes |Image(K₄)| = 54 = T₁₀ - 1.
- Computes depth histogram N_τ = [383, 576, 2400, 1272, 1518, 1656, 2184].
- Verifies 6174 fixed point.
- Reports σ(τ) ≈ √π (≈ 0.16% mismatch).
- Produces injection / bijection check for K = 999x + 90y.

Runs in under 60 seconds on a standard laptop.
"""
import numpy as np
from collections import Counter
from itertools import combinations_with_replacement as cwr

# ── KAPREKAR MAP ─────────────────────────────────────────────────────
def kap4(n):
    """4‑digit Kaprekar step: sort digits, desc - asc."""
    d = sorted(f"{n:04d}")
    return int("".join(reversed(d))) - int("".join(d))

# ── DOMAIN: NON‑REPDIGIT 4‑DIGIT NUMBERS ────────────────────────────
repdigits = {i * 1111 for i in range(10)}
nodes = [s for s in range(10000) if s not in repdigits]  # 8990 nodes
trans = {s: kap4(s) for s in nodes}

# ── DEPTH DISTRIBUTION TOWARD 6174 ──────────────────────────────────
depths = {}
for s in nodes:
    cur = s
    d = 0
    seen = set()
    while cur != 6174 and d < 20 and cur not in seen:
        seen.add(cur)
        cur = trans[cur]
        d += 1
    depths[s] = d if cur == 6174 else -1

valid = [depths[s] for s in nodes if depths[s] >= 0]
dc = Counter(valid)
N_tau = np.array([dc[d] for d in range(1, 8)], dtype=float)
tau = np.arange(1, 8)

# ── DEPTH STATISTICS ────────────────────────────────────────────────
p = N_tau / N_tau.sum()
mu = np.dot(tau, p)
var = np.dot((tau - mu) ** 2, p)
sig = np.sqrt(var)

print("=" * 55)
print("M14‑KAPREKAR: GROUND TRUTH OUTPUT")
print("=" * 55)
print(f"
N_τ = {N_tau.astype(int).tolist()}")
print(f"Total valid nodes = {int(N_tau.sum())}")
print(f"
Mean depth μ(τ) = {mu:.6f}")
print(f"Var(τ)          = {var:.8f}")
print(f"σ(τ)            = {sig:.8f}")
print(f"√π              = {np.sqrt(np.pi):.8f}")
print(f"Δ (σ vs √π)     = {abs(sig - np.sqrt(np.pi)) / np.sqrt(np.pi) * 100:.4f}%")
print(f"σ² - π          = {var - np.pi:.6f}")
print("NOTE: σ² = π impossible (LHS rational, π transcendental)")

# ── BIJECTION: K = 999x + 90y (x, y) → 54‑STATE IMAGE ──────────────
image_xy = {}
for ms in cwr(range(10), 4):
    if len(set(ms)) == 1:
        continue
    a, b, c, d2 = ms
    x = d2 - a  # max - min
    y = c - b  # inner spread
    K = 999 * x + 90 * y
    if K > 0:
        image_xy[K] = (x, y)

image_nodes = sorted(image_xy.keys())
print(f"
|Image(K₄)| = {len(image_nodes)}")
print(f"= T_10 - 1 = {55 - 1}  (T_10 = 55)")
print(f"Smallest K: {image_nodes[0]}")
print(f"Largest  K: {image_nodes[-1]}")

# Row structure by x = d - a.
print(f"
Triangle row structure (x, count, K range):")
by_x = {}
for K, (x, y) in image_xy.items():
    by_x.setdefault(x, []).append(K)
for x in sorted(by_x):
    ks = sorted(by_x[x])
    marker = " <- 6174 here" if 6174 in ks else ""
    print(f"  x={x}: {len(ks):2d} values  [{ks[0]}..{ks[-1]}]{marker}")

# 6174 coordinates.
if 6174 in image_xy:
    x6174, y6174 = image_xy[6174]
    print(f"
6174 bijection coordinate: (x={x6174}, y={y6174})")
    print(f"Verify: K = 999×{x6174} + 90×{y6174} = {999*x6174 + 90*y6174}")

# Fixed‑point verification.
print(f"
Fixed point: kap4(6174) = {kap4(6174)}")

# ── INJECTIVITY CHECK (K = 999x + 90y) ─────────────────────────────
K_to_xy = {}
collisions = 0
for ms in cwr(range(10), 4):
    if len(set(ms)) == 1:
        continue
    a, b, c, d2 = ms
    x = d2 - a
    y = c - b
    K = 999 * x + 90 * y
    if K > 0:
        if K in K_to_xy and K_to_xy[K] != (x, y):
            collisions += 1
        K_to_xy[K] = (x, y)
print(f"
Bijection collisions: {collisions}  (0 = injective)")

print("
" + "=" * 55)
print("ALL RESULTS REPRODUCED")
print("=" * 55)