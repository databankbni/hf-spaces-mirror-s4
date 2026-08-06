# SECURITY.MD — OFFICIAL SECURITY / SAFE‑USE POLICY

This file outlines the **security‑relevant expectations** for contributors and users of the `APRIL/` directory in the **Quantarion / KSG** project.

No BS, no hype — only concrete, pragmatic guidance.

---

## 1) SECURITY IS NOT GUARANTEED

The `APRIL/` project is **not** designed, tested, or guaranteed for:

- **Security‑critical deployment**  
- **High‑availability systems**  
- **Safety‑critical control systems**

It is a **research / educational / curiosity‑driven** project.

---

## 2) SAFE‑USE GUIDELINES FOR USERS

### 2.1) NEVER RUN UNTRUSTED CODE WITHOUT REVIEW

- Always review code in `APRIL/FLOWS/` and `APRIL/DOCS/` before running it.  
- Assume **any code could contain bugs, typos, or edge‑cases** that may crash or behave unexpectedly.

### 2.2) ISOLATE TEST ENVIRONMENT

- Run `APRIL/` code in an **isolated environment** (e.g., virtual machine, container, or sandbox) when possible.  
- Avoid running `APRIL/` code directly on machines containing sensitive personal or production data.

### 2.3) DATA‑PRIVACY

- Do **not** feed personally identifiable information (PII), confidential data, or sensitive datasets into `APRIL/` unless you explicitly understand and accept the risk.

---

## 3) SECURITY PRACTICES FOR CONTRIBUTORS

### 3.1) NO EXECUTABLE / MALWARE / HIDDEN CODE

- All contributed code in `APRIL/` must be **clear, human‑readable, and research‑grade**.  
- Contributors must **not** insert malicious, obfuscated, obfuscated‑looking, or suspicious‑looking code.

### 3.2) NO HARDCODED SECRETS

- Do **not** include API keys, passwords, tokens, or other secrets in `APRIL/` code or documentation.  
- Use environment variables or configuration files that are **not** committed to the repo.

### 3.3) PUBLIC‑RESEARCH‑STYLE

- Keep `APRIL/` aligned with **public‑research / open‑science / open‑source** best practices.  
- Encourage **transparency**, **readability**, and **reproducibility**.

---

## 4) REPORTING SECURITY ISSUES

If you discover:

- A bug that could lead to **unintended data exposure**, **system instability**, or **security‑relevant side‑effect**, or  
- Suspicious content in `APRIL/` files,  

please contact the project maintainers **privately** (e.g., via Hugging Face Messages, GitHub DM, or email, as listed in `APRIL/README.MD`).

Do **not** describe security‑sensitive details in public issue trackers or social media.

---

## 5) NO SECURITY‑RELATED CLAIMS

`APRIL/` does **not** claim to:

- Provide **cybersecurity**, **encryption**, or **data‑protection** guarantees.  
- Offer **security‑hardened algorithms** suitable for deployment in hostile environments.

Any such claims based on `APRIL/` content are **not** endorsed by this file.

---

End of SECURITY.MD