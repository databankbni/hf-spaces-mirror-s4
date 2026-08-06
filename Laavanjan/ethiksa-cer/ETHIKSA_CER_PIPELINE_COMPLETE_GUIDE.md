# Ethiksa CER Pipeline — Complete Stakeholder Guide

## Executive Summary

The Ethiksa CER (Compliance Evidence Radar) system is an automated compliance auditing platform that analyzes software projects to verify they meet security, safety, and ethical controls. The system processes your code through 11 sequential stages organized into three phases:

1. **Input & Setup** (S1–S4): Accept your project and determine which controls apply
2. **Evidence Gathering** (S5–S7): Scan code and make evidence-based verdicts
3. **Validation & Reporting** (S8–S11): Verify consistency and generate final audit

The entire process typically completes in 2–5 minutes and produces a detailed, reproducible audit report with evidence locations and remediation guidance.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Phase 1: Input & Setup](#phase-1-input--setup)
3. [Phase 2: Evidence Gathering](#phase-2-evidence-gathering)
4. [Phase 3: Validation & Reporting](#phase-3-validation--reporting)
5. [Control Types & Condition Verification](#control-types--condition-verification)
6. [What Gets Reported](#what-gets-reported)
7. [Key Metrics & Guarantees](#key-metrics--guarantees)

---

## System Overview

### How It Works (High Level)

```
Your Project (GitHub URL or ZIP)
         ↓
   [INTAKE & SETUP]  ← Validate inputs, map files, detect AI usage
         ↓
   [EVIDENCE GATHERING]  ← Scan code against controls, collect findings
         ↓
   [VALIDATION & REPORTING]  ← Verify consistency, write explanations, seal audit
         ↓
   Final Audit Report (with evidence locations & remediation)
```

### Key Principles

- **No Code Execution:** Files are read as text/data only. No code is run, no processes are spawned.
- **Deterministic:** Same code input always produces the same output (reproducible audits).
- **Secure:** Sensitive patterns (API keys, passwords, secrets) are automatically redacted.
- **Transparent:** Every verdict includes evidence locations (file + line number) so you can verify findings yourself.

---

## Phase 1: Input & Setup

This phase prepares your project for analysis by validating it, extracting files, detecting AI usage, and determining which controls apply.

### Stage 1: Intake (S1)

**Purpose:** Accept and validate your project submission.

**What Happens:**
- You provide either a GitHub repository URL or upload a ZIP file
- System validates that at least one source was provided (URL or ZIP)
- Verifies the compliance controls registry is available
- Confirms the registry contains at least one control

**Output:** Validated project profile
- Project ID, name, assurance level
- GitHub URL or ZIP path (whichever was provided)
- AI usage flags (from your declaration)

**Error Cases:**
- Neither GitHub URL nor ZIP provided → rejected
- Registry file missing → rejected
- Registry has no controls → rejected

**Timeline:** < 1 second

---

### Stage 2: Repository Mapping (S2)

**Purpose:** Download/extract your project and create an integrity manifest.

**What Happens:**

1. **Clone/Extract:** 
   - If GitHub URL: Downloads repository as ZIP via GitHub API (avoids credential/TTY issues)
   - If ZIP upload: Extracts uploaded file
   - Extracts to secure temporary directory

2. **Commit SHA Capture:**
   - Records git commit SHA for reproducibility
   - If ZIP upload: marked as "zip-upload"

3. **File Manifest Creation:**
   - Walks entire directory tree
   - For each file:
     - Captures relative path
     - Computes SHA-256 hash (integrity signature)
     - Records file size
     - Attempts to read content as UTF-8 text

4. **Secret Masking:**
   - Scans file contents for secret patterns:
     - API keys: `api_key=`, `secret=`, `password=`, `token=`, `credential=`
     - Bearer tokens: `Bearer [token]`
     - Private keys: `-----BEGIN [RSA/EC/OPENSSH] PRIVATE KEY-----`
   - Replaces secret values with `<REDACTED>` before storing
   - Records which files had secrets (masked flag)

5. **Workspace Hash Computation:**
   - Creates SHA-256 hash of entire sorted manifest
   - "Seals" the workspace for audit reproducibility
   - Same code → same workspace hash

**Output:** 
- `repo_root`: Directory path where code was extracted
- `manifest`: List of all files with paths, sizes, hashes, and redaction flags
- `commit_sha`: Git commit hash (for reproducibility)
- `workspace_hash`: Integrity seal of entire codebase

**Filters:**
- Files > 5 MB are skipped (reduces noise, focuses on source code)
- Binary files are included but not read for content

**Security Notes:**
- All secret patterns are redacted before analysis
- Original secrets are never stored in findings
- Only redacted versions appear in reports

**Timeline:** 30–120 seconds (depends on repository size)

---

### Stage 3: AI Detection (S3)

**Purpose:** Scan for AI/ML library usage to determine which controls apply.

**What Happens:**

1. **Generative AI Detection:**
   - Scans all files for imports/references to generative AI libraries:
     - OpenAI, Anthropic, Claude, GPT
     - LangChain, LlamaIndex
     - HuggingFace, Transformers
     - Cohere, Ollama
     - Stable Diffusion, DALL-E
   - Sets `gen_triggered = true` if found

2. **Reliance-Critical AI Detection:**
   - Scans for ML/AI libraries used for safety-critical decisions:
     - TensorFlow, PyTorch, Keras
     - Scikit-learn, XGBoost, LightGBM
     - ONNX, CoreML, TFLite
     - MLflow, BentoML, Triton
   - Sets `rel_triggered = true` if found

3. **Profile Update:**
   - Merges auto-detected flags with user declarations
   - `uses_genai = user_declared OR gen_triggered`
   - `uses_rel_ai = user_declared OR rel_triggered`
   - Stores raw detection flags for honesty check (S8)

**Output:** Updated ProjectProfile with AI/ML detection flags

**Impact on Controls:**
- If `gen_triggered = true`: Activates generative AI compliance controls
- If `rel_triggered = true`: Activates reliance-critical AI controls
- These additional controls are added to the control set for S4 filtering

**Timeline:** 2–10 seconds (depends on repository size)

---

### Stage 4: Filter Controls (S4)

**Purpose:** Select which compliance controls apply to your project.

**What Happens:**

1. **Control Eligibility Check:**
   - Retrieves all controls from registry
   - Filters by:
     - **Assurance level:** Only controls at or below your assurance level apply
     - **AI detection:** Controls marked for GenAI/RelAI only apply if those flags are set
     - **Registry version:** Only controls in your selected registry version
     - **Project type:** Filters by user-facing, backend, API, etc.

2. **Route to S5:**
   - **T1 Controls** (deterministic, plugin-scannable): Routed to S5 plugin runner
   - **T2 Controls** (require AI verification): Routed to S5-LLM runner
   - **T3 Controls** (design-only, manual): Flagged for supplementary declaration

3. **Active Control Set:**
   - Final list of controls to be checked
   - Excludes controls that don't apply to your project
   - Reduces noise and focuses audit scope

**Output:** 
- `active_controls`: List of T1/T2 controls to check via S5
- `supplement_entries`: List of T3 controls requiring manual artefact submission

**Example:**
- Total controls in registry: 120
- Filters: Assurance level 2, GenAI detected
- Active controls selected: 45 (others don't apply)

**Timeline:** < 1 second

---

## Phase 2: Evidence Gathering

This phase scans your code against all applicable controls and collects evidence.

### Stage 5: Run Plugins (S5)

**Purpose:** Execute automated scanners against all active T1 and T2 controls in parallel.

**What Happens:**

1. **Plugin Discovery:**
   - System loads all plugin classes from `s5_plugins` directory
   - Each plugin is a specialized scanner for specific controls
   - Examples of plugin types:
     - File existence checker (looks for required files)
     - Dependency analyzer (scans package manifests)
     - Configuration validator (checks security configs)
     - Code pattern matcher (looks for security implementations)

2. **Plugin Execution (Parallel):**
   - Maximum 8 worker threads running simultaneously
   - Each plugin runs against:
     - Every file in the manifest (via read-only helpers)
     - Every active control it supports
   - Plugins have 30-second timeout per control (prevents hangs)

3. **Plugin Safety Enforced:**
   - Plugins can ONLY read files as text
   - No subprocess execution, no imports, no dynamic code loading
   - Read helpers provided: file paths, SHA hashes, dependency lists
   - All file access goes through secure readers

4. **Raw Findings Collection:**
   - For each plugin × control combination, produces a `RawFinding`:
     - `plugin_id`: Which plugin created this finding
     - `control_id`: Which control this evidence supports
     - `evidence_found`: List of paths/snippets that support a PASS
     - `missing`: List of expected artefacts NOT found
     - `confidence`: Float 0–1 (how certain the plugin is)
     - `evidence_locations`: Line-level file + line numbers for T1 controls
     - `issue_locations`: Locations of active problems (T1 controls)
     - `timed_out`: Boolean flag if plugin exceeded 30-second limit

**Output:** Flat list of `RawFinding` objects (one per plugin × control)

**Key Characteristics:**
- **Deterministic:** Same code always produces same findings
- **Comprehensive:** All controls checked in parallel
- **Fast:** 8-worker pool keeps execution quick
- **Safe:** No code execution, read-only file access

**Example Finding:**
```json
{
  "plugin_id": "dependency_checker",
  "control_id": "SEC-001-TLS",
  "evidence_found": ["requirements.txt contains cryptography>=38.0"],
  "missing": [],
  "confidence": 0.95,
  "evidence_locations": [
    {
      "file": "requirements.txt",
      "line": 42,
      "snippet": "cryptography==38.0.4"
    }
  ]
}
```

**Timeline:** 10–60 seconds (depends on control complexity and repository size)

---

### Stage 6: Tag Findings (S6)

**Purpose:** Organize raw findings by type, confidence, and relevance.

**What Happens:**

1. **Finding Aggregation:**
   - Groups findings by control ID
   - Aggregates multiple plugins' findings for the same control
   - De-duplicates evidence

2. **Confidence Scoring:**
   - Combines confidence scores from multiple plugins
   - Uses weighted average or max confidence
   - Flags low-confidence findings for review

3. **Evidence Type Tagging:**
   - Categorizes evidence by type:
     - File present/absent
     - Dependency version
     - Code snippet match
     - Configuration value
   - Enables filtering and analysis downstream

4. **Overlay Tracking (for AI controls):**
   - For T2 controls with sub-conditions:
     - Tags which sub-conditions each finding supports
     - Tracks evidence spans (verbatim quotes)
   - Prepares for S9 LLM annotation

**Output:** Tagged and aggregated RawFinding objects, organized by control

**Timeline:** < 1 second

---

### Stage 7: Evidence Decision (S7)

**Purpose:** Make the final deterministic verdict for each control based on evidence.

**What Happens:**

1. **Per-Control Verdict Logic:**
   - Reviews all tagged findings for the control
   - Applies decision rules based on control type

2. **For T1 Controls (Automated):**
   - **Evidence Found (✓):** All plugins found supporting evidence with high confidence
   - **Partial (~):** Some evidence found; some gaps remain
   - **Missing (✗):** No supporting evidence found
   - **Not Triggered:** Control doesn't apply to this project
   - Decision is DETERMINISTIC — always same result for same code

3. **For T2 Controls (AI-Verified):**
   - Reserved for S5-LLM stage (see below)

4. **For T3 Controls (Design-Only):**
   - Marked as **Not Evaluable** until supplementary artefact provided
   - Later marked Partial (~) if artefact submitted, Missing (✗) if not

5. **Severity Assignment:**
   - Based on control criticality:
     - **Critical:** Security-critical control failures
     - **Major:** Important controls with gaps
     - **Minor:** Best-practice controls
     - **Action Required:** Gap needing remediation
     - **Info:** Informational findings
     - **None:** No issue

6. **Evidence Location Recording:**
   - For each verdict, captures:
     - File paths where evidence was found
     - Line numbers for exact location
     - Snippet text for context
     - Issue locations (where problems are)
   - Enables manual verification by auditors

**Output:** `EvidenceResult` objects (one per control) containing:
- `control_id`: Which control
- `outcome`: Final verdict (evidence_found | partial | missing | not_triggered | not_evaluable)
- `severity`: Critical/major/minor/action_required/info/none
- `evidence_paths`: Files where evidence was found
- `evidence_locations`: Line-level locations with snippets
- `issue_locations`: Where problems are located

**Example Decision:**
```json
{
  "control_id": "SEC-001-TLS",
  "outcome": "evidence_found",
  "severity": "critical",
  "evidence_paths": ["src/server.py", "requirements.txt"],
  "evidence_locations": [
    {
      "file": "src/server.py",
      "line": 127,
      "snippet": "ssl_context = ssl.create_default_context()"
    }
  ]
}
```

**Timeline:** < 1 second

---

## Phase 3: Validation & Reporting

This phase verifies consistency, generates human-readable summaries, and seals the final audit.

### Stage 5-LLM: Bridge LLM Scanner (for T2 Controls)

**Purpose:** Verify sub-conditions for T2 (AI-required) controls using deterministic LLM logic.

**Background:** Some controls cannot be checked by simple pattern matching because they require understanding design decisions, policies, and architectural choices. These are T2 controls.

**What Happens:**

1. **Sub-Condition Collection:**
   - Retrieves the specific control from registry
   - Extracts enumerated sub-conditions (3–5 yes/no criteria)
   - Example for "AI Design Review" control:
     - Condition 1: "Does an AI design review process exist?"
     - Condition 2: "Is the process documented?"
     - Condition 3: "Are reviewers trained on AI risks?"

2. **Step 1 — File Selector (Haiku):**
   - AI reads all file paths in the repository
   - Selects top 5 most relevant files for the control
   - Returns: List of file paths + reasoning
   - **Cached:** Same repo hash = same file selection
   - **Temperature 0:** Deterministic (no randomness)

3. **Step 2 — Sub-Condition Verifier (Sonnet):**
   - AI reads the selected files (capped at 3,000 chars each)
   - For EACH sub-condition, answers:
     - **Present?** Yes or No (boolean)
     - **Evidence span:** Verbatim quote from the file proving it
     - **Confidence:** 0–1 score (how certain)
   - AI is FORBIDDEN from saying "pass/partial/missing" — only returns booleans
   - **Output:** List of `SubConditionVerdict` objects
   - **Cached:** Same inputs = same verdicts

4. **Confidence Gate:**
   - If verdict confidence < 0.6: marked as "held"
   - Held verdicts don't count toward the final status
   - Prevents low-confidence AI verdicts from flipping a verdict

5. **Deterministic Mapping:**
   - **All conditions present → Evidence Found (✓)**
   - **Some present + some held → Partial (~)**
   - **None present → Missing (✗)**
   - Mapping is deterministic — always same result for same booleans

**Output:** `LLMFinding` for each T2 control containing:
- `control_id`: Which control
- `outcome`: evidence_found | partial | missing
- `confidence`: Overall confidence
- `selected_files`: Files the selector chose
- `reasoning`: Why those files were chosen
- `quoted_evidence`: Verbatim spans supporting the verdict
- `sub_conditions`: List of `SubConditionVerdict` with individual booleans
- `cache_hit`: True if this was served from cache (identical repo hash)

**Safety Guardrails:**
- LLM cannot say "certified", "compliant", "passed", "failed", or "legally required"
- Only references explicitly detected evidence
- Temperature 0 for determinism
- All inputs are cached by workspace hash for reproducibility

**Timeline:** 5–15 seconds per control (varies by file size)

---

### Stage 8: Consistency Check (Honesty Check)

**Purpose:** Verify that declarations match detected evidence (catch discrepancies).

**What Happens:**

1. **Declaration vs. Detection Comparison:**
   - Compares what you DECLARED (in Stage 1):
     - `uses_genai`: "Are you using generative AI?"
     - `uses_rel_ai`: "Are you using ML for safety-critical decisions?"
   - Against what the SYSTEM FOUND (in Stage 3):
     - `gen_triggered`: Actually detected GenAI imports?
     - `rel_triggered`: Actually detected ML imports?

2. **Discrepancy Detection:**
   - **Flag:** Declared `uses_genai=true` but `gen_triggered=false` → Warning
   - **Flag:** Declared `uses_genai=false` but `gen_triggered=true` → Warning
   - **Flag:** Declared `uses_rel_ai=true` but `rel_triggered=false` → Warning
   - **Flag:** Declared `uses_rel_ai=false` but `rel_triggered=true` → Warning

3. **Escalation Hints:**
   - Creates `EscalationHint` objects for discrepancies
   - Severity levels:
     - **INFO:** Minor discrepancy (easily explained)
     - **WARNING:** Significant mismatch (possible omission or false declaration)
     - **CRITICAL:** Major issue (suggests audit integrity problem)

**Output:** List of `EscalationHint` objects if discrepancies found

**Example:**
```json
{
  "control_id": "GEN-001-USAGE",
  "hint": "You declared uses_genai=false but code contains 'from anthropic import Anthropic'",
  "severity": "WARNING"
}
```

**Purpose:** Catches mistakes in your declaration before final audit submission.

**Timeline:** < 1 second

---

### Stage 9: Human Summary (LLM Annotation)

**Purpose:** Generate readable, human-friendly explanations for each control.

**What Happens:**

1. **For Each Control:**

   a. **Gather Deterministic Facts:**
   - What evidence was found (from S7)
   - What evidence is missing (from S7)
   - The control's outcome verdict
   - Assurance level and severity

   b. **Generate Explanations:**
   - **Developer Explanation** (max 150 words):
     - Technical explanation of findings
     - Why the evidence matters
     - What's missing and why it's important
     - Suitable for engineers
   - **Student Summary** (max 80 words):
     - Plain-language version
     - No jargon
     - Suitable for non-technical stakeholders

   c. **Generate Remediation Steps** (if gaps exist):
   - AI proposes specific actions to close gaps
   - Bound to the exact failed condition (not generic advice)
   - Each step is actionable and concrete
   - Example: "Add `if __name__ == '__main__': rate_limiter.start()`"

2. **Constraint Guardrails:**
   - AI cannot invent new gaps (only references detected findings)
   - Cannot use words: "certified", "compliant", "passed", "failed", "legally required"
   - Must reference only explicitly detected evidence
   - Temperature 0 (deterministic)

3. **Cache for Idempotency:**
   - Cache key: hash(workspace_hash + control_id + plugin_versions + registry_version)
   - Same code → same explanation (reproducible)
   - Shows `cache_hit = true` if served from cache

**Output:** `LLMAnnotation` for each control containing:
- `control_id`: Which control
- `developer_explanation`: Technical prose (max 150 words)
- `student_summary`: Plain-language summary (max 80 words)
- `what_is_present`: Deterministic list of found evidence
- `what_is_missing`: Deterministic list of gaps
- `remediation_steps`: List of specific actions to close gaps
- `doc_classification`: ADEQUATE | NEEDS_IMPROVEMENT | ABSENT
- `cache_hit`: Whether this was served from cache

**Example Output:**
```json
{
  "control_id": "SEC-001-TLS",
  "developer_explanation": "Your application uses Python's ssl module with default certificates. This is good for basic security. However, no evidence of certificate pinning was found, which is recommended for high-security applications.",
  "student_summary": "Your code uses secure HTTPS connections. However, we didn't find extra security measures to prevent man-in-the-middle attacks.",
  "what_is_present": [
    "ssl_context = ssl.create_default_context() in src/server.py:127",
    "cryptography>=38.0 in requirements.txt"
  ],
  "what_is_missing": [
    "Certificate pinning implementation",
    "HPKP (HTTP Public Key Pinning) headers"
  ],
  "remediation_steps": [
    {
      "step": 1,
      "action": "Install certifi library: pip install certifi",
      "detail": "Enables certificate management and pinning"
    },
    {
      "step": 2,
      "action": "Add certificate pinning to main.py",
      "detail": "See https://docs.python-requests.org/en/latest/user/advanced/#ssl-cert-verification"
    }
  ]
}
```

**Timeline:** 20–60 seconds (depends on control complexity)

---

### Stage 10: Build Report (Assemble Audit)

**Purpose:** Combine all results into a complete, audit-ready document.

**What Happens:**

1. **Aggregate All Stages:**
   - Combines results from S7 (Evidence Decision) + S9 (Annotations)
   - Merges S8 (Honesty Check) findings if any
   - Includes manifest from S2 (for reproducibility)

2. **Structure Final Report:**
   - **Metadata:**
     - Project ID, name, version
     - Audit timestamp (when this audit was run)
     - Code commit SHA (which version was audited)
     - Workspace hash (integrity seal)
     - Registry version used
   - **Summary Counts:**
     - Total controls: 120
     - Controls active: 45
     - Evidence Found: 28
     - Partial: 10
     - Missing: 5
     - Not Triggered: 2
   - **Per-Control Details:**
     - Control ID and title
     - Outcome (✓/~/✗)
     - Severity
     - Evidence locations (file + line)
     - Developer explanation + student summary
     - Remediation steps
     - Sub-condition verdicts (for T2 controls)
   - **Audit Trail:**
     - All findings in chronological order
     - All decisions with reasoning
     - All cache hits (for reproducibility proof)

3. **Format for Distribution:**
   - JSON format (for systems/automation)
   - HTML report (for web viewing)
   - PDF download (for sharing/archiving)

**Output:** Complete audit report structure ready for signing

**Timeline:** < 1 second

---

### Stage 11: Seal Audit (Finalize & Sign)

**Purpose:** Cryptographically seal the audit to prevent tampering and enable reproducibility verification.

**What Happens:**

1. **Compute Audit Hash:**
   - Computes SHA-256 over the entire report structure
   - Includes: all verdicts, evidence, explanations, metadata
   - Results in immutable hash representing this exact audit

2. **Create Audit Trail:**
   - Records:
     - Audit ID (unique identifier)
     - Timestamp (when audit was completed)
     - Workspace hash from S2 (code integrity seal)
     - Audit hash from this stage (report integrity seal)
     - All stage versions (for reproducibility)

3. **Sign Report:**
   - Cryptographically signs the audit hash
   - Signature proves report has not been modified since generation
   - Signature can be verified by auditors/regulators

4. **Enable Reproducibility Check:**
   - If you run audit again with same code:
     - Workspace hash will be identical
     - Stage outputs will be identical (deterministic)
     - Final audit hash will be identical
     - Signature will match
   - Proves the audit is reproducible and not tampered with

5. **Store Audit Record:**
   - Stores complete audit record in database
   - Immutable record for compliance documentation
   - Can be retrieved and verified later

**Output:** 
- Signed audit report
- Audit ID for reference
- Audit timestamp for records
- Reproducibility proof via matching hashes

**Timeline:** < 1 second

---

## Control Types & Condition Verification

The system handles three different types of controls, each with different verification strategies.

### T1 Controls: Automated Pattern Matching

**What They Are:**
Controls that can be checked by scanning code for specific patterns, files, configurations, or dependencies.

**Examples:**
- "Are dependencies pinned to specific versions?"
- "Is TLS/HTTPS configured?"
- "Are common secrets patterns absent from code?"
- "Are logging libraries present?"
- "Are security headers configured?"

**How They're Verified:**
1. Plugin scans code/config/manifest files
2. Looks for exact patterns or files
3. Returns binary result: found or not found
4. No interpretation needed

**Possible Verdicts:**
- **✓ Evidence Found:** Plugin found strong evidence the control is implemented
- **~ Partial:** Some evidence found but gaps remain
- **✗ Missing:** No evidence the control is implemented
- **Not Triggered:** Control doesn't apply to this project
- **Not Evaluable:** Cannot determine (rare for T1)

**Characteristic:** Deterministic — same code always produces same verdict

**Timeline:** Seconds per control

---

### T2 Controls: AI-Verified Sub-Conditions

**What They Are:**
Controls that require understanding design decisions, architectural choices, or policies. Cannot be verified by simple pattern matching because they require reasoning about documentation and code context.

**Examples:**
- "Is there an AI design review process and is it documented?"
- "Are team members trained on AI risks?"
- "Is an impact assessment completed and documented?"
- "Are privacy considerations documented in design?"

**How They're Verified:**

**Step 1: File Selection (Haiku AI)**
- Haiku AI reads all file paths in the repository
- Selects top 5 files most likely to contain evidence
- Returns file list + reasoning
- This step is cached (same repo = same files)

**Step 2: Sub-Condition Verification (Sonnet AI)**
- For each sub-condition of the control:
  - AI reads selected files (3,000 char limit each)
  - Answers: **Is this condition present? Yes or No**
  - Provides: **Evidence span (verbatim quote)**
  - Provides: **Confidence score (0–1)**
- AI is forbidden from saying "pass/partial/missing" — only returns booleans
- This step is cached (same inputs = same booleans)

**Step 3: Confidence Gate**
- If confidence < 0.6: verdict marked as "held"
- Held verdicts don't count toward final status
- Prevents uncertain AI verdicts from flipping the control

**Step 4: Deterministic Mapping**
- All conditions met → **✓ Evidence Found**
- Some met + some held → **~ Partial**
- None met → **✗ Missing**

**Possible Verdicts:**
- **✓ Evidence Found:** All sub-conditions verified with high confidence
- **~ Partial:** Some sub-conditions verified, others held or missing
- **✗ Missing:** No sub-conditions verified
- **Not Evaluable:** Cannot determine (e.g., insufficient files)

**Characteristic:** Deterministic when using temperature 0; cached for reproducibility

**Timeline:** 5–15 seconds per control

**Example T2 Control & Sub-Conditions:**

**Control:** "AI Design Review Process"

**Sub-Condition 1: Process Exists**
- Question: "Does the company have a defined AI design review process?"
- Verifier reads: design_process.md, governance.md, dev_guide.md
- Finds: "All AI features undergo design review by ethics team"
- Result: **Present ✓** (confidence 0.95)

**Sub-Condition 2: Process Documented**
- Question: "Is the AI design review process formally documented?"
- Verifier finds: "See section 3.2 of governance_handbook.pdf"
- Result: **Present ✓** (confidence 0.90)

**Sub-Condition 3: Reviewers Trained**
- Question: "Evidence that reviewers are trained on AI risks?"
- Verifier searches: No training records, no cert references found
- Result: **Not Present ✗** (confidence 0.85)

**Final Mapping:**
- Conditions present: 2 of 3
- No held verdicts (all had high confidence)
- Overall result: **~ Partial**

---

### T3 Controls: Manual Declaration & Artefacts

**What They Are:**
Controls that cannot be verified by automated scanning because they involve:
- Governance & board decisions
- Legal agreements & contracts
- Policies that exist outside the codebase
- Organizational practices
- Personnel training & credentials

**Examples:**
- "Has the board approved AI use in this product?"
- "Are data processing agreements in place?"
- "Have employees completed ethics training?"
- "Is there a data breach notification process?"

**How They're Verified:**

1. **System Cannot Check Automatically:**
   - Policy documents aren't in the code repository
   - Board decisions aren't code artifacts
   - Training records are external
   - Contracts are separate documents

2. **You Provide Evidence:**
   - Either: Link to artefact (document path, URL, ID)
   - Or: Formal declaration ("Yes, we have this")

3. **Auditor Verifies:**
   - During compliance review, auditor checks the provided artefact
   - Confirms it meets the control requirement
   - Signs off on the finding

**Possible Verdicts:**
- **~ Partial:** You provided artefact → assumed valid, pending auditor review
- **✗ Missing:** You did not provide artefact → control fails until you do
- **✓ Evidence Found:** Auditor has verified the artefact and approved

**Characteristic:** Requires your action to close; auditors verify during review

**Timeline:** Depends on your response

**Example T3 Control:**

**Control:** "Board Approval for AI Use"
- System message: "This control requires evidence of board approval for AI features. Please provide the board meeting minutes or approval memo."
- What you can do:
  - Upload board_meeting_minutes_2024-Q1.pdf
  - Link to governance.sharepoint.com/board-approvals
  - Write: "Board approved AI use in Dec 2023 — see governance hub"
- System result: **~ Partial** (awaiting auditor verification)
- After audit review: Auditor either confirms (✓ Evidence Found) or rejects (✗ Missing)

---

## What Gets Reported

Your final audit report includes:

### 1. Executive Summary
- **Total Controls Evaluated:** How many controls applied to your project
- **Verdict Breakdown:**
  - Count of ✓ Evidence Found
  - Count of ~ Partial
  - Count of ✗ Missing
  - Count of ⊘ Not Triggered
- **Severity Distribution:** Breakdown by critical/major/minor
- **Audit Reproducibility:** Hash and timestamp for verification

### 2. Per-Control Details

For each control, you get:

**A. Control Metadata**
- Control ID
- Control Title
- Assurance Tier (1, 2, or 3)
- Control Type (T1, T2, or T3)

**B. Verdict & Evidence**
- Outcome: ✓ | ~ | ✗ | ⊘
- Severity: critical | major | minor | action_required | info | none
- Confidence Score: 0.0–1.0
- Evidence Locations:
  - File path
  - Line number (1-based)
  - Code snippet (verbatim text)
  - Explanation of why this is significant

**C. What Was Found**
- List of evidence discovered
- File paths where evidence was found
- Specific configurations/dependencies detected

**D. What Was Missing**
- List of gaps
- Expected artifacts not found
- Recommended additions

**E. Human Explanations**
- **Developer Explanation:** Technical summary (max 150 words)
  - What the evidence means
  - Why it matters for this control
  - Context for engineers
- **Student Summary:** Plain-language summary (max 80 words)
  - No jargon
  - Suitable for non-technical readers
  - High-level overview

**F. Remediation Steps** (if gaps exist)
- Specific, actionable steps to close the gap
- Ordered by priority
- Example:
  ```
  Step 1: Add rate-limiting library
  Action: pip install flask-limiter
  
  Step 2: Configure rate limiter in app.py
  Action: See code example in governance_guide.md
  
  Step 3: Test rate limiting under load
  Action: Use load_test.py in test suite
  ```

**G. Sub-Condition Details** (for T2 controls)
- For each sub-condition:
  - Condition name
  - Was it present? Yes/No
  - Evidence span (verbatim quote)
  - Confidence score
  - Was the verdict held? (too low confidence)

### 3. Audit Metadata

**For Reproducibility:**
- Audit ID (unique identifier)
- Audit Timestamp (when this audit was generated)
- Code Commit SHA (which version of code was audited)
- Workspace Hash (integrity hash of all files)
- Registry Version (which controls were used)
- Registry Hash (integrity of control definitions)

**For Trust:**
- Audit Signature (cryptographic proof this report hasn't been modified)
- Cache Hit Tracking (which findings were cached vs. freshly computed)
- Pipeline Versions (which versions of plugins/LLM ran)

**For Compliance:**
- Assurance Level Selected
- AI Usage Declarations (what you said you use)
- AI Detection Results (what was found)
- Consistency Flags (discrepancies between declaration and detection)

### 4. Detailed Findings

**Complete Evidence Trail:**
- Every file scanned
- Every plugin result
- Every LLM determination
- Every confidence score

**For Manual Verification:**
- You can cross-check every finding
- Go to the file and line number
- See the exact evidence

---

## Key Metrics & Guarantees

### Performance

| Metric | Value |
|--------|-------|
| **Total Pipeline Time** | 2–5 minutes |
| S1 Intake | < 1 second |
| S2 Repository Mapping | 30–120 seconds |
| S3 AI Detection | 2–10 seconds |
| S4 Filter Controls | < 1 second |
| S5 Run Plugins | 10–60 seconds |
| S6 Tag Findings | < 1 second |
| S7 Evidence Decision | < 1 second |
| S5-LLM Bridge (if applicable) | 5–15 sec/control |
| S8 Consistency Check | < 1 second |
| S9 Generate Summaries | 20–60 seconds |
| S10 Build Report | < 1 second |
| S11 Seal Audit | < 1 second |

### Determinism & Reproducibility

| Guarantee | What It Means |
|-----------|---------------|
| **Same Code = Same Audit** | If you run the audit twice on identical code, you get identical results |
| **Workspace Hash Proof** | SHA-256 hash of all files proves code hasn't changed |
| **Signed Audit Trail** | Cryptographic signature prevents tampering |
| **Cached Lookups** | Identical inputs (same code, registry, plugins) use cache for speed |
| **Temperature 0 LLM** | AI uses deterministic settings (no randomness) |

### Security

| Guarantee | What It Means |
|-----------|---------------|
| **No Code Execution** | Files are read only; no subprocess, no imports, no dynamic code |
| **Secret Masking** | API keys, passwords, tokens are redacted before storage |
| **Read-Only File Access** | Plugins can only read files through safe readers |
| **Timeout Protection** | Plugins have 30-second timeout to prevent hangs |
| **Isolated Execution** | Plugins run in sandboxed worker threads |

### Audit Quality

| Guarantee | What It Means |
|-----------|---------------|
| **Evidence Locations** | Every finding includes file + line number for verification |
| **Confidence Scoring** | All verdicts have 0–1 confidence scores |
| **Sub-Condition Breakdown** | T2 controls show individual boolean results |
| **Consistency Checks** | Declaration vs. detection mismatches are flagged |
| **Human Verification** | Auditors can manually check any finding |

---

## Workflow Example: A Complete Audit

### Scenario: A Python Web Application Using Claude AI

**Your Project:**
- GitHub repo: `github.com/company/ai-assistant-app`
- Uses: Flask (web), Anthropic SDK (Claude), PostgreSQL
- You declared: `uses_genai = true`, `assurance_level = 2`

### Step-by-Step Execution

**Stage 1: Intake**
- ✓ GitHub URL provided
- ✓ Registry loaded
- Project ID created: `proj-2024-ai-app-001`

**Stage 2: Repository Mapping (45 seconds)**
- Cloned repository: 234 files, 8.2 MB
- Computed manifest: all files hashed
- Found secrets: 2 API keys in `.env.example` → redacted
- Workspace hash: `a7f3b9c2e...`

**Stage 3: AI Detection (3 seconds)**
- ✓ `from anthropic import Anthropic` found
- `gen_triggered = true`
- `uses_genai` updated to: `true`

**Stage 4: Filter Controls (< 1 second)**
- Total registry controls: 120
- Filters applied:
  - Assurance level ≤ 2: 95 controls
  - GenAI controls activated: +18 controls
  - Not triggered (web-only): -35 controls
- **Active controls: 45**

**Stage 5: Run Plugins (35 seconds)**
- 8 worker threads
- 45 controls × 3 plugins = 135 plugin runs
- Results:
  - 28 controls: strong evidence
  - 12 controls: partial evidence
  - 5 controls: no evidence
  - Raw findings: 142 total

**Stage 6: Tag Findings (< 1 second)**
- Aggregated by control
- Organized by confidence
- De-duplicated cross-plugin findings

**Stage 7: Evidence Decision (< 1 second)**
- 28 controls: ✓ Evidence Found
- 12 controls: ~ Partial
- 5 controls: ✗ Missing
- Results: `EvidenceResult` for each

**Stage 5-LLM: Bridge LLM (42 seconds, for 6 T2 controls)**
- T2 Control "AI Design Review":
  - File selector: chose `ai_governance.md`, `design_process.md`, `ethics_handbook.md`
  - Sub-condition 1 (process exists): ✓ Present (confidence 0.94)
  - Sub-condition 2 (documented): ✓ Present (confidence 0.91)
  - Sub-condition 3 (trained): ~ Held (confidence 0.58, below threshold)
  - Result: ~ Partial (2 of 3, 1 held)
- 5 other T2 controls: similar process
- Total cached: 2 (identical repo hash seen before)

**Stage 8: Consistency Check (< 1 second)**
- You declared: `uses_genai = true`
- System found: `gen_triggered = true`
- Result: ✓ Consistent (no flags)

**Stage 9: Generate Summaries (38 seconds, for 45 controls)**
- Per-control explanations generated
- 12 remediation guides written (for the 12 Partial controls)
- 5 remediation guides written (for the 5 Missing controls)
- All cached where applicable

**Stage 10: Build Report (< 1 second)**
- Assembled all results
- Formatted for HTML/PDF export

**Stage 11: Seal Audit (< 1 second)**
- Audit hash computed: `f2d8e1a7c...`
- Report signed
- Audit ID assigned: `audit-2024-06-15-0847`

### Final Report

```
ETHIKSA CER AUDIT REPORT
=======================

Project: ai-assistant-app (proj-2024-ai-app-001)
Audit Date: 2024-06-15 08:47 UTC
Code Commit: abc123def456...
Workspace Hash: a7f3b9c2e...
Audit ID: audit-2024-06-15-0847
Audit Signature: [verified ✓]

SUMMARY
-------
Total Controls: 45 active
✓ Evidence Found: 28 (62%)
~ Partial: 12 (27%)
✗ Missing: 5 (11%)

VERDICT BREAKDOWN BY SEVERITY
------------------------------
Critical:
  ✓ 8, ~ 2, ✗ 1

Major:
  ✓ 12, ~ 5, ✗ 2

Minor:
  ✓ 8, ~ 5, ✗ 2

TOP CONTROLS NEEDING ATTENTION
-------------------------------
1. AI Design Review Process (T2, Major) — ~ Partial
   Missing: Evidence that team is trained on AI risks
   Remediation: Enroll team in AI ethics certification

2. Rate Limiting (T1, Critical) — ✗ Missing
   Expected: Rate limiter in Flask app
   Remediation: Install Flask-Limiter library

3. Privacy Impact Assessment (T2, Major) — ✗ Missing
   Missing: Evidence of PIA for user data handling
   Remediation: Complete privacy impact assessment (template provided)

[Full 45 controls listed with details...]
```

### Total Pipeline Execution Time: 2 minutes 47 seconds

---

## For Auditors & Compliance Teams

### How to Verify an Audit

1. **Check Audit Signature:**
   - Verifies report has not been modified since generation
   - Command: `audit verify audit-2024-06-15-0847.json`

2. **Reproduce the Audit:**
   - Use same code commit (SHA recorded in audit)
   - Run audit again
   - Workspace hash should match exactly
   - Final audit hash should match
   - Proves audit is deterministic and trustworthy

3. **Verify Specific Findings:**
   - Go to file + line number recorded in evidence location
   - Read the code
   - Confirm the evidence matches
   - Cross-check with remediation guidance

4. **Check Sub-Condition Verdicts (T2 Controls):**
   - Review the individual sub-condition booleans
   - Read the evidence spans (verbatim quotes)
   - Assess the AI verifier's confidence score
   - Check if any verdicts were held (low confidence)

5. **Review Cache Hits:**
   - Identifies which findings were cached vs. freshly computed
   - Ensures determinism is being achieved

---

## Frequently Asked Questions

### Q: Can the system miss security issues?
**A:** The system finds evidence-based issues. Some security issues may not leave detectable traces in the codebase (e.g., social engineering vulnerabilities). The audit is thorough but not exhaustive; it complements other security reviews.

### Q: Are the LLM summaries always accurate?
**A:** LLM summaries smooth pre-determined facts (from S7). The LLM cannot invent findings or gaps. Confidence gates (S9-LLM step) prevent low-confidence verdicts from being reported. Auditors review final summaries before submission.

### Q: Can I challenge a finding?
**A:** Yes. Every finding includes the exact file and line number. If you believe a finding is incorrect:
1. Go to the file and line number
2. Review the code
3. File an appeal with the audit team
4. Auditors review the evidence and confirm/revoke the finding

### Q: What if my code changes?
**A:** Run the audit again. Workspace hash will be different, plugins will re-run, and a new audit will be generated. The system is designed for continuous auditing.

### Q: How long does an audit take?
**A:** 2–5 minutes end-to-end, depending on:
- Repository size (S2 clone time)
- Number of active controls (S5 plugin runs)
- Complexity of T2 controls (S5-LLM inference)

### Q: Can auditors see the raw plugin findings?
**A:** Yes. The full audit report includes:
- Raw plugin findings (before evidence decision)
- Confidence scores
- Evidence locations
- Cache hit information

Auditors can review the complete evidence trail.

### Q: Is my code stored after the audit?
**A:** No. Code is extracted to temporary directories and deleted after S2 manifest is computed. Only the manifest (file paths + hashes) and findings are retained for the audit record.

### Q: Can T3 controls be automated later?
**A:** If the control's evidence becomes automatable (e.g., you store board approvals in a code repository), it can be migrated to T1 or T2 in a future registry version.

---

## Summary

The Ethiksa CER system is a fully automated, deterministic, and auditable compliance platform that:

✓ **Scans your code** for security, safety, and ethical compliance patterns  
✓ **Generates evidence-based verdicts** with exact file + line references  
✓ **Explains findings clearly** in both technical and plain-language formats  
✓ **Provides remediation guidance** tailored to each gap  
✓ **Ensures reproducibility** through cryptographic sealing and caching  
✓ **Enables verification** by auditors through transparent audit trails

The three-phase pipeline (Input → Evidence → Validation) completes in 2–5 minutes and produces a comprehensive, trustworthy compliance audit ready for regulatory submission, investor review, or internal governance.

---

**Document Version:** 1.0  
**Last Updated:** 2024-06-15  
**Audience:** Stakeholders, Auditors, Compliance Teams, Engineers