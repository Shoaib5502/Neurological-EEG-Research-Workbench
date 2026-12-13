"""Integration tests for the FastAPI EEG engine endpoints."""

from __future__ import annotations

import json

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers_eeg import make_raw, write_edf

from backend.app import app
from backend.eeg_engine.features.extractor import extract_window_features, predictor_columns
from backend.eeg_engine.inference.model_registry import ModelRecord, ModelRegistry


@pytest.fixture()
def client(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    registry_dir = tmp_path / "registry"
    data_dir.mkdir()
    registry_dir.mkdir()
    monkeypatch.setenv("EEG_ENGINE_DATA_DIR", str(data_dir))
    monkeypatch.setenv("EEG_ENGINE_REGISTRY_PATH", str(registry_dir / "registry.json"))
    return TestClient(app)


def _register_tiny_model(registry_dir: str) -> str:
    """Create and register a tiny classical model with the real feature schema."""
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    sample = np.random.default_rng(0).normal(0, 20, (4, 512))
    columns = predictor_columns(extract_window_features(sample, 128.0))
    rng = np.random.default_rng(1)
    X = rng.normal(size=(16, len(columns)))
    y = np.array(["Healthy"] * 8 + ["Parkinson's"] * 8)
    model = Pipeline(
        [("imputer", SimpleImputer(strategy="median")), ("model", LogisticRegression(max_iter=500))]
    )
    model.fit(X, y)

    model_id = "api-test-classical"
    from pathlib import Path

    registry_dir = Path(registry_dir)
    artifact_dir = registry_dir / "models" / model_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, artifact_dir / "model.joblib")
    registry = ModelRegistry()
    registry.register(
        ModelRecord(
            model_id=model_id,
            version="1.0.0",
            task="api-test",
            model_type="classical",
            framework="sklearn",
            classes=["Healthy", "Parkinson's"],
            feature_columns=columns,
            artifact_path=f"models/{model_id}/model.joblib",
            created_at="2026-12-12T00:00:00+00:00",
            status="active",
            metrics={"research_only": True},
            limitations=["test model"],
        )
    )
    return model_id


def test_health_and_models(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["research_only"] is True
    response = client.get("/api/models")
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_full_upload_preprocess_predict_flow(client, tmp_path):
    pytest.importorskip("edfio")
    model_id = _register_tiny_model(str(tmp_path / "registry"))
    raw = make_raw(seconds=10, seed=3)
    edf = write_edf(tmp_path / "sample.edf", raw)

    with open(edf, "rb") as handle:
        response = client.post(
            "/api/eeg/upload",
            files={"file": ("sample.edf", handle, "application/octet-stream")},
            data={"subject_id": "sub-01", "dataset_id": "demo", "label": "Healthy"},
        )
    assert response.status_code == 200, response.text
    upload = response.json()
    recording_id = upload["recording_id"]
    assert upload["status"] == "validated"
    assert upload["metadata"]["n_eeg_channels"] == 4

    response = client.post(
        "/api/eeg/preprocess",
        json={"recording_id": recording_id, "target_sfreq": 128, "window_seconds": 4},
    )
    assert response.status_code == 200, response.text
    preprocessed = response.json()
    assert preprocessed["status"] == "preprocessed"
    assert preprocessed["n_windows"] > 0

    response = client.get("/api/models")
    assert response.json()["count"] == 1
    assert response.json()["models"][0]["model_id"] == model_id

    response = client.post(
        "/api/predict", json={"recording_id": recording_id, "model_id": model_id}
    )
    assert response.status_code == 200, response.text
    prediction = response.json()
    for key in (
        "prediction_id",
        "recording_id",
        "predicted_class",
        "class_scores",
        "model_id",
        "model_version",
        "timestamp",
        "review_status",
        "limitations",
    ):
        assert key in prediction, key
    assert prediction["recording_id"] == recording_id
    assert prediction["research_only"] is True
    assert set(prediction["class_scores"]) == {"Healthy", "Parkinson's"}
    assert prediction["predicted_class"] in prediction["class_scores"]

    fetched = client.get(f"/api/predictions/{prediction['prediction_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["prediction_id"] == prediction["prediction_id"]


def test_upload_rejects_flat_channel(client, tmp_path):
    pytest.importorskip("edfio")
    raw = make_raw(seconds=6, flat_channels=(1,))
    edf = write_edf(tmp_path / "flat.edf", raw)
    with open(edf, "rb") as handle:
        response = client.post(
            "/api/eeg/upload",
            files={"file": ("flat.edf", handle, "application/octet-stream")},
        )
    assert response.status_code == 422
    assert "Flat" in json.dumps(response.json())


def test_upload_rejects_unsupported_format(client, tmp_path):
    bad = tmp_path / "recording.txt"
    bad.write_text("not eeg")
    with open(bad, "rb") as handle:
        response = client.post(
            "/api/eeg/upload",
            files={"file": ("recording.txt", handle, "text/plain")},
        )
    assert response.status_code == 415


def test_predict_unknown_recording(client, tmp_path):
    _register_tiny_model(str(tmp_path / "registry"))
    response = client.post(
        "/api/predict", json={"recording_id": "rec-missing", "task": "api-test"}
    )
    assert response.status_code == 404


def test_get_unknown_prediction(client):
    response = client.get("/api/predictions/pred-missing")
    assert response.status_code == 404
