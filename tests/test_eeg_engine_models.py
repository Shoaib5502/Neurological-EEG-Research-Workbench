"""Model evaluation and training tests."""

from __future__ import annotations

import numpy as np
import pytest

from backend.eeg_engine.models.classical_models import candidates, select_and_fit
from backend.eeg_engine.models.evaluate import (
    assert_no_leakage,
    compute_metrics,
    expected_calibration_error,
    grouped_cross_validation,
    participant_independent_split,
    specificity_per_class,
)


def test_participant_split_has_no_leakage():
    groups = np.repeat([f"s{i}" for i in range(20)], 3)
    train_idx, test_idx = participant_independent_split(groups, test_size=0.25, seed=42)
    assert not (set(groups[train_idx]) & set(groups[test_idx]))
    with pytest.raises(AssertionError):
        assert_no_leakage(["a", "b"], ["b", "c"])


def test_compute_metrics_binary():
    y_true = np.array(["A", "A", "B", "B"])
    y_pred = np.array(["A", "B", "B", "B"])
    proba = np.array([[0.8, 0.2], [0.6, 0.4], [0.3, 0.7], [0.1, 0.9]])
    metrics = compute_metrics(y_true, y_pred, proba, labels=["A", "B"])
    assert metrics["accuracy"] == pytest.approx(0.75)
    assert metrics["macro_f1"] > 0
    assert "roc_auc" in metrics
    assert "confusion_matrix" in metrics
    assert set(metrics["per_class"]) == {"A", "B"}


def test_compute_metrics_multiclass_and_ece():
    y_true = np.array(["A", "B", "C", "A"])
    y_pred = np.array(["A", "B", "C", "C"])
    proba = np.array(
        [[0.7, 0.2, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8], [0.3, 0.3, 0.4]]
    )
    metrics = compute_metrics(y_true, y_pred, proba, labels=["A", "B", "C"])
    assert "roc_auc_ovr_macro" in metrics
    assert "expected_calibration_error" in metrics
    assert expected_calibration_error(y_true, proba) >= 0


def test_specificity_per_class():
    # rows = true, cols = predicted; class 0: TP=5, FN=1, FP=0, TN=4
    cm = np.array([[5, 1], [0, 4]])
    spec = specificity_per_class(cm)
    assert spec[0] == pytest.approx(1.0)
    assert spec[1] == pytest.approx(5 / 6)


def test_grouped_cross_validation_runs():
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression

    rng = np.random.default_rng(0)
    X = rng.normal(size=(60, 4))
    y = np.array([0] * 30 + [1] * 30)
    groups = np.repeat([f"s{i}" for i in range(12)], 5)
    estimator = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
    summary = grouped_cross_validation(estimator, X, y, groups, n_splits=3)
    assert summary["n_splits"] == 3
    assert 0.0 <= summary["mean"] <= 1.0


def test_classical_candidates_and_selection():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(40, 5))
    y = np.array(["Healthy"] * 20 + ["Parkinson's"] * 20)
    assert len(candidates()) >= 5
    result = select_and_fit(X, y, search_iterations=1, n_splits=3, calibrate=False)
    assert result["model"] is not None
    assert result["name"] in candidates()
    assert result["comparison"]


def test_deep_model_builders():
    pytest.importorskip("tensorflow")
    from backend.eeg_engine.models.cnn import build_cnn
    from backend.eeg_engine.models.cnn_lstm import build_cnn_lstm
    from backend.eeg_engine.models.lstm import build_lstm

    shape = (128, 8)
    for builder in (build_cnn, build_lstm, build_cnn_lstm):
        model = builder(shape, n_classes=2)
        assert model.output_shape == (None, 1)
        model_multi = builder(shape, n_classes=3)
        assert model_multi.output_shape == (None, 3)


def test_train_deep_task_tiny(tmp_path):
    pytest.importorskip("tensorflow")
    from backend.eeg_engine.models.train import train_deep_task

    rng = np.random.default_rng(2)
    n_participants = 8
    windows, labels, groups = [], [], []
    for i in range(n_participants):
        label = "Healthy" if i < n_participants // 2 else "Parkinson's"
        for _ in range(2):
            windows.append(rng.normal(0, 1, (4, 64)).astype(np.float32))
            labels.append(label)
            groups.append(f"s{i}")
    result = train_deep_task(
        np.stack(windows),
        labels,
        groups,
        task="tiny-test",
        model_type="cnn_lstm",
        epochs=1,
        batch_size=4,
        output_dir=tmp_path,
        register=False,
        verbose=0,
    )
    assert result["metrics"]["holdout_participants"] >= 1
    assert (tmp_path / "model.keras").exists()
    assert "confusion_matrix" in result["metrics"]
