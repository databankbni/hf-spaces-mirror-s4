---
name: 🐞 Bug report or idea
about: Report a bug, ask a question, or propose a feature
title: ''
labels: ''
assignees: ''
---

### Type of issue

- [ ] Bug report
- [ ] Feature request
- [ ] Documentation / Q&A
- [ ] Experiment / hardware question
- [ ] Other (describe)

---

### Short description

Briefly describe what you are reporting or asking about.

---

### Steps to reproduce (for bugs)

If this is a bug:

1. What did you run?  
   For example:  
   ```bash
   python kaprekar_ground_truth.py
   python M46.PY
### **Best‑practices for issues**

- **Be specific**:  
  - Include OS, Python version, and exact commands.
  - For bugs, show minimal steps to reproduce; avoid “sometimes it breaks.”

- **Separate concerns**:  
  - One issue per bug or feature request.
  - Do not bundle 5 unrelated questions into one issue.

- **Use labels**:  
  - Tag issues as `bug`, `feature`, `docs`, `experiment`, `math`, `viz`.

- **Be kind and precise**:  
  - Assume good intent.
  - If you disagree with a choice, explain why and propose an alternative.

- **Security / CoC reports**:  
  - Prefer a private issue comment with `[CoC Report]` or `[Security]` in the title.

***

## **3. `LICENSE_GUIDE.md` (How to choose a license)**

```markdown
# License Selection Guide for Open Source

This guide helps you pick an appropriate open‑source license for the `M14_KAPREKAR` project or its submodules.

## 1. Why choose a license?

By default, code you publish on GitHub is **not** free to use, modify, or redistribute.  
A license grants others explicit rights to:

- Use your code.
- Modify it.
- Distribute it (sometimes with conditions).

Without a license, contributors and users are legally uncertain.

## 2. Common open‑source licenses

Below are popular choices for research / math code:

### 2.1 Permissive licenses (no strings)

- **MIT License**  
  - Very short, very permissive.
  - Users can do almost anything (including in commercial products) as long as they include the copyright notice and license.
  - Good if you want maximum reuse with minimal legal friction.

- **BSD 2‑Clause / 3‑Clause**  
  - Similar to MIT, slightly more formal wording.
  - 3‑Clause adds a “no endorsement” clause (cannot use author name to promote products).

### 2.2 Weak copyleft (allow some proprietary use)

- **Apache 2.0**  
  - Permissive, but includes an explicit patent grant.
  - Better if you are worried about patent‑trolling risk.
  - Slightly longer, but still very common in open‑source ecosystems.

### 2.3 Strong copyleft (share‑alike)

- **GNU GPL v3**  
  - Any project that includes your code must also be released under GPL‑compatible terms.
  - Ensures everyone “gives back” modifications.
  - Good if you want to prevent proprietary forks, but can scare off commercial‑use users.

- **AGPL v3**  
  - Like GPL, but also applies to code used in network‑services (e.g., web APIs).
  - Overkill for a mostly offline math / experiment repo.

## 3. Recommendation for `M14_KAPREKAR`

For this **math‑driven research / experiment pipeline**:

- **Preferred choice: MIT**  
  - Maximizes academic and commercial use.
  - Simple, short, and widely understood.
  - Fits a project where the main value is math insight rather than code.

- **Alternative: Apache 2.0**  
  - If you want an explicit patent grant (e.g., for hardware‑control / signal‑processing extensions).

- **Avoid GPL / AGPL**  
  - Overly restrictive for a pure research / experiment codebase.

## 4. How to add a license

1. Create a file `LICENSE` (or `LICENSE.md`) at the repo root.
2. Fill it with the text of the chosen license (e.g., MIT below).

Example MIT (boilerplate):

```text
MIT License

Copyright (c) [year] [author]

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.