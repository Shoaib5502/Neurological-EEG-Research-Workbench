# EEG engine package

Research-only EEG ingestion, preprocessing, feature extraction, classical and
deep models, evaluation, versioning and FastAPI routes. **Not a medical device.**

Full technical documentation: [`docs/EEG_ENGINE.md`](../../docs/EEG_ENGINE.md).
API contract: [`docs/API_CONTRACT.md`](../../docs/API_CONTRACT.md).

## Quick use

```python
from backend.eeg_engine.ingestion.loader import load_recording
from backend.eeg_engine.ingestion.validation import RecordingValidator
from backend.eeg_engine.preprocessing.pipeline import PreprocessingPipeline, PreprocessConfig
from backend.eeg_engine.features.extractor import extract_window_features

raw, recording_id = load_recording("recording.edf")
report = RecordingValidator().validate(raw, recording_id=recording_id, path="recording.edf")
if not report.ok:
    raise ValueError(report.errors)

result = PreprocessingPipeline().run(raw, PreprocessConfig(), recording_id=recording_id)
features = [extract_window_features(w, result.sfreq) for w in result.windows]
```

## Run the API

```bash
pip install -r requirements-eeg-engine.txt
python backend/main.py        # http://127.0.0.1:8000  (docs at /docs)
```

## Train a model

```bash
python scripts/train_eeg_engine.py --mode classical \
  --features data/synthetic/dementia-3class_features.csv \
  --task dementia-3class --positive-class "Alzheimer's"

python scripts/generate_synthetic_raw_windows.py --task pd-vs-healthy
python scripts/train_eeg_engine.py --mode deep \
  --raw-npz data/synthetic_raw/pd-vs-healthy_raw.npz \
  --task pd-vs-healthy --model-type cnn_lstm
```

## Test

```bash
python -m pytest -q
```

## Layout

| Subpackage | Contents |
|---|---|
| `ingestion` | MNE loaders, strict validation, recording metadata |
| `preprocessing` | band-pass/notch/resample/detrend, bad channels, optional ICA, segmentation |
| `features` | time/frequency/Hjorth/correlation features + `qc_` quality fields |
| `models` | classical candidates, CNN/LSTM/CNN-LSTM, evaluation, training |
| `inference` | model registry/versioning, unified predictor |
| `routes` | `/api/eeg/*`, `/api/predict`, `/api/predictions/*`, `/api/models` |

All outputs are labelled research-only and carry limitations and a review
status. Never use them for diagnosis, screening, triage, treatment or
patient-care decisions.
