# CONTRIBUTING.MD — OFFICIAL CONTRIBUTION POLICY

This file is the **official policy** for contributing to the **Quantarion / KSG / APRIL** project.

No fluff, no BS, no hype — just **structure**, **rules**, and **guidelines**.

---

## 1) WELCOME TO CONTRIBUTE

Contributions are **welcome**, but must align with:

- **Reproducibility**  
- **Transparency**  
- **Mathematical / numerical honesty**  
- **No AI‑hype‑constants‑without‑data**

All contributions must be **clear**, **well‑documented**, and **reproducible**.

---

## 2) WHAT WE ACCEPT

### 2.1) Clearly Reproducible Additions

- New **numerical sessions** in `APRIL/FLOWS/` (e.g., `A8-SESSION-NEW-...`) that:
  - Come with **full code**, **inputs**, and **outputs**.  
  - Explain **how** to reproduce the results.  
  - Respect **existing core structure** (DOCS / FLOWS / STRUCTURE).

- New **documentation** in `APRIL/DOCS/` (e.g., `A8-...‑EXPLAIN` or `A8-...‑APPENDIX`) that:
  - Clarifies **existing** core math / physics.  
  - Does **not** introduce new **unverified** constants or laws without explicit flagging.

### 2.2) Bug Fixes / Corrections

- Fix **numerical errors**, **typos**, or **incorrect formulas** in `APRIL/DOCS/` or `APRIL/FLOWS/`.
- When correcting, **flag** the change explicitly in commit / PR description.

### 2.3) Educational / Expository / Visual Additions

- ASCII‑style **diagrams**, **heatmaps**, **flowcharts**, **cheat‑sheets**, etc., that make existing math **more accessible** without changing core claims.

---

## 3) WHAT WE DO NOT ACCEPT

### 3.1) Unverified AI‑Hype Constants

No PR may:

- Introduce **claimed “universal constants”** (e.g., “A = 1/4 is universal”, “F = 55/56 is fundamental”) **without explicit, reproducible data** and **mathematical derivation**.

These must be proposed as **hypotheses / pattern‑watch** and **clearly marked**, not as **laws**.

### 3.2) Fabricated / Unverified Data

No PR may:

- Present **data** that is **not** reproducible from the stated inputs.  
- Claim **results** that are **not** numerically verified in the code / sessions.

### 3.3) Obfuscated / Malicious‑Looking Code

No PR may:

- Contain **obfuscated**, **intentionally‑complex**, or **security‑suspicious** code.  
- Introduce **hardcoded secrets** or **malicious‑style** patterns.

---

## 4) CONTRIBUTION GUIDELINES

### 4.1) PR STRUCTURE

- Submit **pull requests** to the `main/APRIL` branch.  
- Each PR should:
  - Have a **clear title** and **description**.  
  - Link to relevant **files**, **sessions**, and **equations**.  
  - Explain **why** the change is needed and **how** it affects the core.

### 4.2) DOCUMENTATION

- Every PR **touching core math** must:
  - Update documentation in `APRIL/DOCS/` or `APRIL/FLOWS/` if needed.  
  - Clarify **which parts are verified**, **which are hypotheses**, and **which are analogies**.

### 4.3) COMMIT STYLE

- Prefer **atomic commits** (one logical change per commit).  
- Commit messages:
  - Start with **verb** (e.g., “Add”, “Fix”, “Clarify”, “Update”).  
  - Mention the **file** or **session** (e.g., “Add 5‑digit scaling deeper session”).

---

## 5) COMMUNITY / ETIQUETTE

- Be **respectful** and **constructive** in discussions.  
- Prefer **math‑based** arguments over **opinion‑based** ones.  
- If you disagree with a claim, **propose a numeric / code‑based test**.

---

## 6) MAINTENANCE

- The project **may be** paused, paused‑in‑definitely, or **archived** in the future.  
- Maintainers reserve the right to:
  - Merge, close, or request changes to any PR.  
  - Archive, refactor, or delete older branches if they become obsolete.

---

End of CONTRIBUTING.MD