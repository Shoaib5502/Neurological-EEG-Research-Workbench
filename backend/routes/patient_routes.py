import json
from datetime import date
from pydantic import BaseModel, Field, field_validator
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import Patient, User
from backend.security.access_control import require_patient_access, require_role
from backend.security.audit_logs import record_audit
from backend.security.encryption import encrypt_json, decrypt_json
from backend.security.jwt_auth import current_user

router = APIRouter(prefix="/api/patients", tags=["patients"])

class PatientCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    date_of_birth: str | None = Field(default=None, max_length=10)
    sex: str | None = Field(default=None, max_length=32)
    external_patient_reference: str | None = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def non_blank_name(cls, value):
        if not value.strip():
            raise ValueError("full_name must not be blank")
        return value.strip()

    @field_validator("date_of_birth")
    @classmethod
    def valid_birth_date(cls, value):
        if value is not None:
            date.fromisoformat(value)
        return value


def _decrypt(patient: Patient):
    aad = patient.id.encode()
    raw = decrypt_json(patient.demographics_ciphertext, patient.demographics_nonce, patient.demographics_key, aad)
    return json.loads(raw)

@router.post("", status_code=201)
def create_patient(body: PatientCreate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    import uuid
    patient_id = str(uuid.uuid4())
    demographics = body.model_dump()
    encrypted, nonce, wrapped = encrypt_json(json.dumps(demographics, separators=(",", ":")).encode(), patient_id.encode())
    patient = Patient(id=patient_id, brain_id=str(uuid.uuid4()), created_by=actor.id,
                      demographics_ciphertext=encrypted, demographics_nonce=nonce, demographics_key=wrapped)
    db.add(patient)
    record_audit(db, "patient.create", "patient", patient.id, actor.id)
    db.commit()
    return {"patient_id": patient.id, "brain_id": patient.brain_id, "created_at": patient.created_at}

@router.get("")
def list_patients(actor: User = Depends(current_user), db: Session = Depends(get_db)):
    query = db.query(Patient)
    if actor.role == "doctor":
        query = query.filter(Patient.created_by == actor.id)
    elif actor.role == "researcher":
        # A deidentified listing contains opaque IDs only; no demographics or direct record access.
        rows = query.all()
        record_audit(db, "patient.list.deidentified", "patient_collection", None, actor.id, details={"count": len(rows)})
        db.commit()
        return [{"patient_id": p.id} for p in rows]
    elif actor.role != "admin":
        raise HTTPException(status_code=403, detail="Insufficient role")
    rows = query.order_by(Patient.created_at.desc()).all()
    record_audit(db, "patient.list", "patient_collection", None, actor.id, details={"count": len(rows)})
    db.commit()
    return [{"patient_id": p.id, "brain_id": p.brain_id, "created_at": p.created_at} for p in rows]

@router.get("/{patient_id}")
def get_patient(patient_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    require_patient_access(db, actor, patient)
    record_audit(db, "patient.read", "patient", patient.id, actor.id)
    db.commit()
    return {"patient_id": patient.id, "brain_id": patient.brain_id, "demographics": _decrypt(patient), "created_at": patient.created_at}
