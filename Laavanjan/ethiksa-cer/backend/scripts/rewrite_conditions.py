"""Rewrite the `conditions` list for every control in plain, concrete English.

The original wording was technically correct but dense and abstract. This
script replaces it with shorter, more vivid sentences that a non-specialist
can scan quickly. The number of conditions per control is preserved (1–4)
and the meaning is preserved — only the phrasing changes.

Run once after deploy from repo root:
    python backend/scripts/rewrite_conditions.py

Idempotent — re-running with no edits is a no-op.
"""

from __future__ import annotations

import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Plain-English condition rewrites — one list per control.
# Tone: concrete, specific, 6–14 words, present tense.
# ---------------------------------------------------------------------------

CONDITIONS: dict[str, list[str]] = {
    # ── Governance & Accountability ────────────────────────────────────────
    "GOV-01": [
        "A specific person or team is named as accountable for this system.",
        "Code changes require approval from the named owner (CODEOWNERS or CI gate).",
    ],
    "GOV-02": [
        "Documentation says what the system is for.",
        "Documentation says who the intended users are.",
        "Documentation says what the system should NOT be used for.",
    ],
    "GOV-03": [
        "A stakeholder impact assessment document is declared at a known path.",
    ],
    "GOV-04": [
        "An initial project risk assessment document is declared at a known path.",
    ],
    "GOV-05": [
        "Documentation names who oversees the system's operation.",
        "Code enforces those oversight roles (role checks or approval gates).",
    ],
    "GOV-06": [
        "An incident response document exists.",
        "Contacts to escalate to are listed by severity level.",
        "Severity levels are defined (e.g. P0/P1/P2 or critical/major/minor).",
    ],
    "GOV-07": [
        "A monitoring schedule with a stated cadence exists.",
        "A monitoring workflow is set up in code (cron job, GitHub Action, etc.).",
    ],
    "GOV-08": [
        "A change management or version policy document is declared.",
    ],
    "GOV-09": [
        "Policy says to re-evaluate when the model changes.",
        "Policy says to re-evaluate when the data changes.",
        "Policy says to re-evaluate when the deployment changes.",
        "Policy says to re-evaluate after a serious incident.",
    ],
    "GOV-10": [
        "Documentation lists the regulations that apply to this system.",
        "Each regulation is mapped to how the system handles it.",
    ],
    # ── Risk Management & Impact Assessment ────────────────────────────────
    "RISK-01": [
        "Documents the application domain (e.g. healthcare, finance).",
        "Lists the stakeholders the system affects.",
        "Describes the scale — users, decisions per day, or data volume.",
        "Describes the environment the system runs in.",
    ],
    "RISK-02": [
        "States the system's risk tier (low, medium, or high).",
        "Explains the reasoning behind that risk tier.",
    ],
    "RISK-03": [
        "Lists the ethical impacts the system could have.",
        "Ranks the impacts from most to least important.",
        "Describes how each impact will be reduced.",
    ],
    "RISK-04": [
        "A residual risk acceptance record signed by the owner is declared.",
    ],
    "RISK-05": [
        "A maintained project risk register is declared at a known path.",
    ],
    "RISK-06": [
        "A formal definition of when to reassess risk is declared.",
    ],
    # ── Human Oversight & Recourse ─────────────────────────────────────────
    "HUMO-01": [
        "Specific oversight roles are named (not just \"the team\").",
        "Required skills or qualifications for each role are listed.",
        "How a person gets assigned to each role is described.",
    ],
    "HUMO-02": [
        "Code lets a human pause, override, or stop a decision.",
        "Every critical decision path calls that intervention code.",
        "A bypass route lets a human take over when needed.",
    ],
    "HUMO-03": [
        "Users have a way to appeal a decision (endpoint or UI page).",
        "The appeal process is documented.",
    ],
    "HUMO-04": [
        "Critical paths have a timeout.",
        "Retry logic exists for transient failures.",
        "The system can choose not to decide when confidence is low.",
    ],
    "HUMO-05": [
        "A support SLA or dispute-resolution timeline document is declared.",
    ],
    "HUMO-06": [
        "Human approval is required on every high-risk decision path.",
        "Design docs describe these human approval gates.",
    ],
    "HUMO-07": [
        "Every important decision has a human review step.",
        "No path lets the AI make a final consequential decision alone.",
    ],
    # ── Data Governance & Privacy ──────────────────────────────────────────
    "PRIV-01": [
        "Logs avoid storing personal info like names, emails, or user IDs.",
        "Database schemas only collect fields the app actually uses.",
        "Sensitive data is masked or filtered as soon as it's collected.",
    ],
    "PRIV-02": [
        "The legal basis for using data is documented or configured.",
        "The basis type is stated (consent, contract, legitimate interest, etc.).",
        "The scope of what's processed is clearly defined.",
    ],
    "PRIV-03": [
        "The UI tells users they're interacting with AI.",
        "The UI tells users how their data is used.",
        "The same information is also in the documentation.",
    ],
    "PRIV-04": [
        "User data has a defined expiry time (TTL config).",
        "Users can request deletion via an endpoint or a scheduled job.",
        "A retention policy document exists.",
    ],
    "PRIV-05": [
        "Access control (e.g. RBAC) is implemented in code.",
        "Every data, model, and prompt endpoint is protected by it.",
        "Permissions follow least-privilege — no over-access.",
    ],
    "PRIV-06": [
        "Documentation says where the training data came from.",
        "Documentation states the data licence.",
        "Documentation states what the data can and can't be used for.",
    ],
    "PRIV-07": [
        "A cross-border data transfer assessment is declared (if data crosses borders).",
    ],
    "PRIV-08": [
        "Describes the de-identification method (e.g. hashing, generalisation).",
        "Describes how that method was tested or validated.",
        "States the privacy guarantee (e.g. k-anonymity = 5, ε = 0.5).",
    ],
    "PRIV-09": [
        "Synthetic data generation is configured in code.",
        "Documentation explains where the synthetic data comes from.",
        "Bias risks from synthetic data have been assessed.",
        "Limitations of using synthetic data are disclosed.",
    ],
    # ── Fairness & Non-Discrimination ──────────────────────────────────────
    "FAIR-01": [
        "A fairness evaluation script or notebook exists.",
        "Protected groups (e.g. age, gender, race) are named.",
        "Metrics are computed separately for each protected group.",
    ],
    "FAIR-02": [
        "The bias testing plan names which groups to test.",
        "The plan defines which fairness metrics to use.",
        "The plan sets numeric thresholds for acceptable bias.",
    ],
    "FAIR-03": [
        "A bias test result file contains numeric metric values.",
        "Results include a written interpretation.",
        "An outcome is documented (accept, reject, or iterate).",
    ],
    "FAIR-04": [
        "A bias mitigation library is imported in code.",
        "A mitigation experiment script or notebook exists.",
        "Trade-offs of the mitigation are documented.",
    ],
    "FAIR-05": [
        "A threshold configuration file exists.",
        "It names a specific parity metric (e.g. demographic parity).",
        "It defines which groups are compared.",
        "It sets numeric threshold values.",
    ],
    "FAIR-06": [
        "A fairness monitoring script exists.",
        "Monitoring runs on a schedule (cron or CI).",
        "Results are broken down by protected group.",
    ],
    "FAIR-07": [
        "An appeals endpoint or handler exists in code.",
        "The recourse process has a documented timeline.",
        "How outcomes are handled is documented.",
    ],
    # ── Transparency & Explainability ──────────────────────────────────────
    "TRAN-01": [
        "AI disclosure text appears in the UI code.",
        "The documentation matches what the UI says.",
    ],
    "TRAN-02": [
        "Documentation describes how the system can fail.",
        "Documentation describes when the system is uncertain.",
        "User-facing text for these limitations is provided.",
    ],
    "TRAN-03": [
        "An explainability approach is documented.",
        "An explanation endpoint or library is present in code.",
        "Documentation explains why this approach fits the system.",
    ],
    "TRAN-04": [
        "A model card is present.",
        "A system description is present.",
        "Assumptions are documented.",
        "Intended and prohibited uses are stated.",
    ],
    "TRAN-05": [
        "Every request gets a trace ID at the entry point.",
        "Audit logs are written on each decision path.",
    ],
    "TRAN-06": [
        "The decision log schema includes a rationale field.",
        "Logged rationales are structured enough to reconstruct decisions.",
    ],
    "TRAN-07": [
        "Code includes a way to truthfully disclose AI identity when asked.",
        "No code or prompt denies being AI or pretends to be human.",
    ],
    "TRAN-08": [
        "A provenance marking or watermarking library is present.",
        "Generated outputs have provenance metadata attached.",
    ],
    # ── Safety, Robustness & Reliability ───────────────────────────────────
    "SAFE-01": [
        "Safety requirements are documented.",
        "Input validation runs on every external endpoint.",
    ],
    "SAFE-02": [
        "Edge-case test files exist.",
        "Tests cover scenarios beyond the happy path.",
        "Adversarial or abuse cases are tested.",
    ],
    "SAFE-03": [
        "A distribution-shift evaluation script exists.",
        "Out-of-distribution test cases are included.",
        "Robustness results are documented.",
    ],
    "SAFE-04": [
        "A timeout is configured on critical paths.",
        "Retry logic is implemented.",
        "Fallback behaviour is defined when retries fail.",
        "An abstention threshold is set.",
    ],
    "SAFE-05": [
        "A red-team report lists the attack scenarios attempted.",
        "Findings from the red team are documented.",
        "Remediation responses to those findings are documented.",
    ],
    "SAFE-06": [
        "Post-deployment harm signals are defined.",
        "Alerting thresholds for those signals are set.",
        "A response trigger or runbook is in place.",
    ],
    # ── Security, Misuse Prevention & Resilience ───────────────────────────
    "SEC-01": [
        "No hardcoded secrets in production code.",
        "Auth middleware protects every sensitive route.",
        "A threat model document exists.",
    ],
    "SEC-02": [
        "Code defends against prompt injection in LLM-facing paths.",
        "Code prevents data exfiltration through LLM responses.",
        "LLM and agent inputs are validated against a schema.",
    ],
    "SEC-03": [
        "Dependencies are pinned in a lockfile.",
        "An SBOM (software bill of materials) artefact is generated.",
        "CI scans for committed secrets.",
        "Branch protection requires PR review before merge.",
    ],
    "SEC-04": [
        "Rate limiting middleware is configured.",
        "An abuse reporting endpoint exists.",
    ],
    "SEC-05": [
        "A vulnerability management policy is documented.",
        "Automated dependency updates are set up (Dependabot or Renovate).",
        "A CVE disclosure process is documented.",
    ],
    "SEC-06": [
        "The pretrained model's licence is documented.",
        "Known limitations of the model are documented.",
        "A safety testing record for the model exists.",
        "A fitness-for-purpose assessment is documented.",
    ],
    "SEC-07": [
        "A membership inference assessment exists.",
        "A model inversion analysis exists.",
        "Risk level and mitigations are documented for both.",
    ],
    # ── Documentation, Traceability & Auditability ─────────────────────────
    "DOC-01": [
        "Purpose is documented.",
        "Intended users are documented.",
        "Scope and assumptions are documented.",
        "Limitations are documented.",
    ],
    "DOC-02": [
        "Dataset provenance is documented.",
        "Dataset licence is documented.",
        "Collection context is documented.",
        "Use constraints are documented.",
    ],
    "DOC-03": [
        "The model card states intended use.",
        "The model card states forbidden use.",
        "The model card describes the evaluation approach.",
    ],
    "DOC-04": [
        "Decision logs record inputs.",
        "Decision logs record outputs.",
        "Trace IDs link inputs to outputs.",
        "Records are detailed enough to reconstruct a decision.",
    ],
    "DOC-05": [
        "Data version is pinned.",
        "Model version is pinned.",
        "Prompt version is pinned.",
        "Code version is pinned, linked via CHANGELOG or version manifest.",
    ],
    "DOC-06": [
        "The retention policy defines what's retained.",
        "The retention policy defines how long it's retained.",
        "The retention policy defines who can access retained evidence.",
    ],
    "DOC-07": [
        "Logs are configured as append-only or WORM.",
        "An integrity check (hash chain or tamper detection) is in place.",
    ],
    "DOC-08": [
        "A certification-trace design specification is declared.",
    ],
    # ── Accessibility, Inclusion & Human Factors ───────────────────────────
    "ACC-01": [
        "Language accessibility is addressed.",
        "Disability accessibility is addressed.",
        "Device accessibility is addressed.",
        "Usability assumptions are documented.",
    ],
    "ACC-02": [
        "Inclusive design testing evidence is declared (participant or proxy testing).",
    ],
    "ACC-03": [
        "Over-trust risk is addressed (users trusting AI too much).",
        "Automation bias risk is addressed (defaulting to AI even when wrong).",
        "Workflow misuse risk is addressed (using AI outside its scope).",
    ],
    "ACC-04": [
        "User comprehension validation evidence is declared.",
    ],
    "ACC-05": [
        "Vulnerable user protection is documented.",
        "Code enforces those protections (e.g. age verification, content restrictions).",
    ],
    "ACC-06": [
        "A human alternative route exists in code.",
        "The human alternative is documented as mandatory for consequential decisions.",
    ],
    "ACC-07": [
        "No coercive consent patterns are present.",
        "No pre-ticked opt-in boxes are present.",
        "No misleading disclosure patterns are present.",
    ],
    "ACC-08": [
        "A support channel is documented.",
        "An accessible contact endpoint is provided.",
        "Accessibility of the support channel itself is addressed.",
    ],
    # ── Societal & Environmental Well-being ────────────────────────────────
    "SOC-01": [
        "The type of societal benefit is stated.",
        "The beneficiary group is identified.",
        "Criteria for recognising the benefit are stated.",
    ],
    "SOC-02": [
        "A societal harm assessment is declared.",
    ],
    "SOC-03": [
        "A carbon tracking library is imported in code.",
        "A compute budget configuration exists.",
        "Environmental impact documentation exists.",
    ],
    "SOC-04": [
        "A cultural and contextual appropriateness review is declared.",
    ],
    "SOC-05": [
        "A workforce and labour impact assessment is declared.",
    ],
    "SOC-06": [
        "The dual-use assessment lists ways the system could be repurposed.",
        "The risk level for misuse is documented.",
    ],
    "SOC-07": [
        "A harm reporting endpoint is present in code.",
        "Public disclosure documentation exists.",
    ],
    "SOC-08": [
        "Cost barriers to access are considered.",
        "Language barriers to access are considered.",
        "Literacy barriers to access are considered.",
        "Infrastructure barriers to access are considered.",
    ],
}


def main() -> None:
    registry_path = Path(__file__).resolve().parents[2] / "registry" / "controls_v2.json"
    with registry_path.open(encoding="utf-8") as fh:
        controls: list[dict] = json.load(fh)

    missing: list[str] = []
    updated = 0
    for control in controls:
        cid = control.get("id", "")
        new_conditions = CONDITIONS.get(cid)
        if new_conditions is None:
            missing.append(cid)
            continue
        if control.get("conditions") != new_conditions:
            control["conditions"] = new_conditions
            updated += 1

    if missing:
        raise SystemExit(
            f"Missing rewrites for {len(missing)} controls: {missing}"
        )

    with registry_path.open("w", encoding="utf-8") as fh:
        json.dump(controls, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"Rewrote conditions for {updated} controls in {registry_path}")


if __name__ == "__main__":
    main()
