"""Prediction from registered models.

Supports two families:

* **classical** (scikit-learn): features are extracted per window, aggregated to
  a recording-level vector (median across windows) and scored.
* **deep** (Keras): raw multichannel windows are transposed to
  ``(n_windows, n_timesteps, n_channels)`` and scored directly; window
  probabilities are averaged to a recording-level score.

Every prediction is labelled research-only, carries a review status and the
model's limitations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from ..config import STANDARD_LIMITATIONS
from ..features.extractor import extract_window_features, is_qc_feature
from .model_registry import ModelRecord, ModelRegistry
from ..storage import Store, new_prediction_id

DEFAULT_REVIEW_STATUS = "pending_research_review"


@dataclass
class PredictionResult:
    prediction_id: str
    recording_id: str
    predicted_class: str
    class_scores: Dict[str, float]
    model_id: str
    model_version: str
    model_type: str
    timestamp: str
    review_status: str
    limitations: List[str]
    research_only: bool = True
    per_window: List[Dict] = field(default_factory=list)
    qc: Dict = field(default_factory=dict)
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "prediction_id": self.prediction_id,
            "recording_id": self.recording_id,
            "predicted_class": self.predicted_class,
            "class_scores": {k: float(v) for k, v in self.class_scores.items()},
            "model_id": self.model_id,
            "model_version": self.model_version,
            "model_type": self.model_type,
            "timestamp": self.timestamp,
            "review_status": self.review_status,
            "limitations": list(self.limitations),
            "research_only": bool(self.research_only),
            "per_window": list(self.per_window),
            "qc": self.qc,
            "notes": self.notes,
        }


class Predictor:
    """Load registered models and produce research-only predictions."""

    def __init__(self, registry: Optional[ModelRegistry] = None, store: Optional[Store] = None):
        self.registry = registry or ModelRegistry()
        self.store = store or Store()
        self._model_cache: Dict[str, object] = {}

    # -- model access --------------------------------------------------------
    def list_models(self, task: Optional[str] = None, status: Optional[str] = "active") -> List[dict]:
        return [record.to_dict() for record in self.registry.list_models(task=task, status=status)]

    def describe_model(self, model_id: str) -> dict:
        return self.registry.get(model_id).to_dict()

    def _load_artifact(self, record: ModelRecord):
        key = f"{record.model_id}:{record.version}"
        if key in self._model_cache:
            return self._model_cache[key]
        artifact = self.registry.resolve_artifact(record)
        if not artifact.exists():
            raise FileNotFoundError(f"Model artifact not found: {artifact}")
        if record.framework == "sklearn":
            import joblib

            model = joblib.load(artifact)
        elif record.framework == "keras":
            from tensorflow import keras

            model = keras.models.load_model(artifact)
        else:
            raise ValueError(f"Unsupported framework: {record.framework}")
        self._model_cache[key] = model
        return model

    # -- prediction ----------------------------------------------------------
    def predict_features(self, model_id: str, features) -> PredictionResult:
        """Predict from a feature table (classical models only)."""
        import pandas as pd

        record = self.registry.get(model_id)
        model = self._load_artifact(record)
        frame = self._coerce_feature_frame(features)
        columns = record.feature_columns or []
        missing = [c for c in columns if c not in frame.columns]
        if missing:
            raise ValueError(f"Missing model feature columns: {missing}")
        X = frame[columns]
        proba = self._predict_proba(model, record, X.values)
        scores = self._scores_from_proba(record, proba)[0]
        predicted = self._argmax_class(record, scores)
        return self._build_result(record, scores, predicted, per_window=[])

    def predict_windows(self, model_id: str, windows, sfreq: float, recording_id: str = "unknown") -> PredictionResult:
        """Predict from raw multichannel windows ``(n_windows, n_channels, n_samples)``."""
        windows = np.asarray(windows)
        if windows.ndim == 2:
            windows = windows[None, ...]
        if windows.ndim != 3:
            raise ValueError(f"windows must be (n_windows, n_channels, n_samples); got {windows.shape}")
        record = self.registry.get(model_id)
        model = self._load_artifact(record)

        if record.framework == "keras":
            sequences = np.transpose(windows, (0, 2, 1)).astype("float32")
            expected_shape = record.input_shape
            if expected_shape and list(sequences.shape[1:]) != list(expected_shape):
                raise ValueError(
                    f"Model {model_id} expects input shape {expected_shape}; got {list(sequences.shape[1:])}"
                )
            proba = self._predict_proba(model, record, sequences)
            window_scores = self._scores_from_proba(record, proba)
            mean_scores = {cls: float(np.mean([s[cls] for s in window_scores])) for cls in record.classes}
            predicted = self._argmax_class(record, mean_scores)
            per_window = [
                {"window_index": i, "scores": {k: float(v) for k, v in scores.items()}}
                for i, scores in enumerate(window_scores)
            ]
            return self._build_result(record, mean_scores, predicted, per_window=per_window)

        # Classical model: extract window features, aggregate, then predict.
        rows = []
        for window in windows:
            feats = extract_window_features(window, sfreq)
            rows.append({k: v for k, v in feats.items() if not is_qc_feature(k)})
        frame = self._aggregate_rows(rows)
        columns = record.feature_columns or []
        missing = [c for c in columns if c not in frame.columns]
        if missing:
            raise ValueError(f"Missing model feature columns: {missing}")
        proba = self._predict_proba(model, record, frame[columns].values)
        scores = self._scores_from_proba(record, proba)[0]
        predicted = self._argmax_class(record, scores)
        # Classical scores are recording-level (median-aggregated windows), so
        # no per-window probabilities are reported.
        return self._build_result(record, scores, predicted, per_window=[])

    def predict_recording(self, model_id: str, recording_id: str, save: bool = True) -> PredictionResult:
        windows, sfreq, _meta = self.store.load_windows(recording_id)
        result = self.predict_windows(model_id, windows, sfreq, recording_id=recording_id)
        result.recording_id = recording_id
        if save:
            self.store.save_prediction(result.prediction_id, result.to_dict())
        return result

    # -- helpers -------------------------------------------------------------
    def _predict_proba(self, model, record: ModelRecord, X) -> np.ndarray:
        if record.framework == "sklearn":
            if not hasattr(model, "predict_proba"):
                raise ValueError(f"Model {record.model_id} has no predict_proba")
            return np.asarray(model.predict_proba(X), dtype=float)
        # Keras
        proba = model.predict(X, verbose=0)
        proba = np.asarray(proba, dtype=float)
        if proba.ndim == 1:
            proba = proba.reshape(-1, 1)
        if proba.shape[1] == 1:
            proba = np.hstack([1.0 - proba, proba])
        return proba

    def _scores_from_proba(self, record: ModelRecord, proba: np.ndarray) -> List[Dict[str, float]]:
        classes = list(record.classes)
        if proba.shape[1] != len(classes):
            raise ValueError(
                f"Model {record.model_id} returned {proba.shape[1]} scores for {len(classes)} classes"
            )
        return [
            {cls: float(proba[row, col]) for col, cls in enumerate(classes)}
            for row in range(proba.shape[0])
        ]

    @staticmethod
    def _argmax_class(record: ModelRecord, scores: Dict[str, float]) -> str:
        return max(scores, key=lambda cls: scores[cls])

    def _build_result(
        self,
        record: ModelRecord,
        scores: Dict[str, float],
        predicted: str,
        per_window: List[Dict],
    ) -> PredictionResult:
        return PredictionResult(
            prediction_id=new_prediction_id(),
            recording_id="unknown",
            predicted_class=predicted,
            class_scores=scores,
            model_id=record.model_id,
            model_version=record.version,
            model_type=record.model_type,
            timestamp=datetime.now(timezone.utc).isoformat(),
            review_status=DEFAULT_REVIEW_STATUS,
            limitations=list(record.limitations) or list(STANDARD_LIMITATIONS),
            research_only=bool(record.research_only),
            per_window=per_window,
            qc={},
            notes=record.notes,
        )

    @staticmethod
    def _coerce_feature_frame(features):
        import pandas as pd

        if isinstance(features, pd.DataFrame):
            return features.copy()
        if isinstance(features, dict):
            return pd.DataFrame([features])
        if isinstance(features, list):
            return pd.DataFrame(features)
        raise TypeError(f"Unsupported features type: {type(features)}")

    @staticmethod
    def _aggregate_rows(rows: List[Dict]) -> "object":
        import pandas as pd

        frame = pd.DataFrame(rows)
        numeric = [c for c in frame.columns if pd.api.types.is_numeric_dtype(frame[c])]
        return frame[numeric].median().to_frame().T
