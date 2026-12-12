"""Feature extraction tests: keys, QC separation, aggregation."""

from __future__ import annotations

import numpy as np

from backend.eeg_engine.features.extractor import (
    aggregate_features,
    extract_window_features,
    is_qc_feature,
    predictor_columns,
    split_features,
)


def _window(seed=0):
    rng = np.random.default_rng(seed)
    n = 512
    t = np.arange(n) / 128.0
    return np.vstack(
        [
            25 * np.sin(2 * np.pi * 10 * t) + rng.normal(0, 3, n),
            15 * np.sin(2 * np.pi * 6 * t) + rng.normal(0, 3, n),
        ]
    )


def test_feature_keys_and_finiteness():
    feats = extract_window_features(_window(), 128.0)
    required = [
        "delta_relative_power_median",
        "theta_relative_power_median",
        "alpha_relative_power_median",
        "beta_relative_power_median",
        "gamma_relative_power_median",
        "spectral_entropy_median",
        "hjorth_activity_median",
        "hjorth_mobility_median",
        "hjorth_complexity_median",
        "mean_abs_channel_correlation",
        "qc_flat_channel_fraction",
    ]
    for key in required:
        assert key in feats, key
    assert all(np.isfinite(v) for v in feats.values())


def test_qc_fields_are_separate():
    feats = extract_window_features(_window(), 128.0)
    predictors, qc = split_features(feats)
    assert qc
    assert all(is_qc_feature(k) for k in qc)
    assert all(not is_qc_feature(k) for k in predictors)
    assert set(predictors) | set(qc) == set(feats)
    assert "alpha_relative_power_median" in predictor_columns(feats)


def test_flat_channel_qc_flag():
    flat = np.vstack([np.zeros(512), np.sin(np.arange(512) / 10)])
    feats = extract_window_features(flat, 128.0)
    assert feats["qc_flat_channel_fraction"] > 0


def test_extract_rejects_bad_input():
    import pytest

    with pytest.raises(ValueError):
        extract_window_features(np.zeros(512), 128.0)  # 1-D
    with pytest.raises(ValueError):
        extract_window_features(np.zeros((2, 4)), 128.0)  # too few samples


def test_aggregate_features_median_per_participant():
    rows = []
    for subject in ("s1", "s2"):
        for window in range(3):
            feats = extract_window_features(_window(seed=window + hash(subject) % 100), 128.0)
            feats["subject_id"] = subject
            feats["label"] = "Healthy" if subject == "s1" else "Parkinson's"
            rows.append(feats)
    aggregated = aggregate_features(rows, group_keys=("subject_id",))
    assert len(aggregated) == 2
    assert set(aggregated["subject_id"]) == {"s1", "s2"}
    assert aggregated["label"].tolist() == ["Healthy", "Parkinson's"] or set(aggregated["label"]) == {
        "Healthy",
        "Parkinson's",
    }
    # QC columns are summarised by max, predictors by median.
    assert "qc_flat_channel_fraction" in aggregated.columns
    assert "alpha_relative_power_median" in aggregated.columns
