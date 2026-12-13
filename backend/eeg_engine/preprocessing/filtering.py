"""Filtering and resampling helpers.

All functions operate on an MNE Raw object and return it (modified in place) so
they compose inside :class:`PreprocessingPipeline`. Parameters are explicit and
recorded in the preprocessing report.
"""

from __future__ import annotations

from typing import Optional

import numpy as np


def apply_detrend(raw, order: int = 0):
    """Remove a constant (order=0) or linear (order=1) per-channel trend.

    MNE >= 1.13 removed ``Raw.detrend``; this helper uses the native method
    when available and otherwise operates on the preloaded data directly.
    """
    if order not in (0, 1):
        raise ValueError("order must be 0 (constant) or 1 (linear)")
    detrend = getattr(raw, "detrend", None)
    if callable(detrend):
        try:
            detrend(order=order)
            return raw
        except Exception:
            pass
    data = raw.get_data().astype("float64", copy=True)
    n_samples = data.shape[1]
    if order == 0:
        data = data - data.mean(axis=1, keepdims=True)
    else:
        x = np.arange(n_samples, dtype="float64")
        x = x - x.mean()
        denom = float(np.sum(x * x)) + 1e-12
        slope = (data @ x) / denom
        data = data - slope[:, None] * x[None, :]
    raw._data = data  # noqa: SLF001 - MNE Raw stores preloaded samples here
    return raw


def enforce_nyquist(high_hz: float, sfreq: float, margin_hz: float = 1.0) -> float:
    """Clamp a high cut-off to a safe value below Nyquist.

    Raises
    ------
    ValueError
        If the sampling rate is too low for any meaningful passband.
    """
    if sfreq <= 0:
        raise ValueError(f"Sampling frequency must be positive; got {sfreq}")
    nyquist = sfreq / 2.0
    safe = nyquist - margin_hz
    if safe <= 0:
        raise ValueError(f"Sampling frequency {sfreq} Hz is too low for filtering")
    return float(min(float(high_hz), safe))


def apply_bandpass(raw, low_hz: float, high_hz: float, picks=None):
    """Apply a zero-phase FIR band-pass filter.

    The high cut-off is automatically clamped below Nyquist. ``low_hz`` must be
    below the clamped high cut-off.
    """
    sfreq = float(raw.info["sfreq"])
    high = enforce_nyquist(high_hz, sfreq)
    if low_hz >= high:
        raise ValueError(
            f"Band-pass low cut-off {low_hz} Hz must be below the effective high "
            f"cut-off {high} Hz for sfreq {sfreq} Hz"
        )
    kwargs = {"l_freq": float(low_hz), "h_freq": float(high), "picks": picks, "verbose": "ERROR"}
    raw.filter(**kwargs)
    return raw


def apply_notch(raw, notch_hz: float, quality_factor: float = 30.0, picks=None):
    """Apply a notch filter at ``notch_hz`` (line-noise frequency)."""
    sfreq = float(raw.info["sfreq"])
    if notch_hz >= sfreq / 2.0:
        raise ValueError(f"Notch frequency {notch_hz} Hz must be below Nyquist ({sfreq/2.0} Hz)")
    # MNE's notch_filter exposes notch_widths rather than a Q factor; Q maps to
    # width = centre_frequency / Q.
    raw.notch_filter(
        freqs=[float(notch_hz)],
        notch_widths=np.array([float(notch_hz) / float(quality_factor)]),
        picks=picks,
        verbose="ERROR",
    )
    return raw


def apply_resample(raw, target_sfreq: float, method: Optional[str] = "polyphase"):
    """Resample to ``target_sfreq`` Hz.

    Resampling is only justified when the analysis requires a common sampling
    rate across recordings; the choice is recorded in the preprocessing report.
    """
    if target_sfreq <= 0:
        raise ValueError(f"target_sfreq must be positive; got {target_sfreq}")
    current = float(raw.info["sfreq"])
    if abs(current - target_sfreq) < 1e-6:
        return raw
    kwargs = {"sfreq": float(target_sfreq), "verbose": "ERROR"}
    if method is not None:
        try:
            raw.resample(method=method, **kwargs)
            return raw
        except TypeError:
            # Older MNE versions do not accept ``method``.
            pass
    raw.resample(**kwargs)
    return raw
