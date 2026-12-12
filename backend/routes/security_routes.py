from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import AuditLog, User
from backend.security.access_control import require_role
from backend.security.jwt_auth import current_user

router = APIRouter(prefix="/api/security", tags=["security"])

@router.get("/audit-logs")
def list_audit_logs(limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0),
                    actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
    return [{"id": row.id, "actor_id": row.actor_id, "action": row.action,
             "resource_type": row.resource_type, "resource_id": row.resource_id,
             "outcome": row.outcome, "details": row.details, "created_at": row.created_at} for row in rows]
