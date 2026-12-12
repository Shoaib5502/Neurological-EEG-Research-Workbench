"""Account creation helpers and initial administrator bootstrap."""
import os
from sqlalchemy.orm import Session
from backend.database.models import User, Role, Permission
from backend.security.password_hashing import hash_password


ROLE_PERMISSIONS = {
    "admin": {"users:manage", "patients:read", "patients:write", "reports:read", "reports:write", "audit:read", "federated:manage"},
    "doctor": {"patients:read", "patients:write", "reports:read", "reports:write"},
    "researcher": {"research:read", "federated:read"},
}


def ensure_roles(db: Session) -> None:
    descriptions = {"admin": "System administration", "doctor": "Authorized patient and report access",
                    "researcher": "Deidentified research and federated status"}
    permission_descriptions = {
        "users:manage": "Create and manage user accounts", "patients:read": "Read authorized patient records",
        "patients:write": "Create patient records", "reports:read": "Retrieve authorized reports",
        "reports:write": "Create reports", "audit:read": "Read security audit logs",
        "federated:manage": "Manage federated clients and rounds", "research:read": "Read deidentified information",
        "federated:read": "Read federated status and round summaries",
    }
    perms = {}
    for code, description in permission_descriptions.items():
        permission = db.get(Permission, code)
        if permission is None:
            permission = Permission(code=code, description=description)
            db.add(permission)
        perms[code] = permission
    for role_name, description in descriptions.items():
        role = db.get(Role, role_name)
        if role is None:
            role = Role(name=role_name, description=description)
            db.add(role)
        expected = ROLE_PERMISSIONS[role_name]
        present = {permission.code for permission in role.permissions}
        role.permissions.extend(perms[code] for code in expected if code not in present)
    db.flush()


def create_user(db: Session, email: str, password: str, role: str = "researcher") -> User:
    ensure_roles(db)
    email = email.strip().lower()
    parts = email.split("@")
    if len(parts) != 2 or not parts[0] or "." not in parts[1] or any(ch.isspace() for ch in email) or len(email) > 320:
        raise ValueError("A valid email address is required")
    if role not in {"admin", "doctor", "researcher"}:
        raise ValueError("Unsupported role")
    if db.query(User).filter_by(email=email).first():
        raise ValueError("Email already registered")
    user = User(email=email, password_hash=hash_password(password), role=role)
    db.add(user)
    db.flush()
    return user


def bootstrap_admin(db: Session) -> User | None:
    email, password = os.getenv("BOOTSTRAP_ADMIN_EMAIL"), os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    if not email and not password:
        return None
    if not email or not password:
        raise RuntimeError("Set both BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD")
    existing = db.query(User).filter_by(email=email.lower()).first()
    if existing:
        return existing
    return create_user(db, email, password, "admin")
