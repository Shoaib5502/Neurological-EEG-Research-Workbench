import hashlib
import hmac
import math
import secrets
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from backend.database.db import get_db
from backend.database.models import FLClient, FLUpdate, FLRound, ModelVersion, User
from backend.security.access_control import require_role
from backend.security.audit_logs import record_audit
from backend.security.jwt_auth import current_user
from backend.federated.aggregation import fedavg
from backend.federated.update_validation import validate_update

router = APIRouter(prefix="/api/federated", tags=["federated learning"])

class ClientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)

class UpdateBody(BaseModel):
    model_version: str = Field(min_length=1, max_length=128)
    num_examples: int = Field(ge=1, le=10_000_000)
    weights: list[list[float]]
    metrics: dict[str, float] = Field(default_factory=dict)

class RoundCreate(BaseModel):
    model_version: str = Field(min_length=1, max_length=128)
    resulting_version: str = Field(min_length=1, max_length=128)
    client_ids: list[str] | None = Field(default=None, max_length=256)


def _digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()

@router.post("/clients", status_code=201)
def create_client(body: ClientCreate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    if db.query(FLClient).filter_by(name=body.name).first():
        raise HTTPException(status_code=409, detail="Client name already registered")
    token = secrets.token_urlsafe(40)
    client = FLClient(name=body.name, token_hash=_digest(token), active=True)
    db.add(client)
    db.flush()
    record_audit(db, "federated.client.create", "federated_client", client.id, actor.id)
    db.commit()
    return {"client_id": client.id, "name": client.name, "client_token": token,
            "warning": "Save this token securely; it is shown only once."}

@router.post("/clients/{client_id}/rotate")
def rotate_client_token(client_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    client = db.get(FLClient, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Federated client not found")
    token = secrets.token_urlsafe(40)
    client.token_hash = _digest(token)
    client.active = True
    record_audit(db, "federated.client.token.rotate", "federated_client", client.id, actor.id)
    db.commit()
    return {"client_id": client.id, "client_token": token, "warning": "Save this token securely; it is shown only once."}

@router.post("/clients/{client_id}/revoke", status_code=204)
def revoke_client(client_id: str, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    client = db.get(FLClient, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Federated client not found")
    client.active = False
    record_audit(db, "federated.client.revoke", "federated_client", client.id, actor.id)
    db.commit()
    return None

@router.post("/clients/{client_id}/updates", status_code=202)
def submit_update(client_id: str, body: UpdateBody,
                  x_fl_client_token: str | None = Header(default=None),
                  db: Session = Depends(get_db)):
    client = db.get(FLClient, client_id)
    if not client or not client.active or not x_fl_client_token or not hmac.compare_digest(client.token_hash, _digest(x_fl_client_token)):
        record_audit(db, "federated.update.submit", "federated_client", client_id, None, "denied")
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid federated client credentials")
    try:
        weights = validate_update(body.weights, body.num_examples)
    except ValueError as exc:
        record_audit(db, "federated.update.submit", "federated_client", client.id, None, "denied",
                     {"reason": "invalid_update"})
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if len(body.metrics) > 32 or any(not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 1e12
                                     for v in body.metrics.values()):
        raise HTTPException(status_code=422, detail="Metrics must be a bounded map of finite numeric values")
    update = FLUpdate(client_id=client.id, model_version=body.model_version, num_examples=body.num_examples,
                      weights=weights, metrics=body.metrics)
    db.add(update)
    record_audit(db, "federated.update.submit", "federated_client", client.id, None,
                 details={"model_version": body.model_version, "num_examples": body.num_examples})
    db.commit()
    return {"accepted": True, "update_id": update.id, "client_id": client.id}

@router.post("/rounds", status_code=201)
def create_round(body: RoundCreate, actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", db=db)
    q = (db.query(FLUpdate).join(FLClient, FLClient.id == FLUpdate.client_id)
         .filter(FLClient.active.is_(True), FLUpdate.model_version == body.model_version,
                 FLUpdate.consumed.is_(False)).order_by(FLUpdate.created_at.desc()))
    if body.client_ids is not None:
        q = q.filter(FLUpdate.client_id.in_(body.client_ids))
    candidates = q.all()
    latest = {}
    for update in candidates:
        latest.setdefault(update.client_id, update)
    updates = list(latest.values())
    if len(updates) < 2:
        raise HTTPException(status_code=409, detail="At least two authenticated client updates are required")
    try:
        aggregate = fedavg([(u.weights, u.num_examples) for u in updates])
    except ValueError as exc:
        record_audit(db, "federated.round.create", "federated_round", None, actor.id, "denied",
                     {"reason": "validation_failed"})
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if db.query(ModelVersion).filter_by(version=body.resulting_version).first():
        raise HTTPException(status_code=409, detail="Resulting model version already exists")
    previous = db.query(FLRound).order_by(FLRound.round_number.desc()).first()
    round_number = (previous.round_number + 1) if previous else 1
    client_ids = [u.client_id for u in updates]
    total_examples = sum(u.num_examples for u in updates)
    metric_names = set.intersection(*(set(u.metrics) for u in updates)) if updates else set()
    metrics = {key: sum(u.metrics[key] * u.num_examples for u in updates) / total_examples for key in metric_names}
    row = FLRound(round_number=round_number, model_version=body.model_version,
                  resulting_version=body.resulting_version, participants=client_ids,
                  metrics=metrics, aggregate_weights=aggregate)
    db.add(row)
    db.add(ModelVersion(version=body.resulting_version,
                        metadata_json={"parent_version": body.model_version, "round_number": round_number,
                                       "participants": len(client_ids)}))
    for update in updates:
        update.consumed = True
    record_audit(db, "federated.round.create", "federated_round", row.id, actor.id,
                 details={"round_number": round_number, "participants": len(client_ids),
                          "aggregation": "plain_weighted_fedavg"})
    db.commit()
    return {"round_id": row.id, "round_number": row.round_number, "model_version": row.model_version,
            "resulting_version": row.resulting_version, "participants": client_ids,
            "metrics": metrics, "aggregate_weights": aggregate,
            "aggregation_security": "Authenticated, validated client updates; plain weighted FedAvg. Server observes individual updates. No cryptographic secure aggregation or differential privacy."}

@router.get("/status")
def status(actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", "doctor", "researcher", db=db)
    last = db.query(FLRound).order_by(FLRound.round_number.desc()).first()
    return {"active_clients": db.query(FLClient).filter_by(active=True).count(),
            "rounds_completed": db.query(FLRound).count(),
            "pending_updates": db.query(FLUpdate).filter_by(consumed=False).count(),
            "latest_round": ({"round_number": last.round_number, "model_version": last.resulting_version,
                              "participants": len(last.participants), "metrics": last.metrics} if last else None),
            "raw_training_data_uploaded": False,
            "aggregation": "weighted FedAvg; not cryptographic secure aggregation"}

@router.get("/rounds")
def list_rounds(actor: User = Depends(current_user), db: Session = Depends(get_db)):
    require_role(actor, "admin", "doctor", "researcher", db=db)
    rows = db.query(FLRound).order_by(FLRound.round_number.desc()).limit(100).all()
    return [{"round_id": r.id, "round_number": r.round_number, "model_version": r.model_version,
             "resulting_version": r.resulting_version, "participants": len(r.participants),
             "metrics": r.metrics, "created_at": r.created_at} for r in rows]
