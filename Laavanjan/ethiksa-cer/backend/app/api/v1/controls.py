"""Controls router — CRUD endpoints for the ethics control registry."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app import registry_loader
from app.core.auth import require_admin, require_reviewer
from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import limiter
from app.models.user import User
from app.schemas.control import ControlRead, ControlWrite

router = APIRouter()


@router.get("/info")
def registry_info() -> dict:
    """Return metadata about the active registry version.

    Reads the registry_version setting and returns it alongside compatible
    filename and path fields so the frontend requires no changes.

    Example response:
        { "file": "controls_v2.json", "version": "v2", "path": "../registry/controls_v2.json" }
    """
    version = settings.registry_version
    return {
        "file": f"controls_{version}.json",
        "version": version,
        "path": settings.registry_path,
    }


def _to_read(raw: dict) -> ControlRead:
    return ControlRead(
        id=raw["id"],
        pillar=raw.get("pillar", ""),
        tier=int(raw.get("tier", 1)),
        auto=bool(raw.get("auto", False)),
        plugins=raw.get("plugins", []),
        conditions=raw.get("conditions", []),
        cer_observability=raw.get("cer_observability"),
        supplement_prompt=raw.get("supplement_prompt"),
        artefact_type_expected=raw.get("artefact_type_expected"),
    )


@router.get("/", response_model=list[ControlRead])
def list_controls(
    response: Response,
    db: Session = Depends(get_db),
) -> list[ControlRead]:
    """Return all controls from the registry."""
    response.headers["Cache-Control"] = "no-store"
    return [_to_read(c) for c in registry_loader.load(db)]


@router.get("/{control_id}", response_model=ControlRead)
def get_control(control_id: str, db: Session = Depends(get_db)) -> ControlRead:
    """Return a single control by its ID (e.g. GOV-01)."""
    control = registry_loader.get_control(control_id, db)
    if not control:
        raise HTTPException(status_code=404, detail="Control not found")
    return _to_read(control)


@router.post("/{control_id}", response_model=ControlRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("60/minute")
def create_control(
    request: Request,
    control_id: str,
    payload: ControlWrite,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ControlRead:
    """Create a new control entry in the registry.

    Returns 409 if the ID already exists.
    """
    if registry_loader.get_control(control_id, db):
        raise HTTPException(status_code=409, detail="Control ID already exists")
    registry_loader.upsert_control(control_id, payload.model_dump(exclude_unset=True), db)
    db.commit()
    saved = registry_loader.get_control(control_id, db)
    if saved is None:
        raise HTTPException(status_code=500, detail="Saved control could not be read back")
    return _to_read(saved)


@router.put("/{control_id}", response_model=ControlRead)
def update_control(
    control_id: str,
    payload: ControlWrite,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_reviewer),
) -> ControlRead:
    """Update an existing control as a reviewer or administrator."""
    if not registry_loader.get_control(control_id, db):
        raise HTTPException(status_code=404, detail="Control not found")
    registry_loader.upsert_control(control_id, payload.model_dump(exclude_unset=True), db)
    db.commit()
    saved = registry_loader.get_control(control_id, db)
    if saved is None:
        raise HTTPException(status_code=500, detail="Saved control could not be read back")
    return _to_read(saved)


@router.delete("/{control_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_control(
    control_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    """Delete a control from the registry.  Returns 404 if not found."""
    removed = registry_loader.delete_control(control_id, db)
    if not removed:
        raise HTTPException(status_code=404, detail="Control not found")
    db.commit()

