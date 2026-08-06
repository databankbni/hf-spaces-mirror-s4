# M14‑KAPREKAR Project Review Policy (PRP)

This document defines how pull requests and major changes are reviewed and accepted into `M14_KAPREKAR`.

## 1. Pull request review criteria

A PR is acceptable only if it satisfies:

- **Mathematical soundness**  
  - Does not change the core invariants:
    - 6174 remains a fixed point.
    - Image size: `|Image(K₄)| = 54`.
    - Depth histogram: `N_tau = [383, 576, 2400, 1272, 1518, 1656, 2184]` is preserved.
  - Any new math must be accompanied by a brief explanation in the commit / PR body.

- **Reproducibility**  
  - All numbers reported in the PR are reproducible from `kaprekar_ground_truth.py` and `M46.PY` within 60 seconds.

- **Code quality**  
  - Uses clear function and variable names.
  - Includes short comments for non‑obvious numerical steps.

- **Documentation**  
  - Updates `README.md` / `M14_KAPREKAR_README.md` if the PR changes the user‑facing pipeline or figures.

## 2. Reviewers and roles

- **Maintainer** (Node `#10878`)  
  - Has final approval for merging.
  - Performs a full run of `kaprekar_ground_truth.py` and `M46.PY` on each PR.

- **Optional reviewers**  
  - Team members (TEAM‑1–4) are encouraged to comment on math, spectral, hypergraph, or cymatics parts.

## 3. Review workflow

1. **PR opened**  
   - Label with `math`, `viz`, `experiment`, or `doc` as appropriate.

2. **Basic checks**  
   - CI (if set up) runs `kaprekar_ground_truth.py` and `M46.PY` and checks that `N_tau` and image‑size are unchanged.

3. **Human review**  
   - Maintainer runs the same tests locally and checks:
     - Logic matches the math narrative.
     - No undocumented constants.
     - Figures regenerate correctly.

4. **Approval or request changes**  
   - If approved, maintainer merges.
   - If changes are needed, specific comments are added.

5. **Post‑merge**  
   - A new `RESULTS.log` snapshot is committed.
   - If the PR affects the arXiv draft, a `Revision` tag is added to the PR.

## 4. Breaking changes

Changes that modify:
- 6174’s fixed‑point property,
- the 54‑state image size,
- or the depth histogram  

are considered **breaking** and must:

- Open a discussion issue *before* a PR.
- Be accompanied by a full re‑run and diff of all outputs.
- Increment the **major version** (e.g., `v1.0.0` → `v2.0.0`).