from datetime import datetime, timezone
import math
from typing import Literal
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import Patient, Report, User, EEGRecording, Prediction
from backend.security.access_control import require_patient_access, require_role
from backend.security.audit_logs import record_audit
from backend.security.jwt_auth import current_user
from backend.neuro_vault.brain_id import new_brain_id
from backend.neuro_vault.qr_generator import brain_qr_png
from backend.neuro_vault.pdf_generator import make_report_pdf
from backend.neuro_vault.report_storage import encrypt_report
from backend.neuro_vault.report_retrieval import authorized_report

router = APIRouter(tags=["neuro-vault", "reports"])

class BrainIDRequest(BaseModel):
    patient_id: str = Field(min_length=1, max_length=64)

class ReportCreate(BaseModel):
    patient_id: str = Field(min_length=1, max_length=64)
    recording_reference: str = Field(min_length=1, max_length=128)
    prediction_reference: str | None = Field(default=None, max_length=128)
    model_version: str = Field(min_length=1, max_length=128)
    model_output: str = Field(min_length=1, max_length=500)
    class_scores: dict[str, float] = Field(default_factory=dict)
    review_status: Literal["unreviewed", "reviewed", "flagged"] = "unreviewed"

@router.post("/api/vault/brain-id", status_code=201)
def assign_brain_id(body: BrainIDRequest, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    patient = db.get(Patient, body.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    require_patient_access(db, actor, patient, write=True)
    if not patient.brain_id:
        patient.brain_id = new_brain_id()
    record_audit(db, "vault.brain_id.assign", "patient", patient.id, actor.id)
    db.commit()
    return {"brain_id": patient.brain_id, "patient_id": patient.id}

@router.get("/api/vault/{brain_id}")
def get_vault(brain_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    patient = db.query(Patient).filter_by(brain_id=brain_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Vault entry not found")
    require_patient_access(db, actor, patient)
    reports = db.query(Report).filter_by(patient_id=patient.id).order_by(Report.created_at.desc()).all()
    record_audit(db, "vault.read", "patient", patient.id, actor.id)
    db.commit()
    return {"brain_id": patient.brain_id, "patient_id": patient.id,
            "reports": [{"report_id": r.id, "recording_reference": r.recording_reference,
                         "model_version": r.model_version, "review_status": r.review_status,
                         "created_at": r.created_at} for r in reports]}

@router.get("/api/vault/{brain_id}/qr.png")
def get_qr(brain_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    patient = db.query(Patient).filter_by(brain_id=brain_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Vault entry not found")
    require_patient_access(db, actor, patient)
    record_audit(db, "vault.qr.read", "patient", patient.id, actor.id)
    db.commit()
    return Response(brain_qr_png(patient.brain_id), media_type="image/png",
                    headers={"Cache-Control": "no-store"})

@router.post("/api/vault/reports", status_code=201)
def create_report(body: ReportCreate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    patient = db.get(Patient, body.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    require_patient_access(db, actor, patient, write=True)
    if any(len(k) > 80 or not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 1e12
           for k, v in body.class_scores.items()):
        raise HTTPException(status_code=422, detail="Class scores must be a bounded map of finite numeric scores")
    if len(body.class_scores) > 64:
        raise HTTPException(status_code=422, detail="Too many class scores")
    now = datetime.now(timezone.utc)
    report_id = __import__("uuid").uuid4().hex
    pdf = make_report_pdf(brain_id=patient.brain_id, recording_reference=body.recording_reference,
                          model_output=body.model_output, class_scores=body.class_scores,
                          model_version=body.model_version, timestamp=now.isoformat(), review_status=body.review_status)
    encrypted, nonce, wrapped, algorithm, signature, digest = encrypt_report(pdf, report_id)
    report = Report(id=report_id, patient_id=patient.id, recording_reference=body.recording_reference,
                    prediction_reference=body.prediction_reference, model_version=body.model_version,
                    review_status=body.review_status, metadata_json={"content_sha256": digest}, pdf_ciphertext=encrypted,
                    nonce=nonce, wrapped_key=wrapped, key_wrap_algorithm=algorithm, signature=signature,
                    created_by=actor.id, created_at=now)
    db.add(EEGRecording(patient_id=patient.id, external_recording_id=body.recording_reference))
    if body.prediction_reference:
        db.add(Prediction(patient_id=patient.id, external_prediction_id=body.prediction_reference,
                          model_version=body.model_version,
                          output={"report_id": report_id}))
    db.add(report)
    record_audit(db, "report.create", "report", report_id, actor.id,
                 details={"patient_id": patient.id})
    db.commit()
    return {"report_id": report.id, "brain_id": patient.brain_id, "created_at": report.created_at,
            "signature_present": report.signature is not None}

@router.get("/api/reports/{report_id}")
def retrieve_report(report_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "doctor", "admin", db=db)
    report, pdf = authorized_report(db, actor, report_id)
    record_audit(db, "report.read", "report", report.id, actor.id,
                 details={"patient_id": report.patient_id, "signature_present": report.signature is not None})
    db.commit()
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="neuro-report-{report.id}.pdf"',
                             "Cache-Control": "no-store"})
