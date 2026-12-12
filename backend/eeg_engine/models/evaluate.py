"""Evaluation utilities.

Key guarantees:
* splitting is participant-independent (all windows from one participant stay
  in one partition),
* cross-validation is grouped by participant,
* the full metric suite is reported (accuracy, balanced accuracy, precision,
  recall/sensitivity, specificity, macro F1, confusion matrix, ROC-AUC,
  average precision, Brier score and calibration),
* metrics are labelled as research-only.

Nothing here fits a model on the holdout set.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold


def participant_independent_split(
    groups: Sequence,
    test_size: float = 0.25,
    seed: int = 42,
):
    """Split indices so no participant/group appears in both partitions.

    Returns
    -------
    (train_indices, test_indices)
    """
    groups = np.asarray(groups)
    if groups.ndim != 1:
        raise ValueError("groups must be a 1-D sequence")
    if len(np.unique(groups)) < 2:
        raise ValueError("Need at least two distinct participants to split")
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(splitter.split(np.zeros(len(groups)), groups=groups))
    # Defensive check: no group may cross partitions.
    if set(groups[train_idx]) & set(groups[test_idx]):
        raise RuntimeError("Participant leakage detected in split")
    return train_idx, test_idx


def grouped_cross_validation(estimator, X, y, groups, n_splits: int = 5, scoring: str = "balanced_accuracy", seed: int = 42) -> Dict[str, float]:
    """Grouped (participant-level) cross-validation.

    Returns a summary dict with mean/std/min/max. ``n_splits`` is capped by the
    number of distinct training groups.
    """
    X = np.asarray(X)
    y = np.asarray(y)
    groups = np.asarray(groups)
    n_groups = len(np.unique(groups))
    n_splits = int(max(2, min(n_splits, n_groups)))
    cv = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    scores: List[float] = []
    for train_idx, valid_idx in cv.split(X, y, groups):
        estimator.fit(X[train_idx], y[train_idx])
        pred = estimator.predict(X[valid_idx])
        if scoring == "balanced_accuracy":
            scores.append(float(balanced_accuracy_score(y[valid_idx], pred)))
        elif scoring == "accuracy":
            scores.append(float(accuracy_score(y[valid_idx], pred)))
        elif scoring == "f1_macro":
            scores.append(float(f1_score(y[valid_idx], pred, average="macro", zero_division=0)))
        elif scoring == "roc_auc":
            if len(np.unique(y[train_idx])) < 2:
                continue
            proba = (
                estimator.predict_proba(X[valid_idx])[:, 1]
                if hasattr(estimator, "predict_proba")
                else None
            )
            if proba is None:
                continue
            scores.append(float(roc_auc_score((y[valid_idx] == np.unique(y)[1]).astype(int), proba)))
        else:
            raise ValueError(f"Unsupported scoring: {scoring}")
    scores_arr = np.asarray(scores, dtype=float)
    return {
        "n_splits": int(len(scores_arr)),
        "mean": float(scores_arr.mean()) if scores_arr.size else float("nan"),
        "std": float(scores_arr.std()) if scores_arr.size else float("nan"),
        "min": float(scores_arr.min()) if scores_arr.size else float("nan"),
        "max": float(scores_arr.max()) if scores_arr.size else float("nan"),
        "scores": [float(s) for s in scores_arr],
    }


def specificity_per_class(cm: np.ndarray) -> List[float]:
    """Per-class specificity from a confusion matrix (rows=true, cols=pred)."""
    cm = np.asarray(cm, dtype=float)
    specificity = []
    for i in range(cm.shape[0]):
        tn = cm.sum() - cm[i, :].sum() - cm[:, i].sum() + cm[i, i]
        fp = cm[:, i].sum() - cm[i, i]
        denom = tn + fp
        specificity.append(float(tn / denom) if denom > 0 else 0.0)
    return specificity


def expected_calibration_error(y_true, y_proba, n_bins: int = 10) -> float:
    """Multi-class expected calibration error using predicted confidence."""
    y_true = np.asarray(y_true)
    y_proba = np.asarray(y_proba, dtype=float)
    confidences = y_proba.max(axis=1)
    predictions = y_proba.argmax(axis=1)
    correct = (predictions == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    total = len(y_true)
    for lower, upper in zip(bins[:-1], bins[1:]):
        if upper == bins[-1]:
            mask = (confidences >= lower) & (confidences <= upper)
        else:
            mask = (confidences >= lower) & (confidences < upper)
        count = int(mask.sum())
        if count == 0:
            continue
        ece += (count / total) * abs(float(correct[mask].mean()) - float(confidences[mask].mean()))
    return float(ece)


def compute_metrics(
    y_true,
    y_pred,
    y_proba=None,
    labels: Optional[Sequence] = None,
) -> Dict:
    """Compute the full research metric suite.

    Parameters
    ----------
    y_true, y_pred:
        True and predicted labels.
    y_proba:
        Optional predicted probabilities aligned with ``labels`` order.
    labels:
        Explicit class order. Defaults to sorted unique labels.
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    labels = list(labels) if labels is not None else sorted(np.unique(np.concatenate([y_true, y_pred])).tolist())
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    spec = specificity_per_class(cm)
    per_class = {}
    for i, label in enumerate(labels):
        per_class[str(label)] = {
            "sensitivity_recall": float(recall_score((y_true == label).astype(int), (y_pred == label).astype(int), zero_division=0)),
            "specificity": float(spec[i]),
            "precision": float(precision_score((y_true == label).astype(int), (y_pred == label).astype(int), zero_division=0)),
            "support": int((y_true == label).sum()),
        }

    metrics: Dict = {
        "n_samples": int(len(y_true)),
        "labels": [str(x) for x in labels],
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_precision": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_recall_sensitivity": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "macro_specificity": float(np.mean(spec)) if spec else 0.0,
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "confusion_matrix": cm.tolist(),
        "per_class": per_class,
        "research_only": True,
    }

    if y_proba is not None:
        y_proba = np.asarray(y_proba, dtype=float)
        if len(labels) == 2:
            positive = labels[1]
            y_bin = (y_true == positive).astype(int)
            if y_proba.ndim == 2 and y_proba.shape[1] >= 2:
                score = y_proba[:, 1]
                metrics["roc_auc"] = float(roc_auc_score(y_bin, score)) if len(np.unique(y_bin)) == 2 else None
                metrics["average_precision"] = float(average_precision_score(y_bin, score)) if len(np.unique(y_bin)) == 2 else None
                metrics["brier_score"] = float(brier_score_loss(y_bin, score))
        else:
            if y_proba.ndim == 2 and y_proba.shape[1] == len(labels) and len(np.unique(y_true)) == len(labels):
                metrics["roc_auc_ovr_macro"] = float(
                    roc_auc_score(y_true, y_proba, labels=labels, multi_class="ovr", average="macro")
                )
            metrics["expected_calibration_error"] = expected_calibration_error(y_true, y_proba)
    return metrics


def assert_no_leakage(groups_train: Sequence, groups_test: Sequence) -> None:
    """Raise if any participant appears in both partitions."""
    overlap = set(np.asarray(groups_train).tolist()) & set(np.asarray(groups_test).tolist())
    if overlap:
        raise AssertionError(f"Participant leakage across partitions: {sorted(overlap)[:10]}")
