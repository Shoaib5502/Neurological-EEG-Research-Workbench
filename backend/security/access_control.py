"""Least-privilege role policies. Doctors may access only records they created."""
from fastapi import HTTPException
from backend.database.models import Patient

ROLES = {"admin", "doctor", "researcher"}
PERMISSIONS = {
    "admin": {"users:manage", "patients:read", "patients:write", "reports:read", "reports:write", "audit:read", "federated:manage"},
    "doctor": {"patients:read", "patients:write", "reports:read", "reports:write"},
    "researcher": {"research:read", "federated:read"},
}


def require_role(user, *roles, db=None):
    if user.role not in roles:
        if db is not None:
            from backend.security.audit_logs import record_audit
            record_audit(db, "access.denied", "authorization", None, user.id, "denied",
                         {"required_roles": list(roles)})
            db.commit()
        raise HTTPException(status_code=403, detail="Insufficient role")
    return user


def require_patient_access(db, user, patient: Patient, *, write: bool = False):
    if user.role == "admin":
        return patient
    if user.role != "doctor" or patient.created_by != user.id:
        from backend.security.audit_logs import record_audit
        record_audit(db, "access.denied", "patient", patient.id, user.id, "denied",
                     {"operation": "write" if write else "read"})
        db.commit()
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient
