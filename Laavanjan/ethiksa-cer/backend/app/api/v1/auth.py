"""Registration, login and session endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.auth import (
    create_session,
    get_current_user,
    hash_password,
    normalize_email,
    require_admin,
    token_hash,
    verify_password,
)
from app.core.database import get_db
from app.core.limiter import limiter
from app.models.user import User, UserSession
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserRead

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> UserRead:
    email = normalize_email(payload.email)
    if "@" not in email:
        raise HTTPException(status_code=422, detail="A valid email is required")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        name=payload.name.strip(), email=email, password_hash=hash_password(payload.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserRead.model_validate(user)


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = db.query(User).filter(User.email == normalize_email(payload.email)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    token, _ = create_session(db, user)
    user.last_login_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return LoginResponse(access_token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    session = db.query(UserSession).filter(UserSession.token_hash == token_hash(token)).first()
    if session and session.user_id == user.id:
        session.revoked_at = datetime.now(UTC)
        db.commit()
