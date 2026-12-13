# EEG Neurological Research Workbench

**Research/software-development prototype only — not a medical device.** This package includes reference-informed synthetic EEG generation, three separate synthetic model pipelines, an optional four-class baseline using the user's supplied feature table, a Streamlit demo, and the earlier raw-EEG research pipeline.

> **Critical provenance statement:** No raw EEG from CHB-MIT, OpenNeuro ds004584, or OpenNeuro ds004504 was downloaded or statistically analysed in this build. The synthetic generator uses public dataset documentation as a design reference, but its disease/event profiles are manually authored simulation assumptions. They are not fitted to measured patient EEG distributions. The uploaded 500-row CSV has unknown provenance and is treated as a separate, unverified feature table.

Do not use any model or prediction in this repository for diagnosis, screening, triage, treatment, medication, emergency decisions, or patient care.

## What's included

| Component | Data | Output | Interpretation |
|---|---|---|---|
| Dementia model | Synthetic EEG windows | Healthy vs Alzheimer's vs FTD | Synthetic-only demonstration |
| Parkinson's model | Synthetic EEG windows | Healthy vs Parkinson's | Synthetic-only demonstration |
| Seizure event model | Synthetic EEG windows | Non-ictal vs ictal-like event | Synthetic event detector demo; not epilepsy diagnosis |
| Optional 4-class baseline | Uploaded 500-row CSV | Healthy / Alzheimer's / Parkinson's / Epilepsy | Exploratory feature-row baseline; provenance unknown |

These are deliberately separate tasks. Seizure event detection is not the same as diagnosing epilepsy. FTD is included in the dementia simulator as a separate class, but no FTD raw EEG was analysed.

## EEG processing and AI classification engine (`backend/eeg_engine`)

A structured, reproducible engine for real EEG recordings, separate from the
synthetic feature demos above. It provides:

- **Ingestion** — EDF, BDF, BrainVision (`.vhdr`), EEGLAB (`.set`) and FIF via
  MNE-Python, with strict validation (sampling frequency, channels, duration,
  non-finite samples, flat/high-amplitude channels) and recording metadata.
- **Preprocessing** — configurable band-pass, optional notch, justified
  resampling, heuristic bad-channel detection, optional ICA, and segmentation
  into overlapping windows. Parameters are recorded so training and inference
  use the same pipeline.
- **Features** — time-domain statistics, Hjorth activity/mobility/complexity,
  delta/theta/alpha/beta/gamma absolute and relative power, spectral entropy,
  spectral edge/peak frequency, inter-channel correlation, and `qc_`-prefixed
  signal-quality fields kept separate from predictors.
- **Models** — Logistic Regression, Random Forest, Extra Trees, RBF SVM and
  Gradient Boosting; CNN, LSTM and a multichannel CNN-LSTM (Keras/TensorFlow
  CPU). Participant-independent splits and grouped CV are enforced.
- **Evaluation** — accuracy, balanced accuracy, precision, recall/sensitivity,
  specificity, macro F1, confusion matrix, ROC-AUC, average precision, Brier
  score and calibration error.
- **Serving** — FastAPI endpoints `POST /api/eeg/upload`,
  `POST /api/eeg/preprocess`, `POST /api/predict`,
  `GET /api/predictions/{prediction_id}`, `GET /api/models`, with a versioned
  JSON model registry and a documented API contract.

```bash
pip install -r requirements-eeg-engine.txt
python -m backend.eeg_main      # http://127.0.0.1:8000 (interactive docs /docs)
python scripts/train_eeg_engine.py --help
```

Seizure-event detection remains a separate task and is never labelled epilepsy
diagnosis. See [`docs/EEG_ENGINE.md`](docs/EEG_ENGINE.md) and
[`docs/API_CONTRACT.md`](docs/API_CONTRACT.md).

## Quick start — synthetic workflow (no 50 GB download)

Python 3.11 or 3.12 is recommended for the bundled model artifacts.

### macOS / Linux

```bash
cd neurological_ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-synthetic.txt
```

### Windows PowerShell

```powershell
cd neurological_ai
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-synthetic.txt
```

### Generate the synthetic EEG feature datasets

```bash
python scripts/generate_synthetic_data.py --output-dir data/synthetic --subjects-per-class 72 --windows-per-subject 3 --seed 20261213
```

This creates three CSV files plus a manifest. The default generates:

- Dementia: 216 synthetic participants (72 per class), 648 windows.
- Parkinson's: 144 synthetic participants (72 per class), 432 windows.
- Seizure events: 144 synthetic participants (72 per class), 432 windows.
- Total: 504 synthetic participant identities across the three separate tasks (not real patients).

Each simulated participant has a persistent subject-level signal shift. Multiple windows from one synthetic participant are aggregated before splitting, so windows from the same synthetic person do not cross train/test partitions.

### Train all three synthetic models

```bash
python scripts/train_synthetic_models.py --task all --features-dir data/synthetic --output-dir outputs/synthetic_models
```

The trainer compares Logistic Regression, Random Forest, Extra Trees and HistGradientBoosting using training-only stratified cross-validation, then evaluates the selected model on a held-out synthetic participant split. QC columns are excluded from model features. Outputs include model weights, feature schema, class list, model comparison, classification report, confusion matrix, holdout predictions and a model card.

### Train the optional model from the supplied 500-row CSV

The supplied archive is bundled as `data/provided/neurological_4class_500.csv`. It has 500 rows, 16 generically named numeric features, and 125 rows for each label before deduplication. It does not include patient IDs, feature definitions, acquisition metadata or source provenance.

Audit found 59 exact duplicate feature rows, all in the Alzheimer's label. The training script removes exact duplicate feature vectors before splitting to avoid identical rows leaking across partitions. This leaves 441 distinct feature vectors (Alzheimer's 66; Healthy 125; Parkinson's 125; Epilepsy 125). This does **not** prove that the remaining rows represent unique people.

Run:

```bash
python scripts/train_uploaded_4class.py --input data/provided/neurological_4class_500.csv --output-dir outputs/provided_4class
```

The split is by deduplicated feature row, not by participant, because the file has no participant identifiers. Metrics are exploratory and cannot be interpreted as patient-level or clinical performance. This four-class baseline is kept separate from the synthetic EEG models; its generic features are not merged with the EEG simulator features.

## Run the dashboard

Install Streamlit if it is not already present:

```bash
pip install streamlit
streamlit run app/streamlit_app.py
```

Select one of the three synthetic tasks or the separately identified supplied 4-class feature baseline. You can use bundled demonstration rows or upload a CSV with the exact feature columns expected by the selected model. The app prominently labels the data limitations and does not accept EDF files in this synthetic-only demo.

## Reproducibility and configuration

- Generator seed: `--seed` (default `20261213`).
- Synthetic participant count: `--subjects-per-class` (default 72 per class; minimum 10).
- Windows per synthetic participant: `--windows-per-subject`.
- Training split seed is fixed in the scripts at 42 for repeatable software tests.
- Model artifacts are saved under `outputs/` and can be regenerated with the commands above.
- Synthetic profile parameters are in `scripts/generate_synthetic_data.py` (`PROFILES`). These are illustrative assumptions, not clinical reference ranges. Edit only with a documented rationale and keep a record of changes.

## Signal simulation details and limitations

The simulator creates multi-channel waveforms from a mixture of delta, theta, alpha, beta and gamma oscillatory components, harmonics, stochastic noise, subject-level variation and occasional artefacts. The seizure-event class includes a simulated evolving rhythmic burst. It extracts time-domain, Hjorth-style, Welch PSD band-power, spectral-entropy and inter-channel-correlation features.

The default simulator uses a common 128 Hz sample rate and task-specific nominal channel counts to make a compact software test environment. These are simulation settings, not a claim that all source recordings share those acquisition settings. Class-dependent spectral profiles are deliberately hand-authored and overlapping; they were not estimated from real patient recordings. Therefore, the synthetic model can learn the assumptions built into the simulator. Even a high synthetic holdout score would not show that the model generalizes to actual EEG.

## Existing raw-EEG research pipeline (optional future work)

The package also retains scripts for inventorying genuine EEG data, building manifests, extracting features, training on the real data and separately evaluating CHB-MIT seizure windows. Those scripts require genuine recordings and correct participant/annotation metadata. The raw-data pipeline has **not** been executed on the three real datasets in this build. Do not mix synthetic rows with real EEG rows and do not label synthetic evaluation as external validation.

Dataset references:

- CHB-MIT: https://physionet.org/content/chbmit/1.0.0/
- Parkinson's ds004584: https://openneuro.org/datasets/ds004584
- Alzheimer's / FTD ds004504: https://openneuro.org/datasets/ds004504

## Backend security and Neuro Vault

The Member 2 Security/Neuro Vault API provides Argon2id authentication, JWT access/refresh sessions, role-based patient access, encrypted patient demographics and report PDFs, Brain ID/QR retrieval, audit logs, and validated Flower/FedAvg components. The Member 1 EEG processing engine is a separate FastAPI service under `backend.app`; its filesystem recordings/predictions are not yet linked to Member 2 patient ownership, encryption, or audit storage. Do not use that standalone engine with identifiable patient data until this integration is completed. Both are research prototypes, not clinical systems. Setup, environment variables, endpoint schemas, role policies, cryptographic boundaries, and Member 1/3 integration notes are in [`docs/MEMBER2_BACKEND.md`](docs/MEMBER2_BACKEND.md).

Install backend dependencies with `python -m pip install -r backend/requirements.txt`; configure local secrets before startup and run `uvicorn backend.main:app --host 0.0.0.0 --port 8000`. API docs are served at `/docs`. Do not commit credentials, private keys, or local database files.

## Tests

```bash
python -m compileall -q scripts app backend
pytest -q
```

Backend security tests can be run separately with `PYTHONPATH=. pytest -q tests/test_backend_security.py tests/test_backend_api.py`. The suite also validates EEG feature extraction, synthetic waveform generation, EEG loading and validation, preprocessing, metric math, leakage-safe splitting, deep model builders, and the EEG API upload → preprocess → predict flow. These tests do not validate clinical correctness.

## Clinical and scientific validation required

Before any clinical research claim, the system needs expert review of the intended use, genuine and independently collected EEG cohorts, subject-level and preferably site-level external validation, acquisition harmonisation, documented artefact handling, pre-registered evaluation, confidence intervals, subgroup analysis, calibration assessment, prospective evaluation, human-factors/risk management and applicable regulatory review. Synthetic-only training is a software-development strategy, not a replacement for real-patient validation.
