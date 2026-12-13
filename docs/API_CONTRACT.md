# EEG Engine API contract

**Research prototype only — not a medical device.** Every response is an
associational model output. Do not use it for diagnosis, screening, triage,
treatment or patient-care decisions.

Base URL (local): `http://127.0.0.1:8000`
Interactive docs: `/docs` (OpenAPI at `/openapi.json`).

Run the service:

```bash
python -m backend.eeg_main       # 0.0.0.0:8000 (development EEG engine)
# or
uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

> This EEG engine API remains a separate Member 1 prototype. Its filesystem recording/prediction store is not yet linked to patient ownership, encrypted Neuro Vault storage, or the Member 2 auth/audit database. Do not use it to store identifiable patient data or expose it to untrusted networks until that integration is completed. For the security and Neuro Vault API, run `uvicorn backend.main:app --host 0.0.0.0 --port 8001`.

Configuration environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `EEG_ENGINE_DATA_DIR` | `<repo>/data` | uploads / processed windows / predictions |
| `EEG_ENGINE_REGISTRY_PATH` | `<repo>/outputs/eeg_engine/registry.json` | model registry |
| `EEG_API_CORS_ORIGINS` | `*` | comma-separated allowed CORS origins (restrict in production) |
| `PORT` / `EEG_API_PORT` | `8000` | listening port |

---

## Shared identifiers

| Identifier | Format | Created by | Used by |
|---|---|---|---|
| `recording_id` | `rec-<12 hex>` | `POST /api/eeg/upload` | preprocess, predict, retrieval |
| `prediction_id` | `pred-<12 hex>` | `POST /api/predict` | `GET /api/predictions/{prediction_id}` |
| `model_id` | caller/registry supplied | training script | `POST /api/predict`, `GET /api/models` |
| `model_version` | semantic version string | training script | prediction payload |

These IDs are the coordination point with Member 2 (database / Neuro Vault).
The prediction payload is designed to be stored verbatim.

---

## 1. `POST /api/eeg/upload`

Multipart form.

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file | yes | `.edf`, `.bdf`, `.vhdr`, `.set`, `.fif` |
| `subject_id` | string | no | research participant id; inferred conservatively from BIDS/CHB-MIT paths when absent |
| `participant_id` | string | no | defaults to `subject_id` |
| `dataset_id` | string | no | e.g. `ds004584`, `chbmit` |
| `label` | string | no | **research label, not a diagnosis** |

Responses:

* `200` — validated and stored.
* `415` — unsupported file extension.
* `422` — validation failed (short recording, flat channel, non-finite samples,
  unreadable file). The body contains `errors`, `checks` and `metadata`.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/eeg/upload \
  -F "file=@sample.edf" -F "subject_id=sub-01" -F "dataset_id=ds004584"
```

```json
{
  "recording_id": "rec-7d46f9777388",
  "status": "validated",
  "message": "Recording validated and stored. Call /api/eeg/preprocess to segment it.",
  "metadata": {
    "recording_id": "rec-7d46f9777388",
    "file_name": "sample.edf",
    "file_format": "European Data Format",
    "sfreq": 500.0,
    "n_channels": 64,
    "n_eeg_channels": 64,
    "channel_names": ["Fp1", "Fp2"],
    "eeg_channel_names": ["Fp1", "Fp2"],
    "duration_seconds": 120.0,
    "n_samples": 60000,
    "subject_id": "sub-01",
    "participant_id": "sub-01",
    "dataset_id": "ds004584",
    "label": null,
    "subject_id_source": "caller",
    "qc": {"nonfinite_fraction": 0.0, "flat_channel_count": 0}
  },
  "validation": {"ok": true, "warnings": [], "checks": {"sfreq_positive": true}}
}
```

## 2. `POST /api/eeg/preprocess`

JSON body (all fields optional except `recording_id`):

```json
{
  "recording_id": "rec-7d46f9777388",
  "low_hz": 0.5,
  "high_hz": 40.0,
  "notch_hz": null,
  "target_sfreq": 128.0,
  "window_seconds": 4.0,
  "overlap": 0.5,
  "detrend": true,
  "max_windows": 512,
  "ica_enabled": false,
  "bad_channel_detection": true,
  "interpolate_bad_channels": false
}
```

Response `200`:

```json
{
  "recording_id": "rec-7d46f9777388",
  "status": "preprocessed",
  "sfreq": 128.0,
  "n_channels": 64,
  "channel_names": ["Fp1", "Fp2"],
  "duration_seconds": 120.0,
  "n_windows": 58,
  "qc": {"n_windows": 58, "qc_flagged_windows": 0, "qc_flag_rate": 0.0, "bad_channels": []},
  "bad_channels": [],
  "ica": {"applied": false, "reason": "ICA not enabled"},
  "warnings": [],
  "params": {"low_hz": 0.5, "high_hz": 40.0, "target_sfreq": 128.0, "window_seconds": 4.0, "overlap": 0.5},
  "message": "Windows stored. Call /api/predict with this recording_id."
}
```

`422` if preprocessing fails (e.g. recording shorter than one window).

## 3. `POST /api/predict`

```json
{"recording_id": "rec-7d46f9777388", "model_id": "pd-vs-healthy-cnn_lstm-20261212", "task": null, "save": true}
```

`model_id` or `task` must resolve to a registered model. `save=false` skips
persistence (the payload is still returned).

Response `200` (the canonical prediction payload):

```json
{
  "prediction_id": "pred-eda0188051be",
  "recording_id": "rec-7d46f9777388",
  "predicted_class": "Healthy",
  "class_scores": {"Alzheimer's": 0.033, "Healthy": 0.967},
  "model_id": "dementia-ad-classical-demo",
  "model_version": "1.0.0",
  "model_type": "classical",
  "timestamp": "2026-12-12T23:08:49.373185+00:00",
  "review_status": "pending_research_review",
  "limitations": [
    "Research prototype only; not a clinically validated medical device.",
    "Not intended for diagnosis, screening, triage, treatment or patient-care decisions.",
    "Model performance has not been established on independently collected real-patient cohorts.",
    "Predicted research class is an associational model output, not a clinical finding."
  ],
  "research_only": true,
  "per_window": [],
  "qc": {},
  "notes": "synthetic-only demo"
}
```

`class_scores` keys exactly match the model's `classes`. `per_window` is
populated for deep models and empty for classical models (classical scores are
recording-level after median aggregation).

## 4. `GET /api/predictions/{prediction_id}`

Returns the stored payload, or `404`.

## 5. `GET /api/models` and `GET /api/models/{model_id}`

`GET /api/models?task=pd-vs-healthy&status=active` returns:

```json
{
  "models": [
    {
      "model_id": "pd-vs-healthy-cnn_lstm-20261212",
      "version": "1.0.0",
      "task": "pd-vs-healthy",
      "model_type": "deep",
      "framework": "keras",
      "classes": ["Healthy", "Parkinson's"],
      "status": "active",
      "created_at": "2026-12-12T23:09:00+00:00",
      "feature_columns": null,
      "input_shape": [512, 64],
      "metrics": {"holdout_participants": 6, "research_only": true},
      "limitations": ["Research prototype only; not a clinically validated medical device."],
      "research_only": true,
      "artifact_path": "models/pd-vs-healthy-cnn_lstm-20261212/model.keras"
    }
  ],
  "count": 1
}
```

## 6. Recording status

`GET /api/eeg/recordings` lists ids; `GET /api/eeg/recordings/{recording_id}`
returns metadata plus whether preprocessing has run.

---

## Member 2 — database / Neuro Vault coordination

* Persist the prediction payload verbatim; `prediction_id` is the primary key.
* `recording_id` links to the stored upload and preprocessed windows.
* `model_id` + `model_version` identify the exact artifact; store the model
  card and metrics alongside.
* `review_status` defaults to `pending_research_review`; the workflow engine
  should treat it as a required human-review gate, not a clinical sign-off.
* Replace `backend/eeg_engine/storage.py` with database persistence behind the
  same method names if desired; the routes depend only on that interface.

## Member 3 — frontend coordination

* Upload: show `metadata` (channels, sfreq, duration) and `validation.warnings`.
* Preprocess: show `n_windows`, `qc.qc_flagged_windows`, `bad_channels`.
* Predict: show `predicted_class`, `class_scores` as a bar chart, and **always**
  render `limitations` and `research_only`.
* Models: render `classes`, `input_shape`/`feature_columns`, `metrics` and
  `limitations`; never present a score as a diagnosis.

## Error format

Errors use the standard FastAPI `{"detail": ...}` shape. Validation failures
return a structured object:

```json
{"detail": {"message": "EEG recording failed validation", "recording_id": "rec-...", "errors": ["Flat/degenerate EEG channel(s): ['EEG02']"], "checks": {"no_flat_channels": false}, "metadata": {}}}
```
