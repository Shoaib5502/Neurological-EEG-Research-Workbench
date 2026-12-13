"""Bad-channel detection and optional ICA artefact removal.

Bad-channel detection is heuristic and produces *flags for expert review*; it
does not automatically discard data. ICA is opt-in because it is only justified
when the recording length, channel count and noise structure support it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np


@dataclass
class BadChannelReport:
    """Heuristic bad-channel flags for one recording/window."""

    flat_channels: List[str] = field(default_factory=list)
    high_amplitude_channels: List[str] = field(default_factory=list)
    low_correlation_channels: List[str] = field(default_factory=list)
    outlier_amplitude_channels: List[str] = field(default_factory=list)
    details: Dict[str, dict] = field(default_factory=dict)

    @property
    def bad_channels(self) -> List[str]:
        seen = []
        for name in (
            self.flat_channels
            + self.high_amplitude_channels
            + self.low_correlation_channels
            + self.outlier_amplitude_channels
        ):
            if name not in seen:
                seen.append(name)
        return seen

    @property
    def n_bad(self) -> int:
        return len(self.bad_channels)

    def to_dict(self) -> dict:
        return {
            "flat_channels": self.flat_channels,
            "high_amplitude_channels": self.high_amplitude_channels,
            "low_correlation_channels": self.low_correlation_channels,
            "outlier_amplitude_channels": self.outlier_amplitude_channels,
            "bad_channels": self.bad_channels,
            "n_bad": self.n_bad,
            "details": self.details,
        }


def detect_bad_channels(
    data: np.ndarray,
    channel_names: List[str],
    flat_std_uv: float = 1e-3,
    high_amplitude_uv: float = 1000.0,
    low_correlation_threshold: float = 0.1,
    outlier_z: float = 4.0,
) -> BadChannelReport:
    """Detect flat, high-amplitude, low-correlation and outlier channels.

    Parameters
    ----------
    data:
        Array of shape ``(n_channels, n_samples)`` in microvolts.
    channel_names:
        Channel labels aligned with ``data``.
    """
    data = np.asarray(data, dtype=np.float64)
    report = BadChannelReport()
    if data.ndim != 2 or data.shape[0] == 0:
        return report

    n_channels = data.shape[0]
    names = list(channel_names) if channel_names else [f"ch{i}" for i in range(n_channels)]
    std = np.nanstd(data, axis=1)
    ptp = np.nanmax(data, axis=1) - np.nanmin(data, axis=1)
    rms = np.sqrt(np.nanmean(data * data, axis=1))

    report.flat_channels = [names[i] for i in np.flatnonzero(std < flat_std_uv)]
    report.high_amplitude_channels = [names[i] for i in np.flatnonzero(ptp > high_amplitude_uv)]

    # Correlation with the pooled signal of the other channels. A channel that
    # is nearly uncorrelated with everything else is suspect.
    if n_channels > 2:
        with np.errstate(invalid="ignore"):
            corr = np.corrcoef(np.nan_to_num(data))
        np.fill_diagonal(corr, np.nan)
        median_corr = np.nanmedian(np.abs(corr), axis=1)
        report.low_correlation_channels = [
            names[i] for i in np.flatnonzero(median_corr < low_correlation_threshold)
        ]
    else:
        median_corr = np.full(n_channels, np.nan)

    # Robust amplitude outlier detection on log RMS.
    log_rms = np.log(np.clip(rms, 1e-9, None))
    median = np.nanmedian(log_rms)
    mad = np.nanmedian(np.abs(log_rms - median))
    if mad > 0:
        z = 0.6745 * (log_rms - median) / mad
        report.outlier_amplitude_channels = [
            names[i] for i in np.flatnonzero(np.abs(z) > outlier_z)
        ]

    report.details = {
        "std_uv": {names[i]: float(std[i]) for i in range(n_channels)},
        "ptp_uv": {names[i]: float(ptp[i]) for i in range(n_channels)},
        "rms_uv": {names[i]: float(rms[i]) for i in range(n_channels)},
        "median_abs_correlation": {
            names[i]: (None if np.isnan(median_corr[i]) else float(median_corr[i]))
            for i in range(n_channels)
        },
        "thresholds": {
            "flat_std_uv": float(flat_std_uv),
            "high_amplitude_uv": float(high_amplitude_uv),
            "low_correlation_threshold": float(low_correlation_threshold),
            "outlier_z": float(outlier_z),
        },
    }
    return report


def run_ica(
    raw,
    n_components: Optional[int] = None,
    eog_channel_names: Optional[List[str]] = None,
    ecg_channel_names: Optional[List[str]] = None,
    random_state: int = 42,
    max_iter: int = 500,
):
    """Optionally fit ICA and remove detected EOG/ECG components.

    Returns ``(raw_out, info)`` where ``info['applied']`` indicates whether ICA
    was actually run. Any failure is reported rather than raised so callers can
    decide whether to proceed with the unmodified signal.
    """
    info = {
        "applied": False,
        "n_components": n_components,
        "excluded_components": [],
        "exclusion_reasons": {},
        "reason": None,
    }
    try:
        import mne
    except Exception as exc:  # pragma: no cover
        info["reason"] = f"MNE unavailable: {exc}"
        return raw, info

    eeg_picks = mne.pick_types(raw.info, eeg=True, meg=False, exclude="bads")
    if len(eeg_picks) < 2:
        info["reason"] = "ICA requires at least 2 EEG channels"
        return raw, info
    if n_components is None:
        n_components = max(1, len(eeg_picks) - 1)
    if n_components >= len(eeg_picks):
        info["reason"] = "n_components must be smaller than the number of EEG channels"
        return raw, info

    try:
        ica = mne.preprocessing.ICA(
            n_components=int(n_components),
            random_state=int(random_state),
            max_iter=int(max_iter),
            method="infomax",
            fit_params=dict(extended=True),
        )
        ica.fit(raw.copy().pick(eeg_picks))
    except Exception as exc:
        info["reason"] = f"ICA fit failed: {exc}"
        return raw, info

    excluded = []
    reasons: Dict[int, str] = {}

    def _find(channel_names, score_func):
        if not channel_names:
            return
        if not any(name in raw.ch_names for name in channel_names):
            return
        try:
            if score_func == "eog":
                found, _scores = ica.find_bads_eog(raw, ch_name=channel_names[0])
            else:
                found, _scores = ica.find_bads_ecg(raw, ch_name=channel_names[0])
        except Exception:
            return
        for comp in found or []:
            if comp not in excluded:
                excluded.append(int(comp))
                reasons[int(comp)] = score_func

    if eog_channel_names:
        _find(eog_channel_names, "eog")
    if ecg_channel_names:
        _find(ecg_channel_names, "ecg")

    info["excluded_components"] = sorted(excluded)
    info["exclusion_reasons"] = reasons
    if not excluded:
        info["reason"] = "ICA fitted but no EOG/ECG components detected; signal returned unfiltered"
        return raw, info

    try:
        ica.exclude = sorted(excluded)
        raw_out = raw.copy()
        ica.apply(raw_out)
        info["applied"] = True
        return raw_out, info
    except Exception as exc:
        info["reason"] = f"ICA apply failed: {exc}"
        return raw, info
