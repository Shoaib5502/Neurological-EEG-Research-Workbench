from datetime import datetime, timezone
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import TokenSession, User
from backend.security.authentication import ensure_roles
from backend.security.authentication import create_user
from backend.security.password_hashing import verify_password
from backend.security.jwt_auth import current_user, decode_token, issue_pair
from backend.security.access_control import require_role
from backend.security.audit_logs import record_audit

router = APIRouter(prefix="/api/auth", tags=["authentication"])

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=1024)

class RefreshBody(BaseModel):
    refresh_token: str = Field(min_length=20)

class UserCreate(Credentials):
    role: str = "researcher"

class UserUpdate(BaseModel):
    role: str | None = None
    is_active: bool | None = None


def _user_view(user):
    return {"id": user.id, "email": user.email, "role": user.role, "active": user.is_active}

@router.post("/register", status_code=201)
def register(body: Credentials, db: Session = Depends(get_db)):
    try:
        user = create_user(db, body.email, body.password, "researcher")
        record_audit(db, "auth.register", "user", user.id, user.id)
        db.commit()
        return _user_view(user)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409 if "already" in str(exc) else 422, detail=str(exc)) from exc

@router.post("/users", status_code=201)
def admin_create_user(body: UserCreate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    try:
        user = create_user(db, body.email, body.password, body.role)
        record_audit(db, "auth.user.create", "user", user.id, actor.id, details={"role": user.role})
        db.commit()
        return _user_view(user)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409 if "already" in str(exc) else 422, detail=str(exc)) from exc

@router.get("/users")
def list_users(actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    ensure_roles(db)
    users = db.query(User).order_by(User.email).limit(500).all()
    return [_user_view(user) for user in users]

@router.patch("/users/{user_id}")
def update_user(user_id: str, body: UserUpdate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    if body.role is None and body.is_active is None:
        raise HTTPException(status_code=422, detail="Provide role and/or is_active")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if body.role is not None and body.role not in {"admin", "doctor", "researcher"}:
        raise HTTPException(status_code=422, detail="Unsupported role")
    if body.is_active is False and user.id == actor.id:
        raise HTTPException(status_code=409, detail="Administrators cannot deactivate their own account")
    before = {"role": user.role, "active": user.is_active}
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active
        if not user.is_active:
            db.query(TokenSession).filter_by(user_id=user.id, revoked=False).update({"revoked": True})
    record_audit(db, "auth.user.update", "user", user.id, actor.id,
                 details={"before": before, "role": user.role, "active": user.is_active})
    db.commit()
    return _user_view(user)

@router.post("/login")
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.strip().lower()).first()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        record_audit(db, "auth.login", "user", user.id if user else None, user.id if user else None, "denied")
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")
    result = issue_pair(user, db)
    record_audit(db, "auth.login", "user", user.id, user.id)
    db.commit()
    return {**result, "user": _user_view(user)}

@router.post("/refresh")
def refresh(body: RefreshBody, db: Session = Depends(get_db)):
    claims = decode_token(body.refresh_token, "refresh")
    session = db.query(TokenSession).filter_by(refresh_jti=claims["jti"], revoked=False).first()
    user = db.get(User, claims.get("sub"))
    expiry = session.expires_at if session else None
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if not session or not user or not user.is_active or session.user_id != user.id or expiry <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token revoked or expired")
    session.revoked = True
    result = issue_pair(user, db)
    record_audit(db, "auth.refresh", "user", user.id, user.id)
    db.commit()
    return result

@router.post("/logout", status_code=204)
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.security.jwt_auth import decode_token
    raw = (request.headers.get("authorization") or "").removeprefix("Bearer ")
    claims = decode_token(raw, "access")
    session = db.query(TokenSession).filter_by(access_jti=claims["jti"], user_id=user.id, revoked=False).first()
    if session:
        session.revoked = True
    record_audit(db, "auth.logout", "user", user.id, user.id)
    db.commit()
    return None
