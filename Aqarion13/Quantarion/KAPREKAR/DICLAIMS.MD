***

### **`DISCLAIMS_GOVERNANCE.md`**

```markdown
# Disclaimers and Governance Policy

This document states the disclaimers, scope boundaries, and governance model for the `M14_KAPREKAR` project.

## 1. Disclaimers

### 1.1 Mathematical claims

- The core claims of `M14_KAPREKAR` are:
  - Bijection to 54 states.
  - Verified depth histogram (N_\tau).
  - 6174 as a unique fixed point.
  - (sigma(\tau) approx sqrt{pi}).
- These claims are **empirically and analytically verified** within the known 4‑digit Kaprekar system, but **are not** claimed to be provably exhaustive of all Kaprekar‑like maps or bases without explicit proof.

### 1.2 External use

- The code is provided **as‑is** for research and educational purposes.
- It is **not** warranted to be:
  - Bug‑free.
  - Suitable for safety‑critical, real‑time, or cryptographic applications.
- The maintainers disclaim all liability for:
  - Any use of the code in production systems.
  - Any interpretation of the numerics beyond the explicitly stated math.

### 1.3 Hardware and experiments

- Chladni‑plate and cymatics descriptions are **hypothetical** until experimentally verified.
- Any hardware‑based results (e.g., 365 Hz measurements, 6174 Hz nodal patterns) must be treated with standard experimental error and uncertainty.

## 2. Governance model

### 2.1 Ownership and leadership

- The project is led by **Node #10878**.
- This node:
  - Owns final decision rights on major design, math, and release choices.
  - Maintains the main branches (`main` and release tags).

### 2.2 Decision‑making process

- **Technical decisions** (new math, figures, pipeline additions) are:
  - Announced in GitHub issues.
  - Discussed with other team members (TEAM‑1–4) as appropriate.
  - Finalized by the maintainer.

- **Breaking changes** (e.g., altering (N_\tau), 6174 fixed‑point, or 54‑state image) require:
  - A dedicated discussion issue.
  - Full re‑run and audit of outputs.
  - Major version bump.

### 2.3 Community and contributions

- Public contributions are welcome but are **non‑binding**; the maintainer may:
  - Revise, re‑phrase, or reject them.
  - Re‑license code under project‑consistent terms (if additional licenses are required).

- All contributors are asked to:
  - Respect the existing math and reproducibility philosophy.
  - Avoid injecting undocumented constants or black‑box modules.

## 3. Versioning and arXiv policy

- Versions follow semantic versioning:
  - `vX.Y.Z`.
- `v0.Y.Z`: early development, may change constants.
- `v1.0.0+`: math‑stable freeze for arXiv and experiments.

- **arXiv freeze**:
  - Once `v1.0.0` is tagged:
    - The core numbers (6174 fixed, 54‑state image, (N_\tau)) are **locked**.
    - Any future math modifications open a new preprint series.

## 4. Conflict resolution

- **Math disputes**:
  - Discussion via GitHub issues.
  - Final decision by the maintainer, documented in the issue.

- **Code‑style / policy disputes**:
  - Adhere to the `CONTRIBUTING.md` and `PRP.md` guidelines.
  - If disagreement persists, the maintainer may:
    - Temporarily reject the change.
    - Invite a short written note or appendix to the arXiv submission explaining the disagreement.

## 5. End‑user expectations

- Users should expect:
  - Clear, reproducible math.
  - A pipeline that runs in under 60 seconds on a standard machine.
- Users should **not** expect:
  - Guarantees of physical reality for the cymatics / toroidal story beyond the numerical model.
  - Any formal warranty or certification for the code.

By contributing to or using `M14_KAPREKAR`, you agree to this governance and disclaimer framework.