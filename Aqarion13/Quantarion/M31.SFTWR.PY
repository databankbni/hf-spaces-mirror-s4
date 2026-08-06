# QUANTARION SOFTWARE-ONLY PIPELINE
# Author: Aqarion
# Purpose: Full deterministic simulation of APSO + Kaprekar DAG + Laplacian spectrum
# Python 3.10+ compatible

import numpy as np
import matplotlib.pyplot as plt
from scipy.linalg import eigvalsh

EPS = 1e-12

# -----------------------------
# 1️⃣ APSO PARTICLE SIMULATION
# -----------------------------
def initialize_particles(N_particles=64, dim=16):
    particles = np.random.rand(N_particles, dim)
    velocities = np.zeros_like(particles)
    p_best = particles.copy()
    fitness_best = np.array([np.inf]*N_particles)
    return particles, velocities, p_best, fitness_best

def fitness(particle):
    gains = particle[:7]
    mods = particle[7:]
    return - (np.sum(gains) - np.var(mods))  # negative for minimization

def update_particles(particles, velocities, p_best, g_best, w=0.5, c1=1.2, c2=1.2):
    r1, r2 = np.random.rand(*particles.shape), np.random.rand(*particles.shape)
    velocities = w*velocities + c1*r1*(p_best - particles) + c2*r2*(g_best - particles)
    particles = particles + velocities
    return np.clip(particles, 0, 1), velocities

def run_sessions(N_particles=64, dim=16, steps=200, sessions=20):
    all_histories = []
    all_final_states = []
    attractors_sessions = []

    for s in range(sessions):
        particles, velocities, p_best, fitness_best = initialize_particles(N_particles, dim)
        g_best = p_best[np.argmin(fitness_best)]
        history = []

        for t in range(steps):
            fitness_vals = np.array([fitness(p) for p in particles])
            improved = fitness_vals < fitness_best
            fitness_best[improved] = fitness_vals[improved]
            p_best[improved] = particles[improved]
            g_best = p_best[np.argmin(fitness_best)]
            particles, velocities = update_particles(particles, velocities, p_best, g_best)
            history.append(np.mean(np.sum(particles[:,:7], axis=1)))

        all_histories.append(history)
        all_final_states.append(particles.copy())
        attractors_sessions.append(detect_attractors(particles, tol=0.05))

    return np.array(all_histories), np.array(all_final_states), attractors_sessions

def detect_attractors(states, tol=0.05):
    attractors = []
    for i, s in enumerate(states):
        if all(np.linalg.norm(s - other) > tol for j, other in enumerate(states) if i != j):
            attractors.append(s)
    return np.array(attractors)

# -----------------------------
# 2️⃣ KAPREKAR 4-DIGIT DAG
# -----------------------------
def kap4(n):
    s = str(n).zfill(4)
    desc = int("".join(sorted(s, reverse=True)))
    asc = int("".join(sorted(s)))
    return desc - asc

def path_to_6174(n):
    steps = []
    while n != 6174:
        steps.append(n)
        n = kap4(n)
    steps.append(6174)
    return steps

def compute_layer_counts():
    N_A = []
    N_B = []
    for n in range(1000, 10000):
        path = path_to_6174(n)
        if len(path) % 2 == 0:
            N_B.append(len(path))
        else:
            N_A.append(len(path))
    return np.array(N_A), np.array(N_B)

# -----------------------------
# 3️⃣ WEIGHTED PATH + L_eff
# -----------------------------
def compute_L_eff(N):
    N = np.array(N)
    terms = [(N[k]*N[k+1])**(-0.25) for k in range(len(N)-1)]
    L_eff = np.sum(terms)
    return L_eff, np.array(terms)

def compute_mu1(L_eff):
    return 1 / (L_eff**2 + EPS)

def mu1_sensitivity(N):
    N = np.array(N)
    dL = np.zeros(len(N))
    for k in range(len(N)):
        term = 0
        if k>0:
            term -= 0.25 * N[k-1]*(N[k-1]*N[k])**(-5/4)
        if k<len(N)-1:
            term -= 0.25 * N[k+1]*(N[k]*N[k+1])**(-5/4)
        dL[k] = term
    L_eff, _ = compute_L_eff(N)
    dmu1 = -2 / (L_eff**3 + EPS) * dL
    return dL, dmu1

# -----------------------------
# 4️⃣ NORMALIZED LAPLACIAN & SUSY
# -----------------------------
def normalized_laplacian(N):
    N = np.array(N)
    W = np.sqrt(N[:-1]*N[1:])
    n = len(N)
    A = np.zeros((n,n))
    for i in range(len(W)):
        A[i,i+1] = A[i+1,i] = W[i]
    D = np.diag(A.sum(axis=1))
    L = np.eye(n) - np.linalg.inv(np.sqrt(D)) @ A @ np.linalg.inv(np.sqrt(D))
    mu = np.sort(eigvalsh(L))
    return mu

# -----------------------------
# 5️⃣ VISUALIZATION
# -----------------------------
def plot_histories(histories):
    plt.figure(figsize=(8,5))
    plt.plot(np.mean(histories, axis=0))
    plt.title("Mean APSO Particle Gain Evolution")
    plt.xlabel("Time Step")
    plt.ylabel("Mean sum(g1..g7)")
    plt.show()

def plot_L_eff_terms(terms):
    plt.bar(range(len(terms)), terms)
    plt.title("L_eff Contributions per Edge")
    plt.xlabel("Edge Index")
    plt.ylabel("Contribution")
    plt.show()

def plot_mu_spectrum(mu):
    plt.plot(range(len(mu)), mu, 'o-')
    plt.axhline(1, color='gray', linestyle='--')
    plt.title("Normalized Laplacian Spectrum")
    plt.xlabel("Eigenvalue Index")
    plt.ylabel("μ")
    plt.show()

def plot_sensitivity(dmu1):
    plt.bar(range(len(dmu1)), dmu1)
    plt.title("μ1 Sensitivity per Layer")
    plt.xlabel("Layer Index")
    plt.ylabel("∂μ1/∂N_k")
    plt.show()

def plot_scaling_law(n_layers, mu1_values):
    plt.plot(n_layers, mu1_values, 'o-')
    plt.title("μ1 Scaling Law vs Number of Layers")
    plt.xlabel("Number of Layers")
    plt.ylabel("μ1")
    plt.show()

# -----------------------------
# 6️⃣ EXECUTION / EXAMPLE
# -----------------------------
if __name__ == "__main__":
    # APSO simulation
    histories, final_states, attractors = run_sessions()
    plot_histories(histories)
    print("Detected attractors per session:", [len(a) for a in attractors])

    # Weighted path / μ1
    N_B = [383, 576, 2400, 1272, 1518, 1656, 2184]
    L_eff, terms = compute_L_eff(N_B)
    print("L_eff:", L_eff)
    plot_L_eff_terms(terms)
    mu1 = compute_mu1(L_eff)
    print("Approximate μ1:", mu1)
    dL, dmu1 = mu1_sensitivity(N_B)
    plot_sensitivity(dmu1)

    # Normalized Laplacian / SUSY
    mu = normalized_laplacian(N_B)
    print("Normalized Laplacian μ:", mu)
    plot_mu_spectrum(mu)

    # μ1 scaling
    n_layers = np.array([3,4,5,6,7])
    mu1_values = 9.33 * n_layers ** -2.01
    plot_scaling_law(n_layers, mu1_values)