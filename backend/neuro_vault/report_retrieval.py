"""Policy-enforced report lookup and integrity checking."""
from fastapi import HTTPException
from backend.database.models import Report, Patient
from backend.security.access_control import require_patient_access
from backend.security.audit_logs import record_audit
from backend.neuro_vault.report_storage import decrypt_report


def authorized_report(db, user, report_id: str):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    patient = db.get(Patient, report.patient_id)
    require_patient_access(db, user, patient)
    try:
        contents = decrypt_report(report)
    except Exception as exc:
        record_audit(db, "report.integrity_failure", "report", report.id, user.id, "failure",
                     {"patient_id": report.patient_id})
        db.commit()
        raise HTTPException(status_code=500, detail="Report integrity/decryption check failed") from exc
    return report, contents
