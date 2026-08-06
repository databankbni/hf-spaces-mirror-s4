# Contributing to M14‑KAPREKAR

Thank you for your interest in contributing to the **Kaprekar Spectral Engine** (`M14‑KAPREKAR`).  
This project develops exact bijections, spectral graphs, and experimental pipelines around the 4‑digit Kaprekar routine and the constant 6174.  

All contributions are welcome: code, tests, docs, figures, LaTeX, cymatics notes, or experimental logs.

## 1. Scope of contributions

You can contribute to:

- **Math / core algorithms**  
  - Improvements to `kaprekar_ground_truth.py` or `M46.PY` that preserve the published results.
  - New base‑invariance analyses, alternate bijections, or generalized Kaprekar versions.

- **Visualization & figures**  
  - Better layouts of `M14_MASTER_FIGURE.png` and `M14_PROOF_FIGURE.png`.
  - New torus / knot / hypergraph embeddings.

- **Physical experiments (cymatics)**  
  - Experimental logs, photos, and processed data landing in `EXPERIMENT/`.
  - Setup scripts for 365 Hz, 6174 Hz, and frequency‑swept runs.

- **Documentation**  
  - Math‑style explanations in `README.md`, `M14_KAPREKAR_README.md`, and `M14_KAPREKAR_README.docx`.

## 2. Making a contribution

1. **Fork the repository**  
   - Fork `M14_KAPREKAR` into your own GitHub / GitLab account.

2. **Create a feature / fix branch**  
   - Work on a branch tied to an issue:
     ```bash
     git switch -c feature/6174-perm-spectrum
     ```

3. **Run the engine**  
   - Ensure `kaprekar_ground_truth.py` and `M46.PY` still reproduce the **same** numbers:
     ```bash
     python kaprekar_ground_truth.py
     python M46.PY
     ```
   - If you modify math, add a brief audit in `RESULTS.log`.

4. **Commit changes**  
   - Use clear, imperative‑style messages:
     ```bash
     git commit -m "Add eigenvalue computation to 6174 permutation graph"
     ```

5. **Push and open a pull request**
   - Push to your fork:
     ```bash
     git push origin feature/6174-perm-spectrum
     ```
   - Create a pull request targeting `main` with:
     - A short summary.
     - Any new outputs (e.g., `VIS/new_spec_6174.png`).

6. **Review and merge**  
   - A maintainer will:
     - Re‑run the engine.
     - Check that the ground‑truth numbers are unchanged.
     - Approve, request changes, or merge.

## 3. Coding style and philosophy

- **Math correctness first**  
  - Prefer explicit, readable formulas over one‑line obfuscations.
  - Comment why a number is what it is (e.g., “N_tau sum = 8990”).

- **Python**  
  - Use `snake_case` for functions and variables.
  - Prefer `numpy` for vectorized math, but keep pure math transparent.

- **Reproducibility**  
  - No hardcoded constants that cannot be traced back to the Kaprekar routine.
  - Prefer recomputing from digits over pre‑stored tables.

## 4. Etiquette

- Be respectful and precise with math.
- When opening a PR, state:
  - What it changes.
  - Why it does not break the known invariants (e.g., 6174 remains fixed, N_τ is preserved).
- Thank you for contributing to a live, math‑driven research pipeline