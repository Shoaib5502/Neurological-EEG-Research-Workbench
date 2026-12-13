# EEG processing and AI classification engine — technical documentation

**Research prototype only — not a medical device.** This module implements EEG
ingestion, preprocessing, feature extraction, classical and deep learning
models, evaluation, model versioning and a FastAPI service. It does **not**
provide diagnosis, screening, triage, treatment or patient-care output. No
bundled model is clinically validated.

Scientific rules enforced by design:

* Seizure-event detection is a separate task and is never labelled epilepsy
  diagnosis.
* Synthetic results are always marked synthetic and never presented as real
  patient performance.
* Unrelated datasets are not mixed into one classifier without justification.
* Quality-control fields (`qc_`) are kept separate from disease predictors and
  excluded from model input by default.
* Every prediction carries a review status and limitations.

---

## 1. Layout

```
backend/
  app.py                     FastAPI application factory
  main.py                    uvicorn entrypoint
  eeg_engine/
    config.py                bands, supported formats, PreprocessConfig, limitations
    storage.py               uploads / processed windows / predictions
    schemas.py               Pydantic request/response contracts
    ingestion/
      loader.py              EDF/BDF/BrainVision/EEGLAB/FIF via MNE
      validation.py          strict validation + RecordingMetadata
      recording_metadata.py  metadata dataclass, hashing, conservative id inference
    preprocessing/
      filtering.py           band-pass, notch, resample, detrend
      artifact_removal.py    bad-channel detection, optional ICA
      segmentation.py        fixed-length overlapping windows
      pipeline.py            reproducible orchestration + QC summary
    features/
      extractor.py           time/frequency/Hjorth/correlation + qc_ fields
    models/
      classical_models.py    LR, RF, ExtraTrees, SVM, Gradient Boosting candidates
      cnn.py, lstm.py, cnn_lstm.py
      deep_data.py           sequence conversion, label encoding, class weights
      evaluate.py            leakage-safe splits, grouped CV, full metrics
      train.py               classical + deep training orchestration
    inference/
      model_registry.py      JSON registry, versioning, status
      predictor.py           unified classical/deep inference
    routes/
      eeg_routes.py          /api/eeg/*
      prediction_routes.py   /api/predict, /api/predictions/*, /api/models
```

The flat `scripts/extract_features.py` remains for backward compatibility and
now delegates to `features/extractor.py`, so there is one canonical feature
implementation.

---

## 2. Ingestion and validation

Supported formats: `.edf`, `.bdf`, `.vhdr` (BrainVision), `.set` (EEGLAB),
`.fif` (MNE). All are read with MNE-Python and preloaded.

`RecordingValidator` refuses a recording when any of the following fail:

* sampling frequency missing/non-positive, or different from an expected value;
* no EEG channels, duplicate channel names, or missing expected channels;
* duration below the minimum (default 2 s);
* non-finite sample fraction above the maximum (default 0);
* flat/degenerate channels (default: reject; configurable).

High-amplitude channels and extra channels are reported as warnings. The
validator also extracts `RecordingMetadata` (format, sfreq, channels, duration,
sample count, channel types, measurement date, line-noise frequency, file hash)
and records whether `subject_id` was caller-supplied or inferred from a BIDS /
CHB-MIT directory. Identity inference is deliberately conservative; the
CHB-MIT `chb01`/`chb21` duplicate person is **not** silently reconciled (see
`DATASET_AUDIT.md`).

---

## 3. Preprocessing

`PreprocessConfig` (all values recorded in the report and model metadata):

| Parameter | Default | Meaning |
|---|---|---|
| `low_hz` | 0.5 | band-pass low cut-off |
| `high_hz` | 40.0 | band-pass high cut-off (clamped below Nyquist − 1 Hz) |
| `notch_hz` | null | optional line-noise notch (e.g. 50 or 60) |
| `notch_q` | 30.0 | notch quality factor (mapped to `notch_widths = f/Q`) |
| `target_sfreq` | 128.0 | resample target; `null` disables resampling |
| `window_seconds` | 4.0 | analysis window length |
| `overlap` | 0.5 | fractional overlap in `[0, 1)` |
| `detrend` | true | remove per-channel constant |
| `max_windows` | 512 | memory guard for long recordings |
| `bad_channel_detection` | true | heuristic flat/high-amplitude/low-correlation/outlier flags |
| `interpolate_bad_channels` | false | interpolate flagged channels (off by default) |
| `ica_enabled` | false | opt-in ICA; records justification in the report |

Pipeline order: select EEG → detrend → band-pass → notch → resample →
bad-channel detection (optional interpolation) → optional ICA → segmentation.

ICA is opt-in because it is only justified with sufficient channels, recording
length and a defined noise structure. `run_ica` fits Infomax ICA, detects
EOG/ECG components only when the corresponding channels exist, and returns a
structured report; any failure is reported rather than raised.

Segmentation covers the recording, appending a final window when the step does
not divide the length evenly. Windows shorter than 8 samples are rejected.

---

## 4. Features

`extract_window_features(x, sfreq)` expects `(n_channels, n_samples)` in
microvolts and returns finite floats.

Predictors:

* time domain: mean, std, rms, variance, skew, kurtosis, line length,
  zero-crossing rate, 5/25/50/75/95 percentiles (median and IQR across channels);
* Hjorth activity, mobility and complexity;
* Welch PSD absolute and relative power for delta (0.5–4), theta (4–8),
  alpha (8–13), beta (13–30), gamma (30–45, clamped below Nyquist);
* spectral entropy, 95% spectral edge and peak frequency;
* inter-channel correlation mean/max/min absolute off-diagonal.

Quality control (`qc_` prefix, excluded from predictors): flat-channel
fraction, high-amplitude fraction, non-finite fraction, median channel
RMS/PTP/std, max PTP, line-noise relative power.

`split_features` and `predictor_columns` separate the two groups.
`aggregate_features` aggregates windows to participant level by the median of
predictors and the maximum of QC fields, so poor-quality windows remain visible.

---

## 5. Models

### Classical

`LogisticRegression`, `RandomForestClassifier`, `ExtraTreesClassifier`,
`SVC(RBF)`, `GradientBoostingClassifier`, `HistGradientBoostingClassifier`.
Pipelines impute missing values and drop zero-variance features; linear/SVM
models are standardised. Selection uses training-only `RandomizedSearchCV`
with stratified CV and balanced accuracy; the best model is optionally
calibrated with sigmoid CV on training participants only.

### Deep (Keras 3 / TensorFlow CPU)

Input convention is `(n_timesteps, n_channels)`:

* `build_cnn` — Conv1D + BatchNorm + MaxPool blocks → global average pooling → dense.
* `build_lstm` — stacked LSTM → dense.
* `build_cnn_lstm` — Conv1D front-end → LSTM → dense; supports multichannel EEG
  sequence input.

Binary tasks use a sigmoid output and `binary_crossentropy`; multiclass tasks
use softmax and `sparse_categorical_crossentropy`. Training uses
participant-independent train/validation/holdout splits, class weights, early
stopping and LR reduction. The framework choice (TensorFlow CPU) is documented
in `requirements-eeg-engine.txt`; PyTorch was avoided because its Linux wheel
pulls CUDA runtime libraries even for CPU use.

**No claim is made that CNN-LSTM outperforms classical models.** Any such claim
must come from an actual head-to-head evaluation, which the training scripts
record in `metrics.json` / `model_comparison.json`.

---

## 6. Evaluation

`models/evaluate.py` provides:

* `participant_independent_split` — `GroupShuffleSplit` with a hard leakage
  assertion;
* `grouped_cross_validation` — `StratifiedGroupKFold` by participant;
* `compute_metrics` — accuracy, balanced accuracy, macro precision,
  macro recall/sensitivity, macro specificity, macro/weighted F1, confusion
  matrix, per-class metrics, ROC-AUC (binary or macro OVR), average precision,
  Brier score and expected calibration error;
* `specificity_per_class`, `assert_no_leakage`.

Holdout participants are never used for hyperparameter selection, calibration or
validation-participant choice. External validation is only meaningful when the
external participants, site, acquisition and labels are genuinely independent;
the repository's own external-validation script labels this explicitly.

---

## 7. Training scripts

```bash
# Classical from a feature table
python scripts/train_eeg_engine.py --mode classical \
  --features data/synthetic/dementia-3class_features.csv \
  --task dementia-3class --positive-class "Alzheimer's" --negative-class Healthy

# Deep CNN-LSTM from synthetic raw windows
python scripts/generate_synthetic_raw_windows.py --task pd-vs-healthy
python scripts/train_eeg_engine.py --mode deep \
  --raw-npz data/synthetic_raw/pd-vs-healthy_raw.npz \
  --task pd-vs-healthy --model-type cnn_lstm --epochs 15

# Frozen evaluation of a registered model
python scripts/evaluate_eeg_engine.py --model-id <id> --features <csv> \
  --positive-class "Alzheimer's" --dataset-id ds004504
```

Artifacts per model: `model.joblib` or `model.keras`, `feature_columns.json` /
`input_shape.json`, `classes.json`, `metrics.json`, `model_comparison.json`,
`holdout_predictions.csv`, `model_card.json`. All are registered in
`outputs/eeg_engine/registry.json`.

---

## 8. Inference and versioning

`ModelRegistry` is a JSON document with `model_id`, `version`, `task`,
`model_type`, `framework`, `classes`, artifact path, metrics, status
(`active`/`archived`), limitations and timestamp. Writes are atomic.
`Predictor` loads sklearn or Keras artifacts (cached), extracts/aggregates
features for classical models, transposes windows for deep models, and returns
a `PredictionResult` with the canonical payload.

---

## 9. Reproducibility

* Fixed split seed (`42`) and configurable generator seeds.
* Preprocessing parameters are recorded in the report and model card.
* Library versions are recorded in model cards by the existing scripts.
* Synthetic generation is seeded and manifests are written.
* Training/holdout splits are participant-level; no window crosses partitions.

---

## 10. Tests

```bash
python -m pytest -q
```

Unit tests cover loading formats, validation failures, filtering/resampling,
segmentation, bad-channel detection, feature math and QC separation, metric
math, leakage-safe splitting, grouped CV, classical selection, deep model
builders, a tiny deep training run, and the full FastAPI
upload → preprocess → predict → retrieve flow.

---

## 11. Limitations

* No real CHB-MIT / ds004584 / ds004504 recordings were analysed in this build;
  the bundled models are synthetic-only demonstrations.
* Synthetic class profiles are hand-authored assumptions, not fitted to patient
  EEG distributions.
* The engine is not a clinically validated medical device and has no
  regulatory approval.
* Acquisition harmonisation, artefact handling and calibration require expert
  review before any research claim.
* See `README.md`, `DATASET_AUDIT.md`, `IMPLEMENTATION_STATUS.md` and
  `TRAINING_RESULTS.md` for provenance and result caveats.
