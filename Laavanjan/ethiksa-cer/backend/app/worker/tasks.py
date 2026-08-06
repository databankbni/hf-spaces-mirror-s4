"""Celery tasks — the main `run_scan` task orchestrates the full S1–S11 pipeline."""

import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)


def _log_stage(stage: str, summary: str, details: dict[str, Any] | None = None) -> None:
    """Emit a visually distinct stage banner so a busy log is still scannable.

    Format:
        ============================== STAGE_NAME (took 0.42s) ==============================
        Summary line
            key1: value1
            key2: value2
    """
    took = ""
    if details and "duration_s" in details:
        took = f" (took {details['duration_s']}s)"

    logger.info("")
    logger.info("============================== %s%s ==============================", stage, took)
    logger.info("%s", summary)
    if details:
        for key, value in details.items():
            if key == "duration_s":
                continue
            # Truncate huge values so the log stays readable.
            value_str = str(value)
            if len(value_str) > 400:
                value_str = value_str[:400] + f" ... <{len(value_str)} chars truncated>"
            logger.info("    %s: %s", key, value_str)


def _log_scan_banner(scan_id: str, repo: str, profile_dict: dict[str, Any]) -> None:
    """One-off banner at the start of each scan so it's findable in HF Space logs."""
    logger.info("")
    logger.info("################################################################")
    logger.info("##  SCAN START — id=%s", scan_id)
    logger.info("##  Repo:           %s", repo or "(zip upload)")
    logger.info("##  Assurance:      %s", profile_dict.get("assurance_level"))
    logger.info("##  Uses GenAI:     %s", profile_dict.get("uses_genai"))
    logger.info("##  Uses Rel AI:    %s", profile_dict.get("uses_rel_ai"))
    logger.info("##  Registry:       %s", profile_dict.get("registry_version"))
    logger.info("################################################################")


def _log_scan_end(scan_id: str, total_seconds: float, outcome_counts: dict[str, int]) -> None:
    logger.info("")
    logger.info("################################################################")
    logger.info("##  SCAN END   — id=%s — total=%.1fs", scan_id, total_seconds)
    logger.info("##  Outcomes:  pass=%d  partial=%d  missing=%d  not_evaluable=%d",
                outcome_counts.get("evidence_found", 0),
                outcome_counts.get("partial", 0),
                outcome_counts.get("missing", 0),
                outcome_counts.get("not_evaluable", 0))
    logger.info("################################################################")
    logger.info("")

from app import registry_loader
from app.core.config import settings
from app.core.database import SessionLocal
import app.models  # noqa: F401 — registers all mappers before relationship resolution
from app.models.scan import Scan
from app.pipeline import (
    s1_intake,
    s2_manifest,
    s3_ai_detect,
    s4_filter,
    s5_llm_runner,
    s7_evidence,
    s8_honesty,
    s9_llm,
    s10_assemble,
    s11_audit,
    github_issues,
)
from app.pipeline.models import EvidenceResult, LLMAnnotation, ProjectProfile, SupplementEntry
from app.worker.celery_app import celery_app


@celery_app.task(bind=True, name="run_scan", max_retries=3)
def run_scan(self: Any, scan_id: str, project_data: dict[str, Any]) -> dict[str, Any]:
    """Orchestrate the full S1–S11 ethics review pipeline."""
    scan_uuid = uuid.UUID(scan_id)
    db = SessionLocal()

    try:
        scan = db.get(Scan, scan_uuid)
        if not scan:
            raise ValueError(f"Scan {scan_id} not found in database.")

        pipeline_start = time.perf_counter()
        scan.status = "S1_INTAKE"
        scan.started_at = datetime.now(UTC)
        db.commit()

        profile = ProjectProfile(
            project_id=project_data["project_id"],
            name=project_data["name"],
            github_url=project_data.get("github_url"),
            zip_path=project_data.get("zip_path"),
            assurance_level=project_data.get("assurance_level", "ug"),
            uses_genai=project_data.get("uses_genai", False),
            registry_version=project_data.get("registry_version", settings.registry_version),
            assessment_answers=project_data.get("assessment_answers"),
            uses_rel_ai=project_data.get("uses_rel_ai", False),
            vulnerable_users=project_data.get("vulnerable_users", False),
            rights_affecting=project_data.get("rights_affecting", False),
            regulated_sector=project_data.get("regulated_sector", False),
            cross_border_transfer=project_data.get("cross_border_transfer", False),
            jurisdiction=project_data.get("jurisdiction"),
            user_facing=project_data.get("user_facing", True),
        )

        # ── Scan-level banner so the start of this scan is findable in HF logs.
        _log_scan_banner(scan_id, project_data.get("github_url", ""), project_data)

        # S1 — Intake validation
        t = time.perf_counter()
        profile = s1_intake.run(profile, settings.registry_path)
        d = round(time.perf_counter() - t, 2)
        s11_audit.record(db, scan_uuid, "S1_INTAKE", "Intake validated",
                         payload={"profile": project_data, "duration_s": d})
        _log_stage("S1_INTAKE", "Intake validated",
                   {"github_url": project_data.get("github_url", "(zip upload)"),
                    "assurance_level": profile.assurance_level,
                    "uses_genai": profile.uses_genai,
                    "assessment_answers": project_data.get("assessment_answers"),
                    "duration_s": d})

        # S2 — Repository ingestion (now returns commit_sha + workspace_hash)
        scan.status = "S2_MANIFEST"
        db.commit()
        t = time.perf_counter()
        repo_root, manifest, commit_sha, workspace_hash, file_hashes = s2_manifest.run(profile)
        d = round(time.perf_counter() - t, 2)
        allow_cache: bool = project_data.get("allow_cache", True)
        scan.commit_sha = commit_sha
        scan.workspace_hash = workspace_hash
        # Only store file_hashes when the user consented to caching.
        # Scans without file_hashes are excluded from the cache lookup, so
        # a "No" answer here also prevents future scans from building on this one.
        scan.file_hashes = file_hashes if allow_cache else None
        db.commit()
        s11_audit.record(db, scan_uuid, "S2_MANIFEST",
                         f"Manifest built: {len(manifest)} files",
                         payload={"commit_sha": commit_sha, "workspace_hash": workspace_hash, "duration_s": d})
        masked_count = sum(1 for e in manifest if e.masked)
        total_size = sum(e.size_bytes for e in manifest)
        _log_stage("S2_MANIFEST", f"Manifest built: {len(manifest)} files",
               {"commit_sha": commit_sha,
                "workspace_hash": workspace_hash[:16] + "...",
                "files_with_masked_secrets": masked_count,
                "total_size_bytes": total_size,
                "duration_s": d})

        # ── Incremental scan: look for a previous COMPLETE scan for this project ──
        # Skipped entirely when allow_cache is False (already read above after S2).

        # Set of control IDs we must re-run. None means run everything (first scan).
        controls_to_rerun: set[str] | None = None
        # Previous ControlResult rows keyed by control_id (used for copying).
        prev_results_by_control: dict[str, Any] = {}
        # Changed file paths since the previous scan (populated below if partial diff).
        changed_files: set[str] = set()
        prev_scan = None

        if allow_cache:
            from app.models.scan import Scan as ScanModel
            from app.models.control_result import ControlResult as ControlResultModel
            from sqlalchemy import select

            prev_scan = db.execute(
                select(ScanModel)
                .where(
                    ScanModel.project_id == scan.project_id,
                    ScanModel.status == "COMPLETE",
                    ScanModel.id != scan_uuid,
                    ScanModel.file_hashes.isnot(None),  # skip scans the user opted out of caching
                )
                .order_by(ScanModel.completed_at.desc())
                .limit(1)
            ).scalar_one_or_none()

        if prev_scan is not None:
            if prev_scan.workspace_hash == workspace_hash:
                # Nothing changed at all — clone every result and finish immediately.
                logger.info("INCREMENTAL: workspace_hash unchanged — cloning all results from scan %s", prev_scan.id)
                prev_results = db.execute(
                    select(ControlResultModel).where(ControlResultModel.scan_id == prev_scan.id)
                ).scalars().all()
                for pr in prev_results:
                    db.add(ControlResultModel(
                        scan_id=scan_uuid,
                        control_id=pr.control_id,
                        outcome=pr.outcome,
                        evidence=pr.evidence,
                        explanation=pr.explanation,
                        remediation=pr.remediation,
                        student_summary=pr.student_summary,
                        what_is_present=pr.what_is_present,
                        what_is_missing=pr.what_is_missing,
                        doc_classification=pr.doc_classification,
                        deterministic_explanation=pr.deterministic_explanation,
                        llm_outcome=pr.llm_outcome,
                        llm_confidence=pr.llm_confidence,
                        llm_evidence=pr.llm_evidence,
                        llm_reasoning=pr.llm_reasoning,
                        review_status=pr.review_status,
                    ))
                # Copy T3 supplement entries so the new scan's supplement form is available.
                from app.models.metadata_supplement import MetadataSupplement as MetadataSupplementClone
                prev_supplements = db.execute(
                    select(MetadataSupplementClone).where(MetadataSupplementClone.scan_id == prev_scan.id)
                ).scalars().all()
                for ps in prev_supplements:
                    db.add(MetadataSupplementClone(
                        scan_id=scan_uuid,
                        control_id=ps.control_id,
                        supplement_prompt=ps.supplement_prompt,
                        artefact_type_expected=ps.artefact_type_expected,
                    ))
                scan.status = "COMPLETE"
                scan.cache_mode = "full_cache_hit"
                scan.completed_at = datetime.now(UTC)
                scan.escalation_hints = prev_scan.escalation_hints
                scan.cer_observability_summary = prev_scan.cer_observability_summary
                scan.plugin_versions_used = prev_scan.plugin_versions_used
                db.commit()
                s11_audit.record(db, scan_uuid, "S11_AUDIT",
                                 "Incremental scan: full cache hit — all results cloned",
                                 payload={"prev_scan_id": str(prev_scan.id), "workspace_hash": workspace_hash})
                _log_stage("S11_AUDIT", "Incremental: full cache hit — all results cloned",
                           {"prev_scan_id": str(prev_scan.id)})
                return {}

            elif prev_scan.file_hashes:
                # Partial change — diff the two file-hash maps.
                old_hashes: dict[str, str] = prev_scan.file_hashes

                # Build a labeled list: {path, status} where status = modified/added/deleted
                changed_file_records: list[dict[str, str]] = []
                for path, sha in file_hashes.items():
                    if path not in old_hashes:
                        changed_file_records.append({"path": path, "status": "added"})
                    elif old_hashes[path] != sha:
                        changed_file_records.append({"path": path, "status": "modified"})
                for path in old_hashes:
                    if path not in file_hashes:
                        changed_file_records.append({"path": path, "status": "deleted"})

                # Store on scan so the UI and audit log can read it.
                scan.changed_files = sorted(changed_file_records, key=lambda r: r["path"])
                scan.cache_mode = "incremental"
                db.commit()

                changed_files: set[str] = {r["path"] for r in changed_file_records}

                # Load prev results so unchanged ones can be copied later.
                prev_result_rows = db.execute(
                    select(ControlResultModel).where(ControlResultModel.scan_id == prev_scan.id)
                ).scalars().all()
                prev_results_by_control = {r.control_id: r for r in prev_result_rows}

                n_modified = sum(1 for r in changed_file_records if r["status"] == "modified")
                n_added    = sum(1 for r in changed_file_records if r["status"] == "added")
                n_deleted  = sum(1 for r in changed_file_records if r["status"] == "deleted")

                # Prominent log block listing every changed file with its label.
                logger.info("")
                logger.info("============================== INCREMENTAL DIFF ==============================")
                logger.info("%d file(s) changed since last scan — %d modified, %d added, %d deleted",
                            len(changed_file_records), n_modified, n_added, n_deleted)
                for rec in sorted(changed_file_records, key=lambda r: r["path"]):
                    logger.info("    %-10s %s", rec["status"].upper(), rec["path"])
                logger.info("==============================================================================")

                s11_audit.record(db, scan_uuid, "S2_MANIFEST",
                                 f"Incremental diff: {len(changed_file_records)} changed files "
                                 f"({n_modified} modified, {n_added} added, {n_deleted} deleted)",
                                 payload={"changed_files": scan.changed_files,
                                          "prev_scan_id": str(prev_scan.id)})

        # S3 — AI detection
        scan.status = "S3_AI_DETECT"
        db.commit()
        t = time.perf_counter()
        profile = s3_ai_detect.run(profile, manifest, repo_root)
        d = round(time.perf_counter() - t, 2)
        s11_audit.record(db, scan_uuid, "S3_AI_DETECT", "AI signals detected",
                         payload={"gen_triggered": profile.gen_triggered,
                                  "rel_triggered": profile.rel_triggered, "duration_s": d})
        _log_stage("S3_AI_DETECT", "AI signals detected",
               {"gen_triggered": profile.gen_triggered, "rel_triggered": profile.rel_triggered, "duration_s": d})

        # S4 — Control activation & routing (now returns supplement_entries)
        scan.status = "S4_FILTER"
        db.commit()
        t = time.perf_counter()
        all_controls = registry_loader.load(db)
        active_controls, t3_queue, supplement_entries = s4_filter.run(profile, all_controls)
        artefact_type_by_control = {
            c.get("id", c.get("control_id", "")): c.get("artefact_type_expected", "")
            for c in all_controls
            if c.get("artefact_type_expected")
        }
        d = round(time.perf_counter() - t, 2)

        # Persist T3 supplement entries to DB
        from app.models.metadata_supplement import MetadataSupplement
        for entry in supplement_entries:
            db.add(MetadataSupplement(
                scan_id=scan_uuid,
                control_id=entry.control_id,
                supplement_prompt=entry.supplement_prompt,
                artefact_type_expected=entry.artefact_type_expected,
            ))

        # Store cer_observability_summary on scan
        scan.cer_observability_summary = {
            "T1": len([c for c in active_controls if c.get("cer_observability") == "T1"]),
            "T2": len([c for c in active_controls if c.get("cer_observability") == "T2"]),
            "T3": len(t3_queue),
        }
        db.commit()
        s11_audit.record(db, scan_uuid, "S4_FILTER",
                         f"{len(active_controls)} active (T1/T2), {len(t3_queue)} T3 supplement queued",
                         payload={"duration_s": d})
        t1_count = sum(1 for c in active_controls if c.get("cer_observability") == "T1")
        t2_count = sum(1 for c in active_controls if c.get("cer_observability") == "T2")
        sample_ids = [c["id"] for c in active_controls[:10]]
        _log_stage("S4_FILTER",
               f"{len(active_controls)} active (T1/T2), {len(t3_queue)} T3 supplement queued",
               {"T1_controls": t1_count,
                "T2_controls": t2_count,
                "T3_supplement": len(t3_queue),
                "first_10_active": ", ".join(sample_ids),
                "duration_s": d})

        # Lookup map used later to restore cer_observability/tier for skipped EvidenceResults.
        ctrl_def_lookup = {c.get("id", c.get("control_id")): c for c in all_controls}

        # Incremental: now that active_controls is known, compute which controls to re-run.
        # This must run after S4 — active_controls is not available before that.
        if prev_scan is not None and changed_files:
            prev_ctrl_ids = set(prev_results_by_control.keys())
            active_ctrl_ids = {c.get("id", c.get("control_id")) for c in active_controls}
            controls_to_rerun = active_ctrl_ids - prev_ctrl_ids  # brand-new controls always re-run
            for ctrl_id, pr in prev_results_by_control.items():
                selected = (pr.llm_evidence or {}).get("selected_files", [])
                if not selected or any(f in changed_files for f in selected):
                    controls_to_rerun.add(ctrl_id)
            logger.info("INCREMENTAL: %d/%d controls will be re-evaluated",
                        len(controls_to_rerun), len(active_controls))
            s11_audit.record(db, scan_uuid, "S4_FILTER",
                             f"Incremental: {len(controls_to_rerun)}/{len(active_controls)} controls to re-run",
                             payload={"controls_to_rerun": len(controls_to_rerun),
                                      "prev_scan_id": str(prev_scan.id)})

        # S5-LLM — sole scanner.
        #
        # For each active control the runner:
        #   1. asks an LLM (Haiku) to pick candidate files from the manifest,
        #   2. asks an LLM (Sonnet) to verify each `conditions[]` entry true/false
        #      against those files, returning a verbatim evidence span per item,
        #   3. lets `map_bridge_outcome` assign the outcome deterministically
        #      from the booleans (all-true → evidence_found, all-false → missing,
        #      mixed → partial). Spec G-1 / G-3 / G-6 all enforced inside the runner.
        # The deterministic plugin runner (S5_RUNNER) and overlay tagger (S6_TAG)
        # are no longer in the flow.
        scan.status = "S5_LLM"
        db.commit()
        t = time.perf_counter()
        _s5_plugin_versions = scan.plugin_versions_used or {"set": settings.registry_version}

        # Incremental: only send controls whose files changed to the LLM runner.
        if controls_to_rerun is not None:
            controls_for_s5 = [c for c in active_controls if c.get("id", c.get("control_id")) in controls_to_rerun]
            skipped_controls = [c for c in active_controls if c.get("id", c.get("control_id")) not in controls_to_rerun]
        else:
            controls_for_s5 = active_controls
            skipped_controls = []

        s5_usage_events: list[dict] = []
        llm_findings = s5_llm_runner.run(
            controls_for_s5,
            manifest,
            str(repo_root),
            anthropic_api_key=settings.anthropic_api_key,
            ollama_api_key=getattr(settings, "ollama_api_key", ""),
            gemini_api_key=getattr(settings, "gemini_api_key", ""),
            workspace_hash=workspace_hash,
            plugin_versions=_s5_plugin_versions,
            registry_version=profile.registry_version,
            usage_collector=s5_usage_events,
            assessment_answers=profile.assessment_answers,
        )
        d = round(time.perf_counter() - t, 2)
        # No deterministic plugin findings in LLM-only mode.
        raw_findings: list = []
        cache_hits = sum(1 for f in llm_findings if f.cache_hit)
        cache_pct = round(100 * cache_hits / max(len(llm_findings), 1))
        from collections import Counter
        s5_outcomes = Counter(f.outcome for f in llm_findings)
        s11_audit.record(db, scan_uuid, "S5_LLM",
                         f"{len(llm_findings)} LLM findings ({len(skipped_controls)} skipped — unchanged)",
                         payload={"duration_s": d, "cache_hits": cache_hits,
                                  "skipped": len(skipped_controls),
                                  "outcomes": dict(s5_outcomes)})
        _log_stage("S5_LLM", f"{len(llm_findings)} LLM findings ({len(skipped_controls)} skipped)",
                   {"cache_hit_rate": f"{cache_hits}/{len(llm_findings)} ({cache_pct}%)",
                    "outcomes": f"pass={s5_outcomes.get('evidence_found',0)} "
                                f"partial={s5_outcomes.get('partial',0)} "
                                f"missing={s5_outcomes.get('missing',0)} "
                                f"error={s5_outcomes.get('error',0)}",
                    "duration_s": d})

        # Persist S5 LLM usage events
        if s5_usage_events:
            from app.models.llm_usage_event import LLMUsageEvent as _LLMUsageEvent
            for _ev in s5_usage_events:
                db.add(_LLMUsageEvent(
                    scan_id=scan_uuid,
                    control_id=_ev["control_id"],
                    stage=_ev["stage"],
                    prompt_kind=_ev["prompt_kind"],
                    model=_ev["model"],
                    input_tokens=_ev["input_tokens"],
                    output_tokens=_ev["output_tokens"],
                    cache_hit=_ev["cache_hit"],
                ))
            db.commit()

        # S7 — Build EvidenceResults directly from LLMFindings.
        # Outcome is taken verbatim from map_bridge_outcome; S7 enriches with
        # severity, gaps, evidence locations, and recommended next artefacts.
        scan.status = "S7_EVIDENCE"
        db.commit()
        t = time.perf_counter()
        evidence_results = s7_evidence.run_from_llm(
            llm_findings, controls_for_s5, supplement_entries,
            profile_user_facing=profile.user_facing,
        )
        # Incremental: reconstruct EvidenceResult for skipped controls from previous scan.
        skipped_ctrl_ids: set[str] = {c.get("id", c.get("control_id")) for c in skipped_controls}
        for ctrl_id in skipped_ctrl_ids:
            pr = prev_results_by_control.get(ctrl_id)
            if pr:
                ctrl_def = ctrl_def_lookup.get(ctrl_id, {})
                evidence_results.append(EvidenceResult(
                    control_id=ctrl_id,
                    outcome=pr.outcome,
                    cer_observability=ctrl_def.get("cer_observability", "T1"),
                    assurance_tier=ctrl_def.get("tier", 1),
                    evidence_paths=(pr.evidence or {}).get("paths", []),
                    gaps=(pr.evidence or {}).get("gaps", []),
                ))
        d = round(time.perf_counter() - t, 2)
        s11_audit.record(db, scan_uuid, "S7_EVIDENCE", "Evidence outcomes determined",
                         payload={r.control_id: r.outcome for r in evidence_results} | {"duration_s": d})
        _log_stage("S7_EVIDENCE", "Evidence outcomes determined",
               {"results": len(evidence_results), "skipped_from_cache": len(skipped_ctrl_ids), "duration_s": d})

        # S8 — Escalation check
        scan.status = "S8_HONESTY"
        db.commit()
        t = time.perf_counter()
        escalation_hints = s8_honesty.run(profile)
        d = round(time.perf_counter() - t, 2)
        scan.escalation_hints = [
            {"control_id": h.control_id, "hint": h.hint, "severity": h.severity}
            for h in escalation_hints
        ]
        db.commit()
        s11_audit.record(db, scan_uuid, "S8_HONESTY",
                         f"{len(escalation_hints)} escalation hints",
                         payload={"duration_s": d})
        _log_stage("S8_HONESTY", f"{len(escalation_hints)} escalation hints", {"duration_s": d})

        # S9 — LLM explanation (structured JSON, temperature=0)
        scan.status = "S9_LLM"
        db.commit()
        t = time.perf_counter()
        # Build registry-by-id map so S9 can verify the enumerated
        # pass/partial/missing sub-conditions for T2 controls (Fix 2 / G-2).
        controls_by_id = {c["id"]: c for c in all_controls}
        # Use a stable fingerprint of the loaded plugin set as `plugin_versions`
        # so cache keys invalidate when scanners are added/removed/upgraded.
        plugin_versions = scan.plugin_versions_used or {"set": settings.registry_version}
        # Incremental: only annotate re-run evidence results; skip unchanged ones.
        evidence_for_s9 = [r for r in evidence_results if r.control_id not in skipped_ctrl_ids]
        s9_usage_events: list[dict] = []
        annotations = s9_llm.run(
            evidence_for_s9,
            anthropic_api_key=settings.anthropic_api_key,
            assurance_level=profile.assurance_level,
            ollama_api_key=getattr(settings, "ollama_api_key", ""),
            gemini_api_key=getattr(settings, "gemini_api_key", ""),
            workspace_hash=workspace_hash,
            plugin_versions=plugin_versions,
            registry_version=profile.registry_version,
            controls_by_id=controls_by_id,
            usage_collector=s9_usage_events,
            assessment_answers=profile.assessment_answers,
        )
        # Reconstruct LLMAnnotation for skipped controls from previous scan ControlResult.
        import json as _json_ann
        for ctrl_id in skipped_ctrl_ids:
            pr = prev_results_by_control.get(ctrl_id)
            if pr:
                annotations.append(LLMAnnotation(
                    control_id=ctrl_id,
                    developer_explanation=pr.explanation or "",
                    student_summary=pr.student_summary or "",
                    what_is_present=pr.what_is_present or "",
                    what_is_missing=pr.what_is_missing or "",
                    remediation_steps=_json_ann.loads(pr.remediation) if pr.remediation else [],
                    doc_classification=pr.doc_classification or "NEEDS_IMPROVEMENT",
                    cache_hit=True,
                ))
        d = round(time.perf_counter() - t, 2)
        s9_cache_hits = sum(1 for a in annotations if a.cache_hit)
        s11_audit.record(db, scan_uuid, "S9_LLM", "LLM annotations generated",
                         payload={"count": len(annotations), "duration_s": d,
                                  "cache_hits": s9_cache_hits,
                                  "skipped_from_cache": len(skipped_ctrl_ids)})
        _log_stage("S9_LLM", "LLM annotations generated",
               {"count": len(annotations),
                "cache_hits": f"{s9_cache_hits}/{len(annotations)}",
                "skipped_from_cache": len(skipped_ctrl_ids),
                "duration_s": d})

        # Persist S9 LLM usage events
        if s9_usage_events:
            from app.models.llm_usage_event import LLMUsageEvent as _LLMUsageEvent
            for _ev in s9_usage_events:
                db.add(_LLMUsageEvent(
                    scan_id=scan_uuid,
                    control_id=_ev["control_id"],
                    stage=_ev["stage"],
                    prompt_kind=_ev["prompt_kind"],
                    model=_ev["model"],
                    input_tokens=_ev["input_tokens"],
                    output_tokens=_ev["output_tokens"],
                    cache_hit=_ev["cache_hit"],
                ))
            db.commit()

        # S10 — Assemble all packages (P1–P10)
        scan.status = "S10_ASSEMBLE"
        db.commit()
        t = time.perf_counter()
        output_packages = s10_assemble.run(
            profile, evidence_results, escalation_hints, annotations,
            supplement_entries, artefact_type_by_control=artefact_type_by_control,
            workspace_hash=workspace_hash, commit_sha=commit_sha,
        )
        d = round(time.perf_counter() - t, 2)

        # Persist ControlResult rows
        import json as _json
        from app.models.control_result import ControlResult
        from app.pipeline.s10_assemble import build_deterministic_explanation
        ann_map = {a.control_id: a for a in annotations}
        llm_map = {f.control_id: f for f in llm_findings}

        # Incremental: copy unchanged control results directly from the previous scan.
        for ctrl_id in skipped_ctrl_ids:
            pr = prev_results_by_control.get(ctrl_id)
            if pr:
                db.add(ControlResult(
                    scan_id=scan_uuid,
                    control_id=pr.control_id,
                    outcome=pr.outcome,
                    evidence=pr.evidence,
                    explanation=pr.explanation,
                    remediation=pr.remediation,
                    student_summary=pr.student_summary,
                    what_is_present=pr.what_is_present,
                    what_is_missing=pr.what_is_missing,
                    doc_classification=pr.doc_classification,
                    deterministic_explanation=pr.deterministic_explanation,
                    llm_outcome=pr.llm_outcome,
                    llm_confidence=pr.llm_confidence,
                    llm_evidence=pr.llm_evidence,
                    llm_reasoning=pr.llm_reasoning,
                    review_status=pr.review_status,
                ))

        for result in evidence_results:
            # Skip skipped controls — already persisted above.
            if result.control_id in skipped_ctrl_ids:
                continue
            a = ann_map.get(result.control_id)
            lf = llm_map.get(result.control_id)
            # Human-in-the-loop gate: flag a control for human review when the
            # AI is unsure. Two independent triggers:
            #   1. low control-level confidence, or an errored outcome, or
            #   2. any individual condition the AI could not verify (`held`) —
            #      this is the "1 unverified" / "could not verify (NN%)" case,
            #      which a high overall confidence can otherwise mask.
            # `not_evaluable` is excluded — it has its own developer-supplement flow.
            conf = lf.confidence if lf else None
            has_unverified = bool(lf) and any(v.held for v in lf.sub_conditions)
            low_confidence = (
                result.outcome in ("evidence_found", "partial", "missing")
                and conf is not None
                and conf < settings.hitl_confidence_threshold
            )
            if result.outcome == "error" or low_confidence or has_unverified:
                review_status = "pending_review"
            else:
                review_status = "auto"
            # Persist the per-condition booleans so the report UI can render
            # a clean checklist without parsing gap strings.
            sub_conditions_payload = (
                [
                    {
                        "name": v.name,
                        "text": v.text,
                        "present": v.present,
                        "held": v.held,
                        "confidence": round(v.confidence, 3),
                        "evidence_span": v.evidence_span,
                        "source_file": v.source_file,
                        "line_number": v.line_number,
                        "line_end": v.line_end,
                    }
                    for v in lf.sub_conditions
                ]
                if lf and lf.sub_conditions
                else []
            )
            db.add(ControlResult(
                scan_id=scan_uuid,
                control_id=result.control_id,
                outcome=result.outcome,
                evidence={
                    "paths": result.evidence_paths,
                    "gaps": result.gaps,
                    "sub_conditions": sub_conditions_payload,
                    "confidence": round(lf.confidence, 3) if lf else None,
                },
                explanation=a.developer_explanation if a else None,
                remediation=_json.dumps(a.remediation_steps) if a else None,
                student_summary=a.student_summary if a else None,
                what_is_present=a.what_is_present if a else None,
                what_is_missing=a.what_is_missing if a else None,
                doc_classification=a.doc_classification if a else None,
                deterministic_explanation=build_deterministic_explanation(result),
                llm_outcome=lf.outcome if lf else None,
                llm_confidence=lf.confidence if lf else None,
                llm_evidence={
                    "selected_files": lf.selected_files,
                    "quotes": lf.quoted_evidence,
                } if lf else None,
                llm_reasoning=lf.reasoning if lf else None,
                review_status=review_status,
            ))

        # Persist handoff exports
        from app.models.handoff_export import HandoffExport
        for target, pkg_key in [("reviewer", "p7"), ("certifier", "p8")]:
            db.add(HandoffExport(
                scan_id=scan_uuid,
                project_id=uuid.UUID(profile.project_id),
                target=target,
                registry_version=profile.registry_version,
                commit_sha=commit_sha,
                payload=output_packages[pkg_key],
            ))

        _log_stage("S10_ASSEMBLE", "Output packages assembled", {"duration_s": d})

        total = round(time.perf_counter() - pipeline_start, 2)
        scan.status = "COMPLETE"
        scan.completed_at = datetime.now(UTC)
        db.commit()

        s11_audit.record(db, scan_uuid, "S11_AUDIT", "Scan completed",
                         payload={"total_duration_s": total, "workspace_hash": workspace_hash})

        _log_stage("S11_AUDIT", "Scan completed",
               {"total_duration_s": total, "workspace_hash": workspace_hash})

        # ── Closing scan banner with outcome counts.
        from collections import Counter
        outcome_counts = Counter(r.outcome for r in evidence_results)
        _log_scan_end(scan_id, total, dict(outcome_counts))

        # ── GitHub Issues write-back ─────────────────────────────────────────
        # Skip for ZIP uploads (no repo to write to) and when token not configured.
        if profile.github_url and settings.github_issues_token:
            missing_controls = sorted(r.control_id for r in evidence_results if r.outcome == "missing")
            partial_controls = sorted(r.control_id for r in evidence_results if r.outcome == "partial")

            # Step 1: create the new issue.
            new_issue_number = github_issues.create_issue(
                github_url=str(profile.github_url),
                token=settings.github_issues_token,
                scan_id=scan_id,
                commit_sha=commit_sha,
                outcome_counts=dict(outcome_counts),
                missing_controls=missing_controls,
                partial_controls=partial_controls,
                app_url=settings.app_url,
            )

            if new_issue_number:
                scan.github_issue_number = new_issue_number
                db.commit()

            # Step 2: close the previous scan's issue (if any) now that the new one is open.
            if prev_scan is not None and prev_scan.github_issue_number:
                github_issues.close_issue(
                    github_url=str(profile.github_url),
                    token=settings.github_issues_token,
                    issue_number=prev_scan.github_issue_number,
                    new_issue_number=new_issue_number,
                )

            s11_audit.record(db, scan_uuid, "S11_AUDIT",
                             f"GitHub issue write-back: issue #{new_issue_number}" if new_issue_number
                             else "GitHub issue write-back: skipped (creation failed)",
                             payload={"github_issue_number": new_issue_number})
        else:
            logger.info("GitHub write-back: skipped (zip upload or token not configured)")

        return output_packages

    except Exception as exc:
        logger.error("")
        logger.error("################################################################")
        logger.error("##  SCAN FAILED — id=%s — %s: %s",
                     scan_id, type(exc).__name__, exc)
        logger.error("################################################################")
        scan = db.get(Scan, scan_uuid)
        if scan:
            scan.status = "FAILED"
            db.commit()
        raise self.retry(exc=exc, countdown=30) from exc
    finally:
        db.close()
