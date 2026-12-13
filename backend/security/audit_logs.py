"""Append-only application audit event helper; never put patient contents in details."""
from backend.database.models import AuditLog


def record_audit(db, action: str, resource_type: str, resource_id: str | None = None,
                 actor_id: str | None = None, outcome: str = "success", details: dict | None = None):
    row = AuditLog(actor_id=actor_id, action=action, resource_type=resource_type,
                   resource_id=resource_id, outcome=outcome, details=details or {})
    db.add(row)
    db.flush()
    return row
