"""Projects router — CRUD endpoints for AI system projects."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.auth import get_optional_user
from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectRead

router = APIRouter()


@router.post("/", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
def create_project(
    request: Request,
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> ProjectRead:
    project = Project(
        name=payload.name,
        github_url=str(payload.github_url) if payload.github_url else None,
        assurance_level=payload.assurance_level,
        assessment_answers=payload.assessment_answers,
        uses_genai=payload.uses_genai,
        uses_rel_ai=payload.uses_rel_ai,
        vulnerable_users=payload.vulnerable_users,
        rights_affecting=payload.rights_affecting,
        regulated_sector=payload.regulated_sector,
        cross_border_transfer=payload.cross_border_transfer,
        jurisdiction=payload.jurisdiction,
        user_facing=payload.user_facing,
        registry_version=settings.registry_version,
        owner_id=current_user.id if current_user else None,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectRead.model_validate(project)


@router.get("/", response_model=list[ProjectRead])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> list[ProjectRead]:
    query = db.query(Project)
    # Regular users see only their own projects; reviewers/admins see all.
    if current_user and current_user.role == "user":
        query = query.filter(Project.owner_id == current_user.id)
    projects = query.order_by(Project.created_at.desc()).all()
    return [ProjectRead.model_validate(p) for p in projects]


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ProjectRead:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectRead.model_validate(project)


@router.get("/{project_id}/features", response_model=dict)
def get_project_features(project_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    from app.models.feature_flag import FeatureFlag
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    flags = db.query(FeatureFlag).all()
    plan = project.plan or "free"
    return {
        flag.name: (flag.enabled_for_pro if plan == "pro" else flag.enabled_for_free)
        for flag in flags
    }


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()
