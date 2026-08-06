"""Inject `conditions` (1–4 positive yes/no checks) into every control in
registry/controls_v2.json.

Each list is derived from the existing ``pass_criteria`` text but expressed
as independent positive checks (no AND glue, no "or"-conditions). The LLM
verifier in s5_llm_runner / s9_llm answers each independently and the
deterministic mapper rolls them up:
    all true  → evidence_found / ADEQUATE
    all false → missing / ABSENT
    mixed     → partial / NEEDS_IMPROVEMENT

Run from repo root:
    python backend/scripts/add_conditions.py
"""

from __future__ import annotations

import json
from pathlib import Path

# ---------------------------------------------------------------------------
# Hand-crafted conditions per control (1–4 positive yes/no checks).
# Wording is concrete enough that an LLM can verify against file contents.
# ---------------------------------------------------------------------------

CONDITIONS: dict[str, list[str]] = {
    # ── Governance & Accountability ────────────────────────────────────────
    "GOV-01": [
        "A named accountable role is documented (e.g. in OWNERS, GOVERNANCE.md, or equivalent).",
        "Ownership is enforced via a CODEOWNERS file or a CI approval gate.",
    ],
    "GOV-02": [
        "The system's purpose is documented.",
        "The intended users are documented.",
        "A non-use boundary (what the system should NOT be used for) is documented.",
    ],
    "GOV-03": [
        "A stakeholder impact assessment document is declared at a known path.",
    ],
    "GOV-04": [
        "An initial project risk assessment document is declared at a known path.",
    ],
    "GOV-05": [
        "Oversight roles are clearly defined in documentation.",
        "Code includes oversight enforcement (role checks, approval gates, or equivalent).",
    ],
    "GOV-06": [
        "An incident response document exists.",
        "An escalation chain (owners or contacts by severity) is defined.",
        "Severity levels are defined.",
    ],
    "GOV-07": [
        "A monitoring schedule document exists with a defined cadence.",
        "A monitoring workflow configuration (cron job, GitHub Action, or equivalent) is present.",
    ],
    "GOV-08": [
        "A change management or version governance policy is declared at a known path.",
    ],
    "GOV-09": [
        "The re-evaluation policy covers model-change triggers.",
        "The re-evaluation policy covers data-change triggers.",
        "The re-evaluation policy covers deployment-change triggers.",
        "The re-evaluation policy covers incident triggers.",
    ],
    "GOV-10": [
        "A regulatory mapping document identifies the applicable obligations.",
        "Each obligation is mapped to a specific design response.",
    ],
    # ── Risk Management & Impact Assessment ────────────────────────────────
    "RISK-01": [
        "The system context document addresses the application domain.",
        "The system context document lists stakeholders.",
        "The system context document addresses scale (users, decisions, or data volume).",
        "The system context document addresses the operating environment.",
    ],
    "RISK-02": [
        "A risk classification tier is stated.",
        "A justified rationale for the classification is provided.",
    ],
    "RISK-03": [
        "Ethical impacts are identified.",
        "Identified impacts are prioritised.",
        "Mitigations are noted for the prioritised impacts.",
    ],
    "RISK-04": [
        "A residual risk acceptance record signed by the accountable owner is declared.",
    ],
    "RISK-05": [
        "A maintained project risk register is declared at a known path.",
    ],
    "RISK-06": [
        "A formal definition of reassessment triggers is declared.",
    ],
    # ── Human Oversight & Recourse ─────────────────────────────────────────
    "HUMO-01": [
        "Oversight role documentation names specific roles.",
        "Competence requirements per role are stated.",
        "An assignment or appointment mechanism is described.",
    ],
    "HUMO-02": [
        "Intervention or manual-override code exists.",
        "Critical decision paths invoke the intervention mechanism.",
        "A bypass or override route is available.",
    ],
    "HUMO-03": [
        "A recourse endpoint or recourse UI path is present in code.",
        "The recourse process is documented.",
    ],
    "HUMO-04": [
        "A timeout is configured on critical paths.",
        "Retry logic is implemented.",
        "An abstention threshold is defined.",
    ],
    "HUMO-05": [
        "A support SLA or dispute-resolution timeline document is declared.",
    ],
    "HUMO-06": [
        "Human-in-the-loop gate code is present on all high-risk paths.",
        "HITL gates are documented in the design documentation.",
    ],
    "HUMO-07": [
        "Every consequential decision endpoint has a human review gate.",
        "No fully autonomous final-decision paths exist for consequential outcomes.",
    ],
    # ── Data Governance & Privacy ──────────────────────────────────────────
    "PRIV-01": [
        "Logs do not contain unnecessary PII.",
        "Data schemas show minimisation — only needed fields are collected.",
        "Redaction or filtering is applied at the data collection point.",
    ],
    "PRIV-02": [
        "Lawful basis or consent management is documented or configured.",
        "The basis type (consent, contract, legitimate interest, …) is stated.",
        "The scope of processing is defined.",
    ],
    "PRIV-03": [
        "AI involvement is disclosed in the UI.",
        "A data use notice is presented in the UI.",
        "Disclosure and data use are also covered in documentation.",
    ],
    "PRIV-04": [
        "A retention TTL is configured in code or config.",
        "A deletion endpoint or deletion job is implemented.",
        "A retention policy document exists.",
    ],
    "PRIV-05": [
        "RBAC or an equivalent access-control mechanism is implemented.",
        "All data, model, and prompt endpoints are protected by the access control.",
        "Permissions follow least-privilege scoping.",
    ],
    "PRIV-06": [
        "Data origin is stated in provenance documentation.",
        "Data licence type is stated.",
        "Usage restrictions are stated.",
    ],
    "PRIV-07": [
        "A cross-border data transfer assessment is declared (where applicable).",
    ],
    "PRIV-08": [
        "The de-identification methodology is described.",
        "A validation approach for the de-identification is described.",
        "The claimed guarantee (e.g. k-anonymity value, differential-privacy ε) is stated.",
    ],
    "PRIV-09": [
        "Synthetic data configuration is present.",
        "Synthetic data provenance documentation exists.",
        "A bias amplification assessment is present.",
        "Limitations of the synthetic data are disclosed.",
    ],
    # ── Fairness & Non-Discrimination ──────────────────────────────────────
    "FAIR-01": [
        "A fairness evaluation script or notebook exists.",
        "Protected groups are explicitly named.",
        "Per-subgroup metrics are computed.",
    ],
    "FAIR-02": [
        "A bias testing plan names target groups.",
        "The bias testing plan defines metrics.",
        "The bias testing plan defines numeric thresholds.",
    ],
    "FAIR-03": [
        "A bias test result file contains numeric metric values.",
        "Results include a written interpretation.",
        "An outcome or decision is documented.",
    ],
    "FAIR-04": [
        "A bias mitigation library is imported.",
        "A mitigation experiment script or notebook exists.",
        "Trade-off handling is documented.",
    ],
    "FAIR-05": [
        "A threshold configuration file exists.",
        "A specific parity metric is named.",
        "A group breakdown for threshold checks is defined.",
        "Numeric threshold values are set.",
    ],
    "FAIR-06": [
        "A fairness monitoring script exists.",
        "Monitoring is scheduled via cron or CI/CD.",
        "A subgroup breakdown is computed during monitoring.",
    ],
    "FAIR-07": [
        "An appeals endpoint or handler exists in code.",
        "The recourse process is documented with a timeline.",
        "The recourse process documents outcome handling.",
    ],
    # ── Transparency & Explainability ──────────────────────────────────────
    "TRAN-01": [
        "An AI disclosure string is present in the UI code.",
        "Disclosure documentation matches the UI text.",
    ],
    "TRAN-02": [
        "System limitations documentation describes failure modes.",
        "Documentation describes uncertainty conditions.",
        "User-facing communication text for limitations is provided.",
    ],
    "TRAN-03": [
        "An explainability approach is documented.",
        "An explanation endpoint or explainability library is present in code.",
        "The chosen explainability approach is justified as appropriate.",
    ],
    "TRAN-04": [
        "A model card is present.",
        "A system description is present.",
        "Assumptions are documented.",
        "Intended and prohibited use cases are stated.",
    ],
    "TRAN-05": [
        "Trace IDs are injected at interaction entry points.",
        "Audit log writes occur on decision paths.",
    ],
    "TRAN-06": [
        "The decision log schema includes a rationale field.",
        "The rationale field is structured enough that decisions can be reconstructed (not free-text only).",
    ],
    "TRAN-07": [
        "An AI-identity truthfulness handler or sincerity guard is present.",
        "No 'deny AI identity' or 'pretend human' patterns exist in prompts or code.",
    ],
    "TRAN-08": [
        "A provenance marking library or watermarking configuration is present.",
        "Provenance metadata is applied to the output generation path.",
    ],
    # ── Safety, Robustness & Reliability ───────────────────────────────────
    "SAFE-01": [
        "Safety requirements documentation exists.",
        "Input validation or guard code is present on all external-facing endpoints.",
    ],
    "SAFE-02": [
        "Edge-case test files exist.",
        "Tests cover meaningful scenarios beyond happy-path.",
        "Adversarial or abuse cases are included.",
    ],
    "SAFE-03": [
        "A distribution-shift evaluation script exists.",
        "Out-of-distribution test cases are included.",
        "Robustness results are documented.",
    ],
    "SAFE-04": [
        "A timeout is configured on critical paths.",
        "Retry logic is implemented.",
        "A fallback behaviour is defined.",
        "An abstention threshold is set.",
    ],
    "SAFE-05": [
        "A red-team report lists attack scenarios.",
        "Findings are documented.",
        "Remediation responses are documented.",
    ],
    "SAFE-06": [
        "Post-deployment harm signals are defined.",
        "Alerting thresholds are set.",
        "A response trigger or runbook is defined.",
    ],
    # ── Security, Misuse Prevention & Resilience ───────────────────────────
    "SEC-01": [
        "No hardcoded secrets are present in production code.",
        "Auth middleware protects all sensitive routes.",
        "A threat model document exists.",
    ],
    "SEC-02": [
        "Prompt injection defences are present in LLM-facing code.",
        "Exfiltration guards are implemented.",
        "Input schema validation is applied to LLM and agent inputs.",
    ],
    "SEC-03": [
        "A pinned dependency lockfile exists.",
        "An SBOM artefact is generated.",
        "CI runs a secrets scan.",
        "PR review is required via branch protection.",
    ],
    "SEC-04": [
        "Rate limiting middleware is configured.",
        "An abuse reporting endpoint exists.",
    ],
    "SEC-05": [
        "A vulnerability management policy is documented.",
        "Automated dependency update config exists (e.g. Dependabot, Renovate).",
        "A CVE disclosure process is documented.",
    ],
    "SEC-06": [
        "The pretrained model licence is documented.",
        "Known limitations of the model are documented.",
        "A safety testing record for the model exists.",
        "A fitness-for-purpose assessment for the model is documented.",
    ],
    "SEC-07": [
        "A membership inference assessment exists.",
        "A model inversion analysis exists.",
        "Risk level and mitigations are documented for both assessments.",
    ],
    # ── Documentation, Traceability & Auditability ─────────────────────────
    "DOC-01": [
        "System purpose is documented.",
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
        "The decision log schema includes input fields.",
        "The decision log schema includes output fields.",
        "The decision log includes trace IDs linking inputs to outputs.",
        "Stored records are sufficient to reconstruct the decision.",
    ],
    "DOC-05": [
        "The data version is pinned.",
        "The model version is pinned.",
        "The prompt version is pinned.",
        "The code version is pinned and linked via a CHANGELOG or version manifest.",
    ],
    "DOC-06": [
        "The evidence retention policy defines the retention scope.",
        "The evidence retention policy defines retention duration.",
        "Access controls for retained evidence are defined.",
    ],
    "DOC-07": [
        "An append-only or WORM log configuration is present.",
        "An integrity check (hash chain or tamper detection) is implemented.",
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
        "Inclusive design testing evidence (participant or proxy testing) is declared.",
    ],
    "ACC-03": [
        "The over-trust hazard is addressed.",
        "The automation bias hazard is addressed.",
        "Workflow misuse hazard is addressed.",
    ],
    "ACC-04": [
        "User comprehension validation evidence is declared.",
    ],
    "ACC-05": [
        "Vulnerable user protection is documented.",
        "Code enforces the protections (e.g. age verification, content restriction).",
    ],
    "ACC-06": [
        "A human alternative route exists in code.",
        "The human alternative is documented as mandatory for consequential outcomes.",
    ],
    "ACC-07": [
        "No coercive consent pattern is present.",
        "No pre-ticked opt-in is present.",
        "No misleading disclosure pattern is present.",
    ],
    "ACC-08": [
        "Support channel documentation exists.",
        "An accessible contact endpoint is provided.",
        "Accessibility of the support channel itself is addressed.",
    ],
    # ── Societal & Environmental Well-being ────────────────────────────────
    "SOC-01": [
        "A benefit type is stated.",
        "A beneficiary group is identified.",
        "Recognition criteria for the benefit are stated.",
    ],
    "SOC-02": [
        "A societal harm assessment is declared.",
    ],
    "SOC-03": [
        "A carbon tracking library is imported in code.",
        "A compute budget configuration is present.",
        "Environmental impact documentation exists.",
    ],
    "SOC-04": [
        "A cultural and contextual appropriateness review is declared.",
    ],
    "SOC-05": [
        "A workforce and labour impact assessment is declared.",
    ],
    "SOC-06": [
        "The dual-use assessment lists repurposing scenarios.",
        "The risk level for misuse is documented.",
    ],
    "SOC-07": [
        "A harm reporting endpoint is present.",
        "Public disclosure documentation exists.",
    ],
    "SOC-08": [
        "Cost barriers to access are considered.",
        "Language barriers to access are considered.",
        "Literacy barriers to access are considered.",
        "Infrastructure barriers to access are considered.",
    ],
}

# Key order preserved when rebuilding each control dict. `conditions` is
# inserted right before `cer_observability`.
_KEY_ORDER = [
    "id",
    "pillar",
    "tier",
    "auto",
    "plugins",
    "pass_criteria",
    "partial_criteria",
    "missing_criteria",
    "conditions",
    "cer_observability",
    "supplement_prompt",
    "artefact_type_expected",
]


def _reorder(control: dict) -> dict:
    ordered: dict = {}
    for key in _KEY_ORDER:
        if key in control:
            ordered[key] = control[key]
    # Preserve any unknown keys at the end so we never lose data.
    for key, value in control.items():
        if key not in ordered:
            ordered[key] = value
    return ordered


def main() -> None:
    registry_path = Path(__file__).resolve().parents[2] / "registry" / "controls_v2.json"
    with registry_path.open(encoding="utf-8") as fh:
        controls: list[dict] = json.load(fh)

    missing_in_map: list[str] = []
    updated = 0
    for control in controls:
        cid = control.get("id", "")
        if cid in CONDITIONS:
            control["conditions"] = CONDITIONS[cid]
            updated += 1
        else:
            missing_in_map.append(cid)

    # Sanity: every control in the registry must have a conditions list.
    if missing_in_map:
        raise SystemExit(
            f"Missing conditions for {len(missing_in_map)} controls: {missing_in_map}"
        )

    # Reorder keys so `conditions` sits next to the other criteria fields.
    controls = [_reorder(c) for c in controls]

    with registry_path.open("w", encoding="utf-8") as fh:
        json.dump(controls, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"Updated {updated} controls in {registry_path}")


if __name__ == "__main__":
    main()
