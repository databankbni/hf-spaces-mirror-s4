"""Administrator API: users, projects, scans, feature flags and audit."""

import json
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.auth import hash_password, normalize_email, require_admin
from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.models.control_result import ControlResult
from app.models.feature_flag import FeatureFlag
from app.models.handoff_export import HandoffExport
from app.models.llm_usage_event import LLMUsageEvent
from app.models.metadata_supplement import MetadataSupplement
from app.models.project import Project
from app.models.scan import Scan
from app.models.user import AdminActionLog, User, UserSession
from app.schemas.auth import AdminPasswordReset, UserAdminPatch, UserCreate, UserRead
from app.schemas.feature_flag import AdminProjectRead, FeatureFlagPatch, FeatureFlagRead, PlanPatch

# ---------------------------------------------------------------------------
# Cost constants (USD per token)
# ---------------------------------------------------------------------------

_MODEL_COSTS: dict[str, tuple[float, float]] = {
    # (input_cost_per_token, output_cost_per_token)
    "claude-haiku-4-5-20251001": (0.80e-6, 4.00e-6),
    "claude-sonnet-4-6":         (3.00e-6, 15.00e-6),
    "ollama":                    (0.0, 0.0),
    "gemini":                    (0.0, 0.0),
    "cache":                     (0.0, 0.0),
}


def _compute_cost(model: str, in_tok: int, out_tok: int) -> float:
    rates = _MODEL_COSTS.get(model, (0.0, 0.0))
    return in_tok * rates[0] + out_tok * rates[1]

router = APIRouter()
_ALLOWED_PLANS = {"free", "pro"}
_ALLOWED_ROLES = {"user", "reviewer", "admin"}


def _log(
    db: Session,
    admin: User,
    action: str,
    target_type: str,
    target_id: object = None,
    details: dict | None = None,
) -> None:
    db.add(
        AdminActionLog(
            admin_user_id=admin.id,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id else None,
            details=json.dumps(details) if details else None,
        )
    )


def _delete_scan(db: Session, scan: Scan) -> None:
    """Deletes a scan and every row that references it (no DB-level cascade is configured)."""
    db.query(ControlResult).filter(ControlResult.scan_id == scan.id).delete()
    db.query(AuditLog).filter(AuditLog.scan_id == scan.id).delete()
    db.query(HandoffExport).filter(HandoffExport.scan_id == scan.id).delete()
    db.query(MetadataSupplement).filter(MetadataSupplement.scan_id == scan.id).delete()
    db.query(LLMUsageEvent).filter(LLMUsageEvent.scan_id == scan.id).delete()
    db.delete(scan)


@router.get("/features", response_model=list[FeatureFlagRead])
def list_features(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[FeatureFlagRead]:
    return [
        FeatureFlagRead.model_validate(f)
        for f in db.query(FeatureFlag).order_by(FeatureFlag.name).all()
    ]


@router.patch("/features/{name}", response_model=FeatureFlagRead)
def update_feature(
    name: str,
    payload: FeatureFlagPatch,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> FeatureFlagRead:
    flag = db.get(FeatureFlag, name)
    if not flag:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    if payload.enabled_for_free is not None:
        flag.enabled_for_free = payload.enabled_for_free
    if payload.enabled_for_pro is not None:
        flag.enabled_for_pro = payload.enabled_for_pro
    _log(db, admin, "feature.updated", "feature", name, payload.model_dump(exclude_none=True))
    db.commit()
    db.refresh(flag)
    return FeatureFlagRead.model_validate(flag)


@router.get("/users", response_model=list[UserRead])
def list_users(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[UserRead]:
    return [
        UserRead.model_validate(u) for u in db.query(User).order_by(User.created_at.desc()).all()
    ]


@router.post("/users", response_model=UserRead, status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserRead:
    email = normalize_email(payload.email)
    if "@" not in email:
        raise HTTPException(status_code=422, detail="A valid email is required")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    if payload.role not in _ALLOWED_ROLES:
        raise HTTPException(status_code=422, detail="Invalid role")
    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    _log(db, admin, "user.created", "user", None, {"email": email, "role": payload.role})
    db.commit()
    db.refresh(user)
    return UserRead.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    payload: UserAdminPatch,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserRead:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id and (
        payload.is_active is False or (payload.role and payload.role != "admin")
    ):
        raise HTTPException(
            status_code=400, detail="You cannot disable or remove your own admin role"
        )
    if payload.role is not None:
        if payload.role not in _ALLOWED_ROLES:
            raise HTTPException(status_code=422, detail="Invalid role")
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
        if not user.is_active:
            db.query(UserSession).filter(
                UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
            ).update({"revoked_at": func.now()})
    _log(db, admin, "user.updated", "user", user.id, payload.model_dump(exclude_none=True))
    db.commit()
    db.refresh(user)
    return UserRead.model_validate(user)


@router.patch("/users/{user_id}/password", status_code=204)
def reset_user_password(
    user_id: uuid.UUID,
    payload: AdminPasswordReset,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password(payload.new_password)
    _log(db, admin, "user.password_changed", "user", user.id, {"email": user.email})
    db.commit()


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    _log(db, admin, "user.deleted", "user", user.id, {"email": user.email, "role": user.role})
    db.delete(user)
    db.commit()


@router.get("/projects", response_model=list[AdminProjectRead])
def list_projects(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[AdminProjectRead]:
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    if not projects:
        return []

    project_ids = [p.id for p in projects]

    # One query for all scan counts
    counts: dict[uuid.UUID, int] = dict(
        db.query(Scan.project_id, func.count(Scan.id))
        .filter(Scan.project_id.in_(project_ids))
        .group_by(Scan.project_id)
        .all()
    )

    # Two queries for latest scan status per project (subquery join)
    latest_sq = (
        db.query(Scan.project_id, func.max(Scan.created_at).label("max_ts"))
        .filter(Scan.project_id.in_(project_ids))
        .group_by(Scan.project_id)
        .subquery()
    )
    latest_statuses: dict[uuid.UUID, str] = {
        r.project_id: r.status
        for r in db.query(Scan.project_id, Scan.status).join(
            latest_sq,
            (Scan.project_id == latest_sq.c.project_id)
            & (Scan.created_at == latest_sq.c.max_ts),
        ).all()
    }

    return [
        AdminProjectRead(
            id=str(p.id),
            name=p.name,
            github_url=p.github_url,
            plan=p.plan,
            created_at=p.created_at.isoformat(),
            owner_email=p.owner.email if p.owner else None,
            scan_count=counts.get(p.id, 0),
            latest_scan_status=latest_statuses.get(p.id),
        )
        for p in projects
    ]


@router.patch("/projects/{project_id}/plan", response_model=AdminProjectRead)
def update_project_plan(
    project_id: uuid.UUID,
    payload: PlanPatch,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminProjectRead:
    if payload.plan not in _ALLOWED_PLANS:
        raise HTTPException(status_code=422, detail="plan must be free or pro")
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    project.plan = payload.plan
    _log(db, admin, "project.plan_updated", "project", project.id, {"plan": payload.plan})
    db.commit()
    db.refresh(project)
    latest = (
        db.query(Scan)
        .filter(Scan.project_id == project.id)
        .order_by(Scan.created_at.desc())
        .first()
    )
    return AdminProjectRead(
        id=str(project.id),
        name=project.name,
        github_url=project.github_url,
        plan=project.plan,
        created_at=project.created_at.isoformat(),
        owner_email=project.owner.email if project.owner else None,
        scan_count=db.query(Scan).filter(Scan.project_id == project.id).count(),
        latest_scan_status=latest.status if latest else None,
    )


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    scans = db.query(Scan).filter(Scan.project_id == project.id).all()
    for scan in scans:
        _delete_scan(db, scan)
    _log(
        db,
        admin,
        "project.deleted",
        "project",
        project.id,
        {"name": project.name, "github_url": project.github_url, "scan_count": len(scans)},
    )
    db.delete(project)
    db.commit()


@router.get("/scans")
def list_scans(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[dict[str, Any]]:
    scans = db.query(Scan).order_by(Scan.created_at.desc()).limit(500).all()
    return [
        {
            "id": str(s.id),
            "project_id": str(s.project_id),
            "project_name": s.project.name,
            "owner_email": s.project.owner.email if s.project.owner else None,
            "status": s.status,
            "created_at": s.created_at.isoformat(),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
        for s in scans
    ]


@router.delete("/scans/{scan_id}", status_code=204)
def delete_scan(
    scan_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    scan = db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    _log(
        db,
        admin,
        "scan.deleted",
        "scan",
        scan.id,
        {"project_id": str(scan.project_id), "status": scan.status},
    )
    _delete_scan(db, scan)
    db.commit()


@router.get("/pending-reviews")
def pending_reviews(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[dict[str, Any]]:
    rows = (
        db.query(ControlResult, Scan, Project)
        .join(Scan, ControlResult.scan_id == Scan.id)
        .join(Project, Scan.project_id == Project.id)
        .filter(ControlResult.review_status == "pending_review")
        .all()
    )
    return [
        {
            "scan_id": str(scan.id),
            "project_name": project.name,
            "control_id": result.control_id,
            "outcome": result.outcome,
        }
        for result, scan, project in rows
    ]


@router.get("/audit")
def admin_audit(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[dict[str, Any]]:
    logs = db.query(AdminActionLog).order_by(AdminActionLog.created_at.desc()).limit(500).all()
    return [
        {
            "id": str(x.id),
            "admin_user_id": str(x.admin_user_id),
            "action": x.action,
            "target_type": x.target_type,
            "target_id": x.target_id,
            "details": x.details,
            "created_at": x.created_at.isoformat(),
        }
        for x in logs
    ]


# ---------------------------------------------------------------------------
# Token usage endpoints
# ---------------------------------------------------------------------------


@router.get("/token-usage")
def admin_token_usage(
    db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    """Return aggregate LLM token usage and cost stats for the admin dashboard."""

    all_events = db.query(LLMUsageEvent).all()

    # All-time aggregation
    total_input = sum(e.input_tokens for e in all_events)
    total_output = sum(e.output_tokens for e in all_events)
    total_cost = sum(_compute_cost(e.model, e.input_tokens, e.output_tokens) for e in all_events)
    total_calls = len(all_events)
    total_cache_hits = sum(1 for e in all_events if e.cache_hit)

    # This-month aggregation
    now = datetime.now(UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_events = [e for e in all_events if e.created_at >= month_start]
    month_input = sum(e.input_tokens for e in month_events)
    month_output = sum(e.output_tokens for e in month_events)
    month_cost = sum(_compute_cost(e.model, e.input_tokens, e.output_tokens) for e in month_events)

    # Model totals
    model_totals: dict[str, Any] = defaultdict(
        lambda: {"input_tokens": 0, "output_tokens": 0, "calls": 0, "cache_hits": 0, "cost_usd": 0.0}
    )
    for e in all_events:
        m = model_totals[e.model]
        m["input_tokens"] += e.input_tokens
        m["output_tokens"] += e.output_tokens
        m["calls"] += 1
        if e.cache_hit:
            m["cache_hits"] += 1
        m["cost_usd"] += _compute_cost(e.model, e.input_tokens, e.output_tokens)
    for v in model_totals.values():
        v["cost_usd"] = round(v["cost_usd"], 6)

    # Daily usage (last 90 days)
    cutoff_90d = now - timedelta(days=90)
    daily_by_date: dict[str, dict] = defaultdict(
        lambda: {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "total_calls": 0}
    )
    for e in all_events:
        if e.created_at < cutoff_90d:
            continue
        day = e.created_at.strftime("%Y-%m-%d")
        d = daily_by_date[day]
        d["input_tokens"] += e.input_tokens
        d["output_tokens"] += e.output_tokens
        d["cost_usd"] += _compute_cost(e.model, e.input_tokens, e.output_tokens)
        d["total_calls"] += 1
    daily_usage = [
        {"date": k, **v, "cost_usd": round(v["cost_usd"], 6)}
        for k, v in sorted(daily_by_date.items())
    ]

    # Per-scan summary
    scan_data: dict[str, dict] = defaultdict(lambda: {
        "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
        "total_calls": 0, "cache_hits": 0, "model_breakdown": defaultdict(int),
    })
    for e in all_events:
        sid = str(e.scan_id)
        sd = scan_data[sid]
        sd["input_tokens"] += e.input_tokens
        sd["output_tokens"] += e.output_tokens
        sd["cost_usd"] += _compute_cost(e.model, e.input_tokens, e.output_tokens)
        sd["total_calls"] += 1
        if e.cache_hit:
            sd["cache_hits"] += 1
        sd["model_breakdown"][e.model] += 1

    scan_uuids = [uuid.UUID(sid) for sid in scan_data]
    scans_meta = (
        {str(s.id): s for s in db.query(Scan).options(joinedload(Scan.project)).filter(Scan.id.in_(scan_uuids)).all()}
        if scan_uuids else {}
    )

    per_scan = []
    for sid, sd in scan_data.items():
        s = scans_meta.get(sid)
        per_scan.append({
            "scan_id": sid,
            "project_name": s.project.name if s and s.project else "Unknown",
            "created_at": s.created_at.isoformat() if s else "",
            "input_tokens": sd["input_tokens"],
            "output_tokens": sd["output_tokens"],
            "cost_usd": round(sd["cost_usd"], 6),
            "total_calls": sd["total_calls"],
            "cache_hits": sd["cache_hits"],
            "model_breakdown": dict(sd["model_breakdown"]),
        })
    per_scan.sort(key=lambda x: x["created_at"], reverse=True)

    return {
        "totals": {
            "input_tokens": total_input,
            "output_tokens": total_output,
            "cost_usd": round(total_cost, 4),
            "total_calls": total_calls,
            "cache_hits": total_cache_hits,
            "cache_hit_rate": round(total_cache_hits / max(total_calls, 1), 4),
        },
        "this_month": {
            "input_tokens": month_input,
            "output_tokens": month_output,
            "cost_usd": round(month_cost, 4),
            "total_calls": len(month_events),
        },
        "model_totals": dict(model_totals),
        "daily_usage": daily_usage,
        "per_scan": per_scan,
    }


@router.get("/token-usage/{scan_id}")
def scan_token_usage_detail(
    scan_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> list[dict[str, Any]]:
    """Return per-control LLM usage events for a single scan."""
    events = (
        db.query(LLMUsageEvent)
        .filter(LLMUsageEvent.scan_id == scan_id)
        .order_by(LLMUsageEvent.created_at)
        .all()
    )
    return [
        {
            "control_id": e.control_id,
            "stage": e.stage,
            "prompt_kind": e.prompt_kind,
            "model": e.model,
            "input_tokens": e.input_tokens,
            "output_tokens": e.output_tokens,
            "cache_hit": e.cache_hit,
            "cost_usd": round(_compute_cost(e.model, e.input_tokens, e.output_tokens), 6),
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]
