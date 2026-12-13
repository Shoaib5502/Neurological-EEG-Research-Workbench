"""EEG window feature extraction.

Feature groups
--------------
Predictors (disease-research features; never include ``qc_`` fields):
    * time-domain statistics (mean, std, rms, skew, kurtosis, line length,
      zero-crossing rate, variance, percentiles),
    * Hjorth activity / mobility / complexity,
    * Welch PSD absolute and relative band power for delta, theta, alpha, beta
      and gamma,
    * spectral entropy, spectral edge frequency and peak frequency,
    * inter-channel correlation summaries.

Quality control (``qc_`` prefix, kept separate from predictors):
    flat-channel fraction, high-amplitude fraction, non-finite fraction,
    median channel RMS / peak-to-peak / std, and line-noise indicator.

The function is deterministic and returns only finite floats. QC fields are
prefixed with ``qc_`` so they can be excluded from model input by default; they
are flags for expert review, not automatic rejections.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
from scipy.integrate import trapezoid
from scipy.signal import welch
from scipy.stats import kurtosis, skew

from ..config import BANDS, QC_PREFIX

__all__ = [
    "BANDS",
    "extract_window_features",
    "is_qc_feature",
    "split_features",
    "predictor_columns",
    "aggregate_features",
]


def _integrate(y: np.ndarray, x: np.ndarray, axis: int = -1) -> np.ndarray:
    # np.trapezoid was added in NumPy 2.0; scipy's trapezoid works on 1.24+.
    return trapezoid(y, x, axis=axis)


def _finite(value: float) -> float:
    value = float(value)
    if not np.isfinite(value):
        return 0.0
    return value


def _channel_statistics(x: np.ndarray) -> Dict[str, np.ndarray]:
    """Per-channel time-domain statistics."""
    diff1 = np.diff(x, axis=-1)
    diff2 = np.diff(diff1, axis=-1)
    var_x = np.var(x, axis=-1)
    var_d1 = np.var(diff1, axis=-1)
    var_d2 = np.var(diff2, axis=-1) if diff2.shape[-1] > 1 else np.zeros_like(var_d1)
    activity = var_x
    mobility = np.sqrt(var_d1 / (var_x + 1e-12))
    complexity = np.sqrt(var_d2 / (var_d1 + 1e-12)) / (mobility + 1e-12)
    zero_crossings = np.mean(np.abs(np.diff(np.sign(x), axis=-1)) > 0, axis=-1)
    return {
        "mean": np.mean(x, axis=-1),
        "std": np.std(x, axis=-1),
        "rms": np.sqrt(np.mean(x * x, axis=-1)),
        "variance": var_x,
        "skew": skew(x, axis=-1, bias=False),
        "kurtosis": kurtosis(x, axis=-1, bias=False),
        "line_length": np.mean(np.abs(diff1), axis=-1),
        "zero_crossing_rate": _zero_crossings_safe(zero_crossings),
        "hjorth_activity": activity,
        "hjorth_mobility": mobility,
        "hjorth_complexity": complexity,
        "p05": np.percentile(x, 5, axis=-1),
        "p25": np.percentile(x, 25, axis=-1),
        "p50": np.percentile(x, 50, axis=-1),
        "p75": np.percentile(x, 75, axis=-1),
        "p95": np.percentile(x, 95, axis=-1),
    }


def _zero_crossings_safe(values: np.ndarray) -> np.ndarray:
    return np.nan_to_num(np.atleast_1d(values), nan=0.0, posinf=0.0, neginf=0.0)


def extract_window_features(
    x: np.ndarray,
    sfreq: float,
    bands: Optional[Dict[str, Tuple[float, float]]] = None,
    include_qc: bool = True,
) -> Dict[str, float]:
    """Extract features from one multichannel EEG window.

    Parameters
    ----------
    x:
        Array of shape ``(n_channels, n_samples)``. Values are expected in
        microvolts (the preprocessing pipeline converts to uV).
    sfreq:
        Sampling frequency in Hz.
    bands:
        Optional band definition override.
    include_qc:
        Include ``qc_`` signal-quality fields.

    Returns
    -------
    dict
        Flat mapping of feature name to finite float. ``qc_``-prefixed keys are
        quality-control indicators, not disease predictors.
    """
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2 or x.shape[0] < 1 or x.shape[1] < 8:
        raise ValueError(
            f"Expected channels x samples EEG array with >=8 samples; got shape {x.shape}"
        )
    if sfreq <= 0:
        raise ValueError(f"sfreq must be positive; got {sfreq}")
    bands = bands or BANDS
    feats: Dict[str, float] = {}

    stats = _channel_statistics(x)
    for name, values in stats.items():
        values = np.nan_to_num(np.atleast_1d(values), nan=0.0, posinf=0.0, neginf=0.0)
        feats[f"{name}_median"] = _finite(np.median(values))
        feats[f"{name}_iqr"] = _finite(np.percentile(values, 75) - np.percentile(values, 25))

    # --- frequency domain ---------------------------------------------------
    nperseg = int(min(x.shape[-1], max(8, int(sfreq * 2))))
    freqs, psd = welch(x, fs=sfreq, nperseg=nperseg, axis=-1)
    total = _integrate(psd, freqs, axis=-1) + 1e-12
    nyquist = sfreq / 2.0
    for name, (lo, hi) in bands.items():
        hi_eff = min(float(hi), nyquist - 0.1)
        mask = (freqs >= lo) & (freqs < hi_eff)
        if mask.sum() > 1:
            bp = _integrate(psd[:, mask], freqs[mask], axis=-1)
        else:
            bp = np.zeros(x.shape[0])
        feats[f"{name}_power_median"] = _finite(np.median(bp))
        feats[f"{name}_relative_power_median"] = _finite(np.median(bp / total))

    p = psd / (psd.sum(axis=-1, keepdims=True) + 1e-12)
    feats["spectral_entropy_median"] = _finite(np.median(-np.sum(p * np.log(p + 1e-12), axis=-1)))

    # Spectral edge (95% power) and peak frequency, summarised across channels.
    cumulative = np.cumsum(psd, axis=-1)
    edge_idx = np.array(
        [int(np.searchsorted(cumulative[i], 0.95 * cumulative[i, -1])) for i in range(psd.shape[0])]
    )
    edge_idx = np.clip(edge_idx, 0, len(freqs) - 1)
    feats["spectral_edge_95_hz_median"] = _finite(np.median(freqs[edge_idx]))
    peak_idx = np.argmax(psd, axis=-1)
    feats["peak_frequency_hz_median"] = _finite(np.median(freqs[peak_idx]))

    # --- inter-channel correlation -----------------------------------------
    if x.shape[0] > 1:
        corr = np.corrcoef(np.nan_to_num(x))
        upper = corr[np.triu_indices_from(corr, k=1)]
        upper = upper[np.isfinite(upper)]
        if upper.size:
            feats["mean_abs_channel_correlation"] = _finite(np.mean(np.abs(upper)))
            feats["inter_channel_correlation_mean_abs"] = feats["mean_abs_channel_correlation"]
            feats["inter_channel_correlation_max"] = _finite(np.max(upper))
            feats["inter_channel_correlation_min"] = _finite(np.min(upper))
        else:
            feats["mean_abs_channel_correlation"] = 0.0
            feats["inter_channel_correlation_mean_abs"] = 0.0
            feats["inter_channel_correlation_max"] = 0.0
            feats["inter_channel_correlation_min"] = 0.0
    else:
        feats["mean_abs_channel_correlation"] = 0.0
        feats["inter_channel_correlation_mean_abs"] = 0.0
        feats["inter_channel_correlation_max"] = 0.0
        feats["inter_channel_correlation_min"] = 0.0

    if include_qc:
        ptp = np.ptp(x, axis=-1)
        rms = np.sqrt(np.mean(x * x, axis=-1))
        std = np.std(x, axis=-1)
        finite_mask = np.isfinite(x)
        feats[f"{QC_PREFIX}flat_channel_fraction"] = _finite(np.mean(std < 1e-3))
        feats[f"{QC_PREFIX}high_amplitude_channel_fraction"] = _finite(np.mean(ptp > 500.0))
        feats[f"{QC_PREFIX}nonfinite_fraction"] = _finite(np.mean(~finite_mask))
        feats[f"{QC_PREFIX}median_channel_rms_uv"] = _finite(np.median(rms))
        feats[f"{QC_PREFIX}median_channel_ptp_uv"] = _finite(np.median(ptp))
        feats[f"{QC_PREFIX}median_channel_std_uv"] = _finite(np.median(std))
        feats[f"{QC_PREFIX}max_channel_ptp_uv"] = _finite(np.max(ptp))
        # Simple 50/60 Hz line-noise indicator relative to neighbouring bands.
        line_mask = (freqs >= 48) & (freqs <= 62)
        if line_mask.sum() > 0:
            line_power = _integrate(psd[:, line_mask], freqs[line_mask], axis=-1) + 1e-12
            feats[f"{QC_PREFIX}line_noise_relative_power_median"] = _finite(
                np.median(line_power / total)
            )
        else:
            feats[f"{QC_PREFIX}line_noise_relative_power_median"] = 0.0

    return feats


def is_qc_feature(name: str) -> bool:
    """Return True if ``name`` is a quality-control feature."""
    return str(name).startswith(QC_PREFIX)


def split_features(features: Dict[str, float]) -> Tuple[Dict[str, float], Dict[str, float]]:
    """Split a feature mapping into ``(predictors, qc)``."""
    predictors = {k: v for k, v in features.items() if not is_qc_feature(k)}
    qc = {k: v for k, v in features.items() if is_qc_feature(k)}
    return predictors, qc


def predictor_columns(features: Iterable[str]) -> List[str]:
    """Return feature names that are model predictors (exclude ``qc_``)."""
    return [name for name in features if not is_qc_feature(name)]


def aggregate_features(
    rows: List[Dict[str, float]],
    group_keys: Tuple[str, ...] = ("subject_id",),
) -> "object":
    """Aggregate window feature rows to participant level.

    Windows are summarised by the median of each predictor; QC fields are
    summarised by their maximum (worst case) so poor-quality windows remain
    visible. This mirrors the existing pipeline's participant-level aggregation
    and prevents windows from one participant crossing train/test partitions.
    """
    import pandas as pd

    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    if not all(key in frame.columns for key in group_keys):
        raise ValueError(f"group_keys {group_keys} not present in feature rows")

    qc_cols = [c for c in frame.columns if is_qc_feature(c)]
    predictor_cols = [c for c in frame.columns if c not in group_keys and c not in qc_cols]
    agg = {}
    for col in predictor_cols:
        if pd.api.types.is_numeric_dtype(frame[col]):
            agg[col] = "median"
    for col in qc_cols:
        if pd.api.types.is_numeric_dtype(frame[col]):
            agg[col] = "max"
    for key in group_keys:
        agg[key] = "first"
    # Preserve non-numeric identifiers (e.g. dataset_id, label) with 'first'.
    for col in frame.columns:
        if col not in agg and col not in group_keys:
            agg[col] = "first"
    return frame.groupby(list(group_keys), as_index=False, dropna=False).agg(agg)
