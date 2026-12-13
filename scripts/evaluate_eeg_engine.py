"""Evaluate a registered EEG engine model on a feature table or raw windows.

The model is frozen: it is never refitted. Splitting/evaluation is
participant-independent. This is the tool for external/dataset validation and
for re-checking a registered model; it never establishes clinical performance.

Examples
--------
::

    python scripts/evaluate_eeg_engine.py --model-id <id> --features data/processed/eeg_features.csv \
        --positive-class "Alzheimer's" --dataset-id ds004504
    python scripts/evaluate_eeg_engine.py --model-id <id> --raw-npz data/synthetic_raw/pd-vs-healthy_raw.npz
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.eeg_engine.config import METADATA_COLUMNS  # noqa: E402
from backend.eeg_engine.features.extractor import is_qc_feature  # noqa: E402
from backend.eeg_engine.inference.model_registry import ModelRegistry  # noqa: E402
from backend.eeg_engine.models.deep_data import windows_to_sequences  # noqa: E402
from backend.eeg_engine.models.evaluate import compute_metrics, participant_independent_split  # noqa: E402


def _load_model(record):
    import joblib
    from pathlib import Path

    artifact = Path(record.artifact_path)
    if not artifact.is_absolute():
        artifact = Path(__file__).resolve().parents[1] / "outputs" / "eeg_engine" / artifact
    if record.framework == "sklearn":
        return joblib.load(artifact)
    from tensorflow import keras

    return keras.models.load_model(artifact)


def evaluate_features(record, frame, positive_class, dataset_id=None):
    data = frame.copy()
    if dataset_id is not None and "dataset_id" in data:
        data = data[data["dataset_id"].astype(str) == str(dataset_id)]
    classes = list(record.classes)
    data = data[data["label"].isin(classes)]
    if "subject_id" not in data:
        raise SystemExit("Feature table must include subject_id")
    feature_cols = [c for c in record.feature_columns if c in data.columns]
    missing = [c for c in record.feature_columns if c not in data.columns]
    if missing:
        raise SystemExit(f"Missing model features: {missing}")
    aggregate = data.groupby(["subject_id", "label"], as_index=False)[feature_cols].median()
    X = aggregate[feature_cols].replace([np.inf, -np.inf], np.nan)
    y = aggregate["label"].astype(str)
    groups = aggregate["subject_id"].astype(str)
    train_idx, test_idx = participant_independent_split(groups, test_size=0.25, random_state=42)
    model = _load_model(record)
    proba = model.predict_proba(X.iloc[test_idx])
    pred = model.predict(X.iloc[test_idx])
    return compute_metrics(y.iloc[test_idx].values, pred, proba, labels=classes)


def evaluate_windows(record, npz_path):
    data = np.load(npz_path, allow_pickle=False)
    windows = data["windows"]
    labels = data["labels"].astype(str)
    groups = data["subject_ids"].astype(str)
    model = _load_model(record)
    sequences = windows_to_sequences(windows)
    train_idx, test_idx = participant_independent_split(groups, test_size=0.25, random_state=42)
    proba = np.asarray(model.predict(sequences[test_idx], verbose=0), dtype=float)
    if proba.ndim == 1:
        proba = proba.reshape(-1, 1)
    if proba.shape[1] == 1:
        proba = np.hstack([1.0 - proba, proba])
    pred = np.array([record.classes[int(i)] for i in proba.argmax(axis=1)])
    return compute_metrics(labels[test_idx], pred, proba, labels=record.classes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--features")
    parser.add_argument("--raw-npz")
    parser.add_argument("--positive-class", default=None)
    parser.add_argument("--dataset-id", default=None)
    parser.add_argument("--output", default="outputs/eeg_engine/evaluation.json")
    args = parser.parse_args()
    if not args.features and not args.raw_npz:
        raise SystemExit("Provide --features or --raw-npz")

    record = ModelRegistry().get(args.model_id)
    if args.features:
        if not args.positive_class:
            raise SystemExit("--positive-class is required with --features")
        metrics = evaluate_features(record, pd.read_csv(args.features), args.positive_class, args.dataset_id)
    else:
        metrics = evaluate_windows(record, args.raw_npz)
    metrics["model_id"] = record.model_id
    metrics["model_version"] = record.version
    metrics["warning"] = "Research-only evaluation; not clinical performance."
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2, default=str))
    print(json.dumps(metrics, indent=2, default=str))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
