import base64
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.db import Base, get_db, init_db
from backend.security.authentication import create_user
from backend.main import create_app

@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-that-is-longer-than-32-chars")
    monkeypatch.setenv("DATA_ENCRYPTION_KEY_B64", base64.urlsafe_b64encode(os.urandom(32)).decode())
    monkeypatch.delenv("BOOTSTRAP_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("BOOTSTRAP_ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("RSA_PRIVATE_KEY_PATH", raising=False)
    monkeypatch.delenv("RSA_PUBLIC_KEY_PATH", raising=False)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    init_db(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()
    app = create_app()
    app.dependency_overrides[get_db] = override_db
    with TestingSession() as db:
        doctor = create_user(db, "doctor@example.test", "doctor test password 123", "doctor")
        other = create_user(db, "other@example.test", "other doctor password 123", "doctor")
        create_user(db, "admin@example.test", "administrator password 123", "admin")
        db.commit()
        doctor_id, other_id = doctor.id, other.id
    with TestClient(app) as client:
        yield client, TestingSession, doctor_id, other_id
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def login(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_register_login_refresh_logout_and_revocation(api):
    client, _, _, _ = api
    response = client.post("/api/auth/register", json={"email": "r@example.test", "password": "long enough password 123"})
    assert response.status_code == 201
    token = login(client, "r@example.test", "long enough password 123")
    refresh_token = client.post("/api/auth/login", json={"email": "r@example.test", "password": "long enough password 123"}).json()["refresh_token"]
    refresh = client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh.status_code == 200
    assert client.get("/api/patients", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 204
    assert client.get("/api/patients", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert client.get("/api/patients").status_code == 401


def test_patient_and_encrypted_report_are_owner_scoped(api):
    client, session_factory, _, _ = api
    doctor = login(client, "doctor@example.test", "doctor test password 123")
    other = login(client, "other@example.test", "other doctor password 123")
    headers = {"Authorization": f"Bearer {doctor}"}
    patient_response = client.post("/api/patients", headers=headers,
        json={"full_name": "Example Person", "date_of_birth": "1970-01-01"})
    assert patient_response.status_code == 201, patient_response.text
    patient = patient_response.json()
    report_response = client.post("/api/vault/reports", headers=headers, json={
        "patient_id": patient["patient_id"], "recording_reference": "recording-from-member-1",
        "prediction_reference": "prediction-from-member-1", "model_version": "research-v1",
        "model_output": "illustrative class", "class_scores": {"class-a": 0.75, "class-b": 0.25}})
    assert report_response.status_code == 201, report_response.text
    report_id = report_response.json()["report_id"]
    db = session_factory()
    from backend.database.models import Patient, Report
    stored_patient = db.get(Patient, patient["patient_id"])
    stored_report = db.get(Report, report_id)
    assert b"Example Person" not in stored_patient.demographics_ciphertext
    assert b"illustrative class" not in stored_report.pdf_ciphertext
    assert "illustrative class" not in str(stored_report.metadata_json)
    db.close()
    assert client.get(f"/api/reports/{report_id}", headers=headers).content.startswith(b"%PDF")
    assert client.get(f"/api/patients/{patient['patient_id']}", headers={"Authorization": f"Bearer {other}"}).status_code == 404
    assert client.get(f"/api/reports/{report_id}", headers={"Authorization": f"Bearer {other}"}).status_code == 404
    assert client.get(f"/api/vault/{patient['brain_id']}/qr.png", headers=headers).headers["content-type"] == "image/png"
    db = session_factory()
    stored_report = db.get(Report, report_id)
    stored_report.pdf_ciphertext = stored_report.pdf_ciphertext[:-1] + bytes([stored_report.pdf_ciphertext[-1] ^ 1])
    db.commit(); db.close()
    assert client.get(f"/api/reports/{report_id}", headers=headers).status_code == 500


def test_researcher_cannot_retrieve_patient_report(api):
    client, _, _, _ = api
    doctor = login(client, "doctor@example.test", "doctor test password 123")
    doctor_headers = {"Authorization": f"Bearer {doctor}"}
    p = client.post("/api/patients", headers=doctor_headers, json={"full_name": "Private Name"}).json()
    report = client.post("/api/vault/reports", headers=doctor_headers, json={
        "patient_id": p["patient_id"], "recording_reference": "r-1", "model_version": "v1",
        "model_output": "output"}).json()
    client.post("/api/auth/register", json={"email": "research@example.test", "password": "research passphrase 123"})
    researcher = login(client, "research@example.test", "research passphrase 123")
    response = client.get(f"/api/reports/{report['report_id']}", headers={"Authorization": f"Bearer {researcher}"})
    assert response.status_code == 403


def test_authenticated_fl_updates_require_two_clients_and_log_round(api):
    client, _, _, _ = api
    admin = login(client, "admin@example.test", "administrator password 123")
    admin_headers = {"Authorization": f"Bearer {admin}"}
    a = client.post("/api/federated/clients", headers=admin_headers, json={"name": "Hospital A"}).json()
    b = client.post("/api/federated/clients", headers=admin_headers, json={"name": "Hospital B"}).json()
    for entry, vector in ((a, [1.0, 3.0]), (b, [5.0, 7.0])):
        response = client.post(f"/api/federated/clients/{entry['client_id']}/updates",
            headers={"X-FL-Client-Token": entry["client_token"]},
            json={"model_version": "model-v1", "num_examples": 1, "weights": [vector]})
        assert response.status_code == 202, response.text
    bad = client.post(f"/api/federated/clients/{a['client_id']}/updates",
        headers={"X-FL-Client-Token": "wrong"},
        json={"model_version": "model-v1", "num_examples": 1, "weights": [[1.0]]})
    assert bad.status_code == 401
    result = client.post("/api/federated/rounds", headers=admin_headers,
        json={"model_version": "model-v1", "resulting_version": "model-v2"})
    assert result.status_code == 201, result.text
    body = result.json()
    assert body["aggregate_weights"] == [[3.0, 5.0]]
    assert "No cryptographic secure aggregation" in body["aggregation_security"]
    assert client.get("/api/federated/status", headers=admin_headers).json()["rounds_completed"] == 1
    revoked = client.post(f"/api/federated/clients/{a['client_id']}/revoke", headers=admin_headers)
    assert revoked.status_code == 204
    denied = client.post(f"/api/federated/clients/{a['client_id']}/updates",
        headers={"X-FL-Client-Token": a["client_token"]},
        json={"model_version": "model-v2", "num_examples": 1, "weights": [[1.0]]})
    assert denied.status_code == 401
    rotated = client.post(f"/api/federated/clients/{a['client_id']}/rotate", headers=admin_headers).json()
    old_token = client.post(f"/api/federated/clients/{a['client_id']}/updates",
        headers={"X-FL-Client-Token": a["client_token"]},
        json={"model_version": "model-v2", "num_examples": 1, "weights": [[1.0]]})
    assert old_token.status_code == 401
    new_token = client.post(f"/api/federated/clients/{a['client_id']}/updates",
        headers={"X-FL-Client-Token": rotated["client_token"]},
        json={"model_version": "model-v2", "num_examples": 1, "weights": [[1.0]]})
    assert new_token.status_code == 202
    assert client.get("/api/security/audit-logs", headers=admin_headers).status_code == 200
