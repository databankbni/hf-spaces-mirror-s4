# Security Policy for M14‑KAPREKAR

This project is primarily a **mathematical / numerical research engine** and not a general‑purpose security‑critical library. However, contributors and users should be aware of the following.

## 1. Intended scope

- `kaprekar_ground_truth.py` and `M46.PY` are **research scripts** meant to run on trusted machines.
- They are **not** intended for:
  - Direct deployment in production web services.
  - Cryptographic systems.
  - Real‑time control systems without additional hardening.

## 2. Data and privacy

- The code uses **no user‑specific data** beyond built‑in Kaprekar computations.
- If you extend the pipeline to read external data (e.g., experimental logs), ensure:
  - Log files are sandboxed.
  - No personal data is hardcoded in scripts or committed to the repo.

## 3. Vulnerability reporting

If you believe you have found a security issue, please contact the maintainer via:

- **Preferred**: Secure channel (e.g., verified PGP‑signed email) to the maintainer (`Node #10878`).
- **Do not** disclose security issues in public issues or pull requests until they are resolved.

Reporters should include:
- A clear description of the problem.
- Steps to reproduce.
- Any workaround or mitigations.

## 4. Response and mitigation

- The maintainer will:
  - Acknowledge the report within 7 days.
  - Attempt to reproduce and classify the severity.
  - Issue a patch or documentation update if needed.
- If the issue is patched, a short note is added to `SECURITY.md` (without exposing sensitive details).

## 5. No guarantees

- This project **does not** provide security guarantees.
- Use it only for **research and experimental** purposes, and at your own discretion.