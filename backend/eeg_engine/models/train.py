"""Training orchestration for classical and deep research models.

All training is participant-independent: windows from one participant are
aggregated (classical) or kept together (deep) so they cannot cross the
train/test boundary. Every saved model is registered in the model registry and
carries a model card with explicit limitations.

These trainers are research tools. They do not establish clinical performance.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from ..config import METADATA_COLUMNS, STANDARD_LIMITATIONS
from ..features.extractor import is_qc_feature
from ..inference.model_registry import ModelRecord, ModelRegistry
from . import classical_models
from .deep_data import class_weights, encode_labels, validation_split, windows_to_sequences
from .evaluate import (
    assert_no_leakage,
    compute_metrics,
    participant_independent_split,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "outputs" / "eeg_engine" / "models"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_model_id(task: str, model_type: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    safe_task = task.replace("/", "-").replace(" ", "_")
    return f"{safe_task}-{model_type}-{stamp}"


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str))


# ---------------------------------------------------------------------------
# Classical models
# ---------------------------------------------------------------------------
def train_classical_task(
    frame: pd.DataFrame,
    task: str,
    positive_class,
    negative_class: Optional[str] = None,
    dataset_id: Optional[str] = None,
    test_size: float = 0.25,
    seed: int = 42,
    search_iterations: int = 15,
    output_dir: Optional[str | Path] = None,
    register: bool = True,
    model_id: Optional[str] = None,
    version: str = "1.0.0",
    notes: str = "",
    include_qc_flagged: bool = False,
) -> Dict:
    """Train a classical model from a window-level feature table.

    ``frame`` must contain ``subject_id`` and ``label`` columns. Windows are
    aggregated to participant level (median) before splitting. ``positive_class``
    may be a single class (binary task, with ``negative_class``) or a list of
    two or more classes (multiclass task).
    """
    if "subject_id" not in frame.columns or "label" not in frame.columns:
        raise ValueError("Feature table must contain 'subject_id' and 'label'")
    if isinstance(positive_class, str):
        selected_classes = [positive_class]
        if negative_class:
            selected_classes.append(negative_class)
    else:
        selected_classes = list(positive_class)
    if len(selected_classes) < 2:
        raise ValueError("Provide at least two classes (positive_class + negative_class, or a list)")

    data = frame.copy()
    if dataset_id is not None:
        if "dataset_id" not in data:
            raise ValueError("dataset_id filter requested but column is absent")
        data = data[data["dataset_id"].astype(str) == str(dataset_id)]
    data = data[data["label"].isin(selected_classes)].copy()
    if data.empty:
        raise ValueError(f"No rows for task {task} (classes: {selected_classes})")
    if data["subject_id"].isna().any():
        raise ValueError("subject_id is required for participant-independent splitting")
    conflicts = data.groupby("subject_id")["label"].nunique()
    if (conflicts > 1).any():
        raise ValueError("A participant has conflicting labels; refusing to train")

    if "qc_flag" in data and not include_qc_flagged:
        flagged = int(data["qc_flag"].fillna(False).astype(bool).sum())
        data = data[~data["qc_flag"].fillna(False).astype(bool)].copy()
        if flagged:
            print(f"[classical] excluded {flagged} QC-flagged windows")

    feature_cols = [
        c
        for c in data.columns
        if c not in METADATA_COLUMNS
        and not is_qc_feature(c)
        and pd.api.types.is_numeric_dtype(data[c])
    ]
    if len(feature_cols) < 3:
        raise ValueError(f"Need at least 3 predictor features; found {len(feature_cols)}")

    aggregate = data.groupby(["subject_id", "label"], as_index=False)[feature_cols].median()
    counts = aggregate["label"].value_counts().to_dict()
    if len(counts) < 2 or min(counts.values()) < 6:
        raise ValueError(f"Insufficient participants per class: {counts}; need >=6 each")

    X = aggregate[feature_cols].replace([np.inf, -np.inf], np.nan)
    y = aggregate["label"].astype(str)
    groups = aggregate["subject_id"].astype(str)
    train_idx, test_idx = participant_independent_split(groups, test_size=test_size, seed=seed)
    assert_no_leakage(groups.iloc[train_idx], groups.iloc[test_idx])

    selection = classical_models.select_and_fit(
        X.iloc[train_idx],
        y.iloc[train_idx],
        seed=seed,
        search_iterations=search_iterations,
        n_splits=min(5, int(y.iloc[train_idx].value_counts().min())),
        calibrate=True,
    )
    model = selection["model"]
    proba = model.predict_proba(X.iloc[test_idx])
    pred = model.predict(X.iloc[test_idx])
    classes = [str(c) for c in model.classes_]
    metrics = compute_metrics(y.iloc[test_idx].values, pred, proba, labels=classes)
    metrics.update(
        {
            "task": task,
            "data_type": "real_eeg_features" if dataset_id not in (None, "SYNTHETIC_REFERENCE_INFORMED") else "synthetic_features",
            "train_participants": int(len(train_idx)),
            "holdout_participants": int(len(test_idx)),
            "participant_counts": {k: int(v) for k, v in counts.items()},
            "selected_model": selection["name"],
            "selection": "training-only stratified CV balanced accuracy",
            "calibration": selection["calibration"],
            "split_unit": "participant",
            "warning": "Research-only metrics; not clinical performance.",
        }
    )

    model_id = model_id or _default_model_id(task, "classical")
    out_dir = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR / model_id
    out_dir.mkdir(parents=True, exist_ok=True)

    import joblib

    joblib.dump(model, out_dir / "model.joblib")
    _write_json(out_dir / "feature_columns.json", feature_cols)
    _write_json(out_dir / "classes.json", classes)
    _write_json(out_dir / "metrics.json", metrics)
    _write_json(out_dir / "model_comparison.json", selection["comparison"])
    holdout = pd.DataFrame(
        {
            "subject_id": aggregate.iloc[test_idx]["subject_id"].values,
            "true_label": y.iloc[test_idx].values,
            "predicted_label": pred,
        }
    )
    for col, cls in enumerate(classes):
        holdout[f"score_{cls}"] = proba[:, col]
    holdout.to_csv(out_dir / "holdout_predictions.csv", index=False)

    card = {
        "model_id": model_id,
        "version": version,
        "task": task,
        "model_type": "classical",
        "selected_model": selection["name"],
        "classes": classes,
        "features": feature_cols,
        "intended_use": "reproducible EEG research only",
        "prohibited_use": "clinical diagnosis, screening, treatment, triage or emergency decisions",
        "limitations": list(STANDARD_LIMITATIONS),
        "preprocess_note": "Features must be produced by the documented preprocessing pipeline.",
    }
    _write_json(out_dir / "model_card.json", card)

    record = None
    if register:
        registry = ModelRegistry()
        record = registry.register(
            ModelRecord(
                model_id=model_id,
                version=version,
                task=task,
                model_type="classical",
                framework="sklearn",
                classes=classes,
                feature_columns=feature_cols,
                artifact_path=f"models/{model_id}/model.joblib",
                created_at=_utc_now(),
                status="active",
                metrics=metrics,
                limitations=list(STANDARD_LIMITATIONS),
                notes=notes,
            )
        )

    return {
        "model_id": model_id,
        "version": version,
        "model": model,
        "model_name": selection["name"],
        "metrics": metrics,
        "comparison": selection["comparison"],
        "output_dir": str(out_dir),
        "record": record.to_dict() if record else None,
    }


# ---------------------------------------------------------------------------
# Deep models
# ---------------------------------------------------------------------------
def train_deep_task(
    windows,
    labels: Sequence,
    groups: Sequence,
    task: str,
    model_type: str = "cnn_lstm",
    class_order: Optional[Sequence[str]] = None,
    test_size: float = 0.25,
    seed: int = 42,
    epochs: int = 25,
    batch_size: int = 16,
    learning_rate: float = 1e-3,
    output_dir: Optional[str | Path] = None,
    register: bool = True,
    model_id: Optional[str] = None,
    version: str = "1.0.0",
    notes: str = "",
    verbose: int = 0,
) -> Dict:
    """Train a CNN, LSTM or CNN-LSTM on raw multichannel EEG windows.

    ``windows`` is ``(n_windows, n_channels, n_samples)``; ``groups`` identifies
    the participant for each window and is used for participant-independent
    splitting.
    """
    if model_type not in ("cnn", "lstm", "cnn_lstm"):
        raise ValueError("model_type must be one of: cnn, lstm, cnn_lstm")

    sequences = windows_to_sequences(windows)
    labels = np.asarray(labels).astype(str)
    groups = np.asarray(groups).astype(str)
    y, class_order = encode_labels(labels, class_order)
    n_classes = len(class_order)

    if len(np.unique(groups)) < 3:
        raise ValueError("Need at least 3 participants for deep-learning evaluation")
    train_idx, test_idx = participant_independent_split(groups, test_size=test_size, seed=seed)
    assert_no_leakage(groups[train_idx], groups[test_idx])
    # Choose a participant-independent validation split that contains every
    # class. The holdout test participants are never used for validation.
    fit_idx, val_idx = train_idx, None
    for fraction in (0.2, 0.3, 0.4):
        rel_train, rel_valid = validation_split(groups[train_idx], test_size=fraction, seed=seed)
        candidate_fit = train_idx[np.asarray(rel_train)]
        candidate_val = train_idx[np.asarray(rel_valid)]
        if (
            len(np.unique(y[candidate_fit])) == n_classes
            and len(np.unique(y[candidate_val])) == n_classes
        ):
            fit_idx, val_idx = candidate_fit, candidate_val
            break

    input_shape = (int(sequences.shape[1]), int(sequences.shape[2]))
    if model_type == "cnn":
        from .cnn import build_cnn

        model = build_cnn(input_shape, n_classes, learning_rate=learning_rate)
    elif model_type == "lstm":
        from .lstm import build_lstm

        model = build_lstm(input_shape, n_classes, learning_rate=learning_rate)
    else:
        from .cnn_lstm import build_cnn_lstm

        model = build_cnn_lstm(input_shape, n_classes, learning_rate=learning_rate)

    weights = class_weights(y[fit_idx])
    from tensorflow import keras

    monitor = "val_loss" if val_idx is not None else "loss"
    callbacks = [
        keras.callbacks.EarlyStopping(
            monitor=monitor, patience=5, restore_best_weights=True, verbose=verbose
        ),
        keras.callbacks.ReduceLROnPlateau(
            monitor=monitor, factor=0.5, patience=3, min_lr=1e-6, verbose=verbose
        ),
    ]
    validation_data = (sequences[val_idx], y[val_idx]) if val_idx is not None else None
    history = model.fit(
        sequences[fit_idx],
        y[fit_idx],
        validation_data=validation_data,
        epochs=int(epochs),
        batch_size=int(batch_size),
        class_weight=weights,
        callbacks=callbacks,
        verbose=verbose,
    )

    proba = np.asarray(model.predict(sequences[test_idx], verbose=0), dtype=float)
    if proba.ndim == 1:
        proba = proba.reshape(-1, 1)
    if proba.shape[1] == 1:
        proba = np.hstack([1.0 - proba, proba])
    y_pred = np.array([class_order[int(index)] for index in proba.argmax(axis=1)])
    metrics = compute_metrics(labels[test_idx], y_pred, proba, labels=class_order)
    metrics.update(
        {
            "task": task,
            "model_type": model_type,
            "framework": "keras",
            "train_participants": int(len(np.unique(groups[fit_idx]))),
            "validation_participants": int(len(np.unique(groups[val_idx]))) if val_idx is not None else 0,
            "holdout_participants": int(len(np.unique(groups[test_idx]))),
            "holdout_windows": int(len(test_idx)),
            "class_order": class_order,
            "epochs_requested": int(epochs),
            "epochs_ran": int(len(history.history.get("loss", []))),
            "split_unit": "participant",
            "warning": "Research-only metrics; not clinical performance.",
        }
    )

    model_id = model_id or _default_model_id(task, model_type)
    out_dir = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR / model_id
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save(out_dir / "model.keras")
    _write_json(out_dir / "classes.json", list(class_order))
    _write_json(out_dir / "metrics.json", metrics)
    _write_json(out_dir / "input_shape.json", list(input_shape))
    _write_json(
        out_dir / "training_history.json",
        {key: [float(v) for v in values] for key, values in history.history.items()},
    )

    card = {
        "model_id": model_id,
        "version": version,
        "task": task,
        "model_type": model_type,
        "framework": "keras",
        "classes": list(class_order),
        "input_shape": list(input_shape),
        "intended_use": "reproducible EEG research only",
        "prohibited_use": "clinical diagnosis, screening, treatment, triage or emergency decisions",
        "limitations": list(STANDARD_LIMITATIONS),
        "preprocess_note": "Raw windows must come from the documented preprocessing pipeline.",
    }
    _write_json(out_dir / "model_card.json", card)

    record = None
    if register:
        registry = ModelRegistry()
        record = registry.register(
            ModelRecord(
                model_id=model_id,
                version=version,
                task=task,
                model_type="deep",
                framework="keras",
                classes=list(class_order),
                input_shape=list(input_shape),
                artifact_path=f"models/{model_id}/model.keras",
                created_at=_utc_now(),
                status="active",
                metrics=metrics,
                limitations=list(STANDARD_LIMITATIONS),
                notes=notes,
            )
        )

    return {
        "model_id": model_id,
        "version": version,
        "model": model,
        "metrics": metrics,
        "output_dir": str(out_dir),
        "record": record.to_dict() if record else None,
    }
