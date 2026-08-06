"""S7 — Evidence Mapping: apply the full scoring decision tree per control (§10).

Decision tree (first matching rule wins):
  Step 1  not_triggered — control applicability rule not satisfied (filtered by S4)
  Step 2  not_evaluable — T3 control ONLY (no plugins run, supplement pending)
  Step 3  missing       — T1/T2: plugins ran but found no files in scope
  Step 4  partial       — T1/T2: all plugins timed out (inconclusive)
  Step 5  missing       — files in scope, no expected evidence artefacts found
  Step 6  partial       — some expected evidence exists but not all required
  Step 7  evidence_found — all expected evidence present with sufficient confidence

`not_evaluable` is EXCLUSIVELY for T3 controls. T1/T2 controls with no
files in scope → missing. Timed-out T1/T2 → partial (inconclusive).

LLM is NEVER involved in status assignment (I-07).
Severity is calibrated to assurance level and control tier (§10.1).
"""

import logging
from typing import Any

from app.pipeline.models import (
    EvidenceLocation,
    EvidenceResult,
    LLMFinding,
    RawFinding,
    SupplementEntry,
)

logger = logging.getLogger(__name__)

_PASS_CONFIDENCE = 0.75
_PARTIAL_CONFIDENCE = 0.40

# Artefact types to recommend when evidence is missing (advisory, not authoritative)
_RECOMMENDED_ARTIFACTS: dict[str, list[str]] = {
    "T1": ["source_file", "test_file", "config_file"],
    "T2": ["doc_file", "notebook", "report"],
    "T3": [],  # Handled by supplement
}


def _score_findings(findings: list[RawFinding]) -> str:
    """Steps 3–7 of the decision tree applied to a group of T1/T2 plugin findings.

    not_evaluable is NEVER returned here — it is exclusively for T3 controls.
    """
    if not findings:
        # Step 3: plugins ran but found no files in scope → treat as missing
        return "missing"

    has_timed_out_only = all(f.timed_out for f in findings)
    if has_timed_out_only:
        # Step 4: all plugins timed out — inconclusive, report as partial
        return "partial"

    has_pass = any(
        f.evidence_found and f.confidence >= _PASS_CONFIDENCE
        for f in findings
        if not f.timed_out
    )
    has_partial = any(
        f.evidence_found or f.confidence >= _PARTIAL_CONFIDENCE
        for f in findings
        if not f.timed_out
    )

    if has_pass:
        return "evidence_found"
    if has_partial:
        return "partial"
    return "missing"


def _compute_severity(
    outcome: str,
    cer_obs: str,
    assurance_tier: int,
    user_facing: bool,
    has_overlay: bool,
) -> str:
    """Severity calibration per §10.1."""
    if outcome == "not_triggered":
        return "none"
    if outcome == "not_evaluable":
        # Only T3 controls reach here — supplement pending
        return "action_required"
    if outcome == "evidence_found":
        return "none"
    # missing or partial
    is_high_tier = assurance_tier >= 2
    if outcome == "missing" and is_high_tier and user_facing:
        return "critical"
    if outcome == "missing" and is_high_tier:
        return "major"
    if outcome == "partial" and has_overlay:
        return "major"
    if outcome == "missing":
        return "minor"
    if outcome == "partial":
        return "minor"
    return "info"


def run(
    findings: list[RawFinding],
    active_controls: list[dict[str, Any]],
    supplement_entries: list[SupplementEntry],
    profile_user_facing: bool = True,
) -> list[EvidenceResult]:
    """Map findings to per-control outcomes.

    Parameters
    ----------
    findings:          Tagged RawFindings from S6.
    active_controls:   T1/T2 active controls from S4.
    supplement_entries: T3 supplement entries from S4.
    profile_user_facing: Whether project is public-facing (for severity).

    Returns
    -------
    List of EvidenceResult — one per active T1/T2 control + one per T3 supplement.
    """
    grouped: dict[str, list[RawFinding]] = {}
    for finding in findings:
        grouped.setdefault(finding.control_id, []).append(finding)

    results: list[EvidenceResult] = []

    # T1/T2 controls
    for control in active_controls:
        cid = control.get("id", control.get("control_id", ""))
        cer_obs: str = control.get("cer_observability", "T2")
        assurance_tier = int(control.get("tier", 1))

        group = grouped.get(cid, [])
        outcome = _score_findings(group)

        ev_paths = [p for f in group for p in f.evidence_found]
        ev_locs: list[EvidenceLocation] = [loc for f in group for loc in f.evidence_locations]
        issue_locs: list[EvidenceLocation] = [loc for f in group for loc in f.issue_locations]
        overlay_relevance = list({tag for f in group for tag in f.overlay_relevance})
        gaps = [m for f in group for m in f.missing]

        severity = _compute_severity(
            outcome, cer_obs, assurance_tier, profile_user_facing, bool(overlay_relevance)
        )

        recommended = _RECOMMENDED_ARTIFACTS.get(cer_obs, []) if outcome != "evidence_found" else []

        results.append(
            EvidenceResult(
                control_id=cid,
                outcome=outcome,
                cer_observability=cer_obs,
                assurance_tier=assurance_tier,
                severity=severity,
                raw_findings=group,
                evidence_paths=ev_paths,
                evidence_locations=ev_locs,
                issue_locations=issue_locs,
                overlay_relevance=overlay_relevance,
                recommended_next_artifact=recommended,
                gaps=gaps,
            )
        )

    # T3 controls — always not_evaluable until supplement completed (I-03)
    for entry in supplement_entries:
        results.append(
            EvidenceResult(
                control_id=entry.control_id,
                outcome="not_evaluable",
                cer_observability="T3",
                assurance_tier=1,
                severity="action_required",
                recommended_next_artifact=[entry.artefact_type_expected],
                gaps=[f"Supplement required: {entry.supplement_prompt}"],
            )
        )

    return results


def run_from_llm(
    llm_findings: list[LLMFinding],
    active_controls: list[dict[str, Any]],
    supplement_entries: list[SupplementEntry],
    profile_user_facing: bool = True,
) -> list[EvidenceResult]:
    """Build EvidenceResults directly from LLMFindings (LLM-only scanner mode).

    Used when the deterministic plugin path (S5_RUNNER) is disabled and
    s5_llm_runner is the sole scanner. The outcome for each control is taken
    verbatim from ``LLMFinding.outcome`` — which was already produced by
    ``map_bridge_outcome`` using the simple aggregation rule:

        all conditions present  → evidence_found
        all conditions absent   → missing
        mixed                   → partial

    S7 does not re-derive the outcome here; it only enriches it with the
    EvidenceResult metadata downstream stages expect (severity, gaps,
    evidence locations, recommended next artefact).
    """
    by_cid = {lf.control_id: lf for lf in llm_findings}
    results: list[EvidenceResult] = []

    for control in active_controls:
        cid = control.get("id", control.get("control_id", ""))
        cer_obs: str = control.get("cer_observability", "T2")
        assurance_tier = int(control.get("tier", 1))

        lf = by_cid.get(cid)
        if lf is None or lf.outcome == "error":
            outcome = "missing"
            evidence_paths: list[str] = []
            evidence_locations: list[EvidenceLocation] = []
            gaps: list[str] = ["No LLM verification result produced for this control."]
            raw_findings: list[RawFinding] = []
            confidence = 0.0
        else:
            outcome = lf.outcome
            evidence_paths = list(lf.selected_files)
            confidence = lf.confidence

            # Evidence locations come from condition spans the verifier marked present.
            anchor_file = lf.selected_files[0] if lf.selected_files else ""
            evidence_locations = [
                EvidenceLocation(
                    file=anchor_file or "(no file)",
                    line=0,
                    snippet=v.evidence_span,
                    reason=f"{v.text or v.name} — verified present",
                )
                for v in lf.sub_conditions
                if v.present and not v.held and v.evidence_span
            ]

            # Gaps are the conditions that did NOT pass — absent or held.
            gaps = []
            for v in lf.sub_conditions:
                cond_text = (v.text or v.name).strip()
                if v.held:
                    gaps.append(f"{cond_text} — could not be verified with sufficient confidence")
                elif not v.present:
                    gaps.append(f"{cond_text} — not satisfied")

            # Mirror to a RawFinding so existing downstream consumers (audit
            # log, deterministic-explanation builder, package P3) still see a
            # shape they recognise.
            raw_findings = [
                RawFinding(
                    plugin_id="llm_verifier",
                    control_id=cid,
                    evidence_found=evidence_paths if outcome != "missing" else [],
                    missing=gaps,
                    confidence=confidence,
                    evidence_locations=evidence_locations,
                )
            ]

        severity = _compute_severity(
            outcome, cer_obs, assurance_tier, profile_user_facing, has_overlay=False,
        )
        recommended = (
            _RECOMMENDED_ARTIFACTS.get(cer_obs, []) if outcome != "evidence_found" else []
        )

        results.append(
            EvidenceResult(
                control_id=cid,
                outcome=outcome,
                cer_observability=cer_obs,
                assurance_tier=assurance_tier,
                severity=severity,
                raw_findings=raw_findings,
                evidence_paths=evidence_paths,
                evidence_locations=evidence_locations,
                issue_locations=[],
                overlay_relevance=[],
                recommended_next_artifact=recommended,
                gaps=gaps,
            )
        )

    # T3 controls — same as the legacy ``run`` path: always not_evaluable
    # until the developer files the supplement (I-03).
    for entry in supplement_entries:
        results.append(
            EvidenceResult(
                control_id=entry.control_id,
                outcome="not_evaluable",
                cer_observability="T3",
                assurance_tier=1,
                severity="action_required",
                recommended_next_artifact=[entry.artefact_type_expected],
                gaps=[f"Supplement required: {entry.supplement_prompt}"],
            )
        )

    # Distribution + severity breakdown so the operator can read the scan log
    # without opening the DB.
    from collections import Counter
    outcome_counts = Counter(r.outcome for r in results)
    severity_counts = Counter(r.severity for r in results if r.severity not in ("none", "info"))
    by_pillar: dict[str, Counter] = {}
    pillar_lookup = {c.get("id", ""): c.get("pillar", "?") for c in active_controls}
    for r in results:
        pillar = pillar_lookup.get(r.control_id, "Supplement")
        by_pillar.setdefault(pillar, Counter())[r.outcome] += 1

    pillar_lines: list[str] = []
    for pillar, counter in sorted(by_pillar.items()):
        order = ["evidence_found", "partial", "missing", "not_evaluable"]
        cells = [f"{name}={counter.get(name, 0)}" for name in order if counter.get(name, 0)]
        pillar_lines.append(f"      {pillar:<45}  {', '.join(cells)}")

    logger.info(
        "[S7_EVIDENCE] %d EvidenceResults built\n"
        "  - Outcome totals: pass=%d  partial=%d  missing=%d  not_evaluable=%d\n"
        "  - Severity (excl none/info): critical=%d  major=%d  minor=%d  action_required=%d\n"
        "  - Per pillar:\n%s",
        len(results),
        outcome_counts.get("evidence_found", 0),
        outcome_counts.get("partial", 0),
        outcome_counts.get("missing", 0),
        outcome_counts.get("not_evaluable", 0),
        severity_counts.get("critical", 0),
        severity_counts.get("major", 0),
        severity_counts.get("minor", 0),
        severity_counts.get("action_required", 0),
        "\n".join(pillar_lines) if pillar_lines else "      (none)",
    )

    return results
