"""Reports router — endpoints to retrieve scan findings and audit logs."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_reviewer
from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.models.condition_challenge import ConditionChallenge
from app.models.condition_override import ConditionOverride
from app.models.control_result import ControlResult
from app.models.feature_flag import FeatureFlag
from app.models.project import Project
from app.models.scan import Scan
from app.models.user import User
from app.pipeline import s11_audit
from app.schemas.audit_log import AuditLogRead
from app.schemas.condition_challenge import (
    ChallengeReview,
    ConditionChallengeCreate,
    ConditionChallengeRead,
)
from app.schemas.condition_override import ConditionOverrideCreate, ConditionOverrideRead
from app.schemas.control_result import ControlHistoryEntry, ControlResultRead, ReviewSubmit

router = APIRouter()

# Outcomes a reviewer may assign when overriding.
_ALLOWED_OUTCOMES = {"evidence_found", "partial", "missing", "not_evaluable"}


@router.get("/{scan_id}/findings", response_model=list[ControlResultRead])
def get_findings(scan_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ControlResultRead]:
    """Return all per-control findings for a completed scan."""
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    results = (
        db.query(ControlResult)
        .filter(ControlResult.scan_id == scan_id)
        .order_by(ControlResult.control_id)
        .all()
    )
    return [ControlResultRead.model_validate(r) for r in results]


@router.get("/pending-review-scans")
def list_pending_review_scans(
    db: Session = Depends(get_db),
    reviewer_user: User = Depends(require_reviewer),
) -> list[dict[str, Any]]:
    """Scans that have at least one control awaiting human review.

    Powers the reviewer-scoped Review History view — a scan drops off this
    list automatically once every pending_review control on it has been
    confirmed or overridden.
    """
    counts_by_scan: dict[uuid.UUID, int] = dict(
        db.query(ControlResult.scan_id, func.count(ControlResult.id))
        .filter(ControlResult.review_status == "pending_review")
        .group_by(ControlResult.scan_id)
        .all()
    )
    if not counts_by_scan:
        return []

    rows = (
        db.query(Scan, Project)
        .join(Project, Scan.project_id == Project.id)
        .filter(Scan.id.in_(counts_by_scan.keys()))
        .order_by(Scan.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(scan.id),
            "project_id": str(scan.project_id),
            "project_name": project.name,
            "status": scan.status,
            "created_at": scan.created_at.isoformat(),
            "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
            "pending_count": counts_by_scan[scan.id],
        }
        for scan, project in rows
    ]


@router.post("/{scan_id}/controls/{control_id}/review", response_model=ControlResultRead)
def submit_review(
    scan_id: uuid.UUID,
    control_id: str,
    payload: ReviewSubmit,
    db: Session = Depends(get_db),
    reviewer_user: User = Depends(require_reviewer),
) -> ControlResultRead:
    """Record a human reviewer's decision on a flagged control.

    `confirm` keeps the LLM outcome; `override` sets a new outcome. Either way
    the decision, reviewer and note are persisted and an audit entry is written.
    """
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    # Feature-flag gate: human_reviewer must be enabled for this project's plan.
    project = db.get(Project, scan.project_id)
    plan = (project.plan if project else None) or "free"
    flag = db.get(FeatureFlag, "human_reviewer")
    if flag is not None:
        enabled = flag.enabled_for_pro if plan == "pro" else flag.enabled_for_free
        if not enabled:
            raise HTTPException(
                status_code=403,
                detail="Human reviewer is not enabled for this project's plan.",
            )

    result = (
        db.query(ControlResult)
        .filter(ControlResult.scan_id == scan_id, ControlResult.control_id == control_id)
        .first()
    )
    if not result:
        raise HTTPException(status_code=404, detail="Control result not found")

    if payload.decision == "confirm":
        final_outcome = result.outcome
        result.review_status = "confirmed"
    elif payload.decision == "override":
        if payload.final_outcome not in _ALLOWED_OUTCOMES:
            raise HTTPException(
                status_code=422,
                detail=f"override requires final_outcome in {sorted(_ALLOWED_OUTCOMES)}",
            )
        final_outcome = payload.final_outcome
        result.review_status = "overridden"
    else:
        raise HTTPException(status_code=422, detail="decision must be 'confirm' or 'override'")

    result.final_outcome = final_outcome
    result.reviewer = reviewer_user.name
    result.reviewer_note = (payload.note or "").strip() or None
    result.reviewed_at = datetime.now(UTC)
    db.commit()
    db.refresh(result)

    s11_audit.record(
        db, scan_id, "HUMAN_REVIEW",
        f"{result.reviewer} {payload.decision} {control_id} → {final_outcome}",
        payload={
            "control_id": control_id,
            "decision": payload.decision,
            "llm_outcome": result.outcome,
            "final_outcome": final_outcome,
            "reviewer": result.reviewer,
            "note": result.reviewer_note,
        },
    )
    return ControlResultRead.model_validate(result)


@router.get("/{scan_id}/control/{control_id}/history", response_model=list[ControlHistoryEntry])
def get_control_history(
    scan_id: uuid.UUID,
    control_id: str,
    db: Session = Depends(get_db),
) -> list[ControlHistoryEntry]:
    """Return the outcome history for a single control across all completed scans of the same project.

    The `scan_id` is used only to resolve the project; results from every
    completed scan in the project are returned, ordered oldest → newest.
    """
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    complete_scans = (
        db.query(Scan)
        .filter(
            Scan.project_id == scan.project_id,
            Scan.status == "COMPLETE",
            Scan.completed_at.isnot(None),
        )
        .order_by(Scan.completed_at.asc())
        .all()
    )

    entries: list[ControlHistoryEntry] = []
    for i, s in enumerate(complete_scans):
        cr = (
            db.query(ControlResult)
            .filter(
                ControlResult.scan_id == s.id,
                ControlResult.control_id == control_id,
            )
            .first()
        )
        entries.append(ControlHistoryEntry(
            version=i + 1,
            scan_id=s.id,
            completed_at=s.completed_at,
            commit_sha=s.commit_sha,
            result=ControlResultRead.model_validate(cr) if cr else None,
        ))

    return entries


@router.post("/{scan_id}/challenges", response_model=ConditionChallengeRead, status_code=201)
def submit_challenge(
    scan_id: uuid.UUID,
    payload: ConditionChallengeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConditionChallengeRead:
    """Submit a challenge on a specific condition of a control.

    Any logged-in user who owns the scan's project may challenge. Reviewers and
    admins may also challenge. One challenge per (scan, control, condition) is
    enforced — a 409 is returned if one already exists.
    """
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    project = db.get(Project, scan.project_id)
    is_owner = project is not None and project.owner_id == current_user.id
    is_privileged = current_user.role in ("reviewer", "admin")
    if not is_owner and not is_privileged:
        raise HTTPException(status_code=403, detail="You do not have access to this scan")

    existing = (
        db.query(ConditionChallenge)
        .filter(
            ConditionChallenge.scan_id == scan_id,
            ConditionChallenge.control_id == payload.control_id,
            ConditionChallenge.condition_name == payload.condition_name,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="A challenge already exists for this condition")

    challenge = ConditionChallenge(
        scan_id=scan_id,
        control_id=payload.control_id,
        condition_name=payload.condition_name,
        user_email=current_user.email,
        message=payload.message,
        status="pending",
    )
    db.add(challenge)
    db.commit()
    db.refresh(challenge)
    return ConditionChallengeRead.model_validate(challenge)


@router.get("/{scan_id}/challenges", response_model=list[ConditionChallengeRead])
def get_challenges(
    scan_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConditionChallengeRead]:
    """Return all condition challenges for a scan.

    Accessible by the scan's project owner, reviewers, and admins.
    """
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    project = db.get(Project, scan.project_id)
    is_owner = project is not None and project.owner_id == current_user.id
    is_privileged = current_user.role in ("reviewer", "admin")
    if not is_owner and not is_privileged:
        raise HTTPException(status_code=403, detail="You do not have access to this scan")

    challenges = (
        db.query(ConditionChallenge)
        .filter(ConditionChallenge.scan_id == scan_id)
        .order_by(ConditionChallenge.created_at)
        .all()
    )
    return [ConditionChallengeRead.model_validate(c) for c in challenges]


@router.patch("/{scan_id}/challenges/{challenge_id}", response_model=ConditionChallengeRead)
def review_challenge(
    scan_id: uuid.UUID,
    challenge_id: uuid.UUID,
    payload: ChallengeReview,
    db: Session = Depends(get_db),
    reviewer_user: User = Depends(require_reviewer),
) -> ConditionChallengeRead:
    """Reviewer accepts or dismisses a condition challenge."""
    challenge = (
        db.query(ConditionChallenge)
        .filter(
            ConditionChallenge.id == challenge_id,
            ConditionChallenge.scan_id == scan_id,
        )
        .first()
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    if challenge.status != "pending":
        raise HTTPException(status_code=409, detail="Challenge has already been reviewed")

    if payload.decision == "accepted" and payload.overridden_present is None:
        raise HTTPException(
            status_code=422,
            detail="overridden_present is required when accepting a challenge",
        )

    challenge.status = payload.decision
    challenge.reviewer_note = (payload.note or "").strip() or None
    challenge.reviewed_by = reviewer_user.name
    challenge.reviewed_at = datetime.now(UTC)

    if payload.decision == "accepted":
        override = ConditionOverride(
            scan_id=challenge.scan_id,
            control_id=challenge.control_id,
            condition_name=challenge.condition_name,
            challenge_id=challenge.id,
            overridden_present=payload.overridden_present,
            reviewer_name=reviewer_user.name,
            note=(payload.note or "").strip() or None,
        )
        db.add(override)

    db.commit()
    db.refresh(challenge)
    return ConditionChallengeRead.model_validate(challenge)


@router.post(
    "/{scan_id}/challenges/{challenge_id}/override",
    response_model=ConditionOverrideRead,
    status_code=201,
)
def create_condition_override(
    scan_id: uuid.UUID,
    challenge_id: uuid.UUID,
    payload: ConditionOverrideCreate,
    db: Session = Depends(get_db),
    reviewer_user: User = Depends(require_reviewer),
) -> ConditionOverrideRead:
    """Reviewer flips a specific condition's result after accepting a challenge.

    Only allowed when the challenge status is 'accepted'. One override per
    (scan, control, condition) — 409 if one already exists.
    """
    challenge = (
        db.query(ConditionChallenge)
        .filter(
            ConditionChallenge.id == challenge_id,
            ConditionChallenge.scan_id == scan_id,
        )
        .first()
    )
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")
    if challenge.status != "accepted":
        raise HTTPException(status_code=409, detail="Challenge must be accepted before overriding")

    existing = (
        db.query(ConditionOverride)
        .filter(
            ConditionOverride.scan_id == scan_id,
            ConditionOverride.control_id == challenge.control_id,
            ConditionOverride.condition_name == challenge.condition_name,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="An override already exists for this condition")

    override = ConditionOverride(
        scan_id=scan_id,
        control_id=challenge.control_id,
        condition_name=challenge.condition_name,
        challenge_id=challenge_id,
        overridden_present=payload.overridden_present,
        reviewer_name=reviewer_user.name,
        note=(payload.note or "").strip() or None,
    )
    db.add(override)
    db.commit()
    db.refresh(override)
    return ConditionOverrideRead.model_validate(override)


@router.get("/{scan_id}/overrides", response_model=list[ConditionOverrideRead])
def get_overrides(
    scan_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConditionOverrideRead]:
    """Return all condition overrides for a scan."""
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    project = db.get(Project, scan.project_id)
    is_owner = project is not None and project.owner_id == current_user.id
    is_privileged = current_user.role in ("reviewer", "admin")
    if not is_owner and not is_privileged:
        raise HTTPException(status_code=403, detail="You do not have access to this scan")

    overrides = (
        db.query(ConditionOverride)
        .filter(ConditionOverride.scan_id == scan_id)
        .order_by(ConditionOverride.created_at)
        .all()
    )
    return [ConditionOverrideRead.model_validate(o) for o in overrides]


@router.get("/{scan_id}/audit", response_model=list[AuditLogRead])
def get_audit_log(scan_id: uuid.UUID, db: Session = Depends(get_db)) -> list[AuditLogRead]:
    """Return the full append-only audit trail for a scan.

    NOTE: This endpoint is read-only.  No write or delete endpoints exist for
    the audit log — the WORM guarantee is enforced at the application layer.
    """
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    logs = (
        db.query(AuditLog)
        .filter(AuditLog.scan_id == scan_id)
        .order_by(AuditLog.recorded_at)
        .all()
    )
    return [AuditLogRead.model_validate(log) for log in logs]
