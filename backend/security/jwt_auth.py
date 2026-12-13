"""JWT issuance and database-backed access/refresh session revocation."""
from __future__ import annotations
import os
import uuid
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import TokenSession, User

bearer = HTTPBearer(auto_error=False)


def _secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY")
    if not secret or len(secret) < 32:
        raise RuntimeError("Set JWT_SECRET_KEY to a randomly generated secret of at least 32 characters")
    return secret


def issue_pair(user: User, db: Session) -> dict:
    now = datetime.now(timezone.utc)
    access_exp = now + timedelta(minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", "15")))
    refresh_exp = now + timedelta(days=int(os.getenv("REFRESH_TOKEN_DAYS", "7")))
    access_jti, refresh_jti = str(uuid.uuid4()), str(uuid.uuid4())
    common = {"sub": user.id, "role": user.role, "iat": now, "iss": "neuro-eeg-workbench"}
    access = jwt.encode({**common, "jti": access_jti, "type": "access", "exp": access_exp}, _secret(), algorithm="HS256")
    refresh = jwt.encode({**common, "jti": refresh_jti, "type": "refresh", "exp": refresh_exp}, _secret(), algorithm="HS256")
    db.add(TokenSession(user_id=user.id, access_jti=access_jti, refresh_jti=refresh_jti, expires_at=refresh_exp))
    db.flush()
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer", "expires_in": int((access_exp-now).total_seconds())}


def decode_token(token: str, expected_type: str) -> dict:
    try:
        claims = jwt.decode(token, _secret(), algorithms=["HS256"], issuer="neuro-eeg-workbench")
        if claims.get("type") != expected_type:
            raise ValueError("wrong token type")
        return claims
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"}) from exc


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials:
        raise HTTPException(status_code=401, detail="Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    claims = decode_token(credentials.credentials, "access")
    session = db.query(TokenSession).filter_by(access_jti=claims["jti"], revoked=False).first()
    user = db.get(User, claims.get("sub"))
    if not session or not user or not user.is_active or session.user_id != user.id:
        raise HTTPException(status_code=401, detail="Session revoked or user inactive")
    return user
