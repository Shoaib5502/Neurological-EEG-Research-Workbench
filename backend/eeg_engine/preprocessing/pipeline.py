"""Reproducible preprocessing pipeline.

The pipeline performs, in order:

1. select EEG channels (excluding MNE ``bads``),
2. optional constant detrend,
3. FIR band-pass filtering (high cut-off clamped below Nyquist),
4. optional notch filtering at the configured line-noise frequency,
5. optional resampling to a common sampling rate,
6. heuristic bad-channel detection (and optional interpolation),
7. optional ICA (only when explicitly enabled and justified),
8. segmentation into fixed-length windows with configurable overlap.

The full parameter set and quality summary are returned so training and
inference can be guaranteed to use the same pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from ..config import PreprocessConfig
from .artifact_removal import detect_bad_channels, run_ica
from .filtering import apply_bandpass, apply_detrend, apply_notch, apply_resample
from .segmentation import Window, extract_window_arrays, segment_recording


@dataclass
class PreprocessResult:
    """Outcome of :meth:`PreprocessingPipeline.run`."""

    recording_id: str
    params: Dict
    sfreq: float
    n_channels: int
    channel_names: List[str]
    n_samples: int
    duration_seconds: float
    windows: List[np.ndarray] = field(default_factory=list)
    window_meta: List[dict] = field(default_factory=list)
    qc: Dict = field(default_factory=dict)
    bad_channels: List[str] = field(default_factory=list)
    ica: Dict = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def n_windows(self) -> int:
        return len(self.windows)

    def window_feature_rows(self) -> List[dict]:
        """Extract features for every window (requires :mod:`features`)."""
        from ..features.extractor import extract_window_features

        rows = []
        for window, meta in zip(self.windows, self.window_meta):
            row = extract_window_features(window, self.sfreq)
            row.update(meta)
            rows.append(row)
        return rows

    def to_dict(self, include_windows: bool = False) -> dict:
        payload = {
            "recording_id": self.recording_id,
            "params": self.params,
            "sfreq": self.sfreq,
            "n_channels": self.n_channels,
            "channel_names": list(self.channel_names),
            "n_samples": self.n_samples,
            "duration_seconds": self.duration_seconds,
            "n_windows": self.n_windows,
            "window_meta": list(self.window_meta),
            "qc": self.qc,
            "bad_channels": list(self.bad_channels),
            "ica": self.ica,
            "warnings": list(self.warnings),
            "errors": list(self.errors),
        }
        if include_windows:
            payload["windows"] = [w.tolist() for w in self.windows]
        return payload


class PreprocessingPipeline:
    """Configurable, reproducible EEG preprocessing."""

    def run(
        self,
        raw,
        config: Optional[PreprocessConfig] = None,
        recording_id: Optional[str] = None,
        keep_windows: bool = True,
        channel_names: Optional[List[str]] = None,
    ) -> PreprocessResult:
        config = config or PreprocessConfig()
        config.validate()
        warnings_list: List[str] = []
        errors: List[str] = []
        rec_id = str(recording_id or raw.info.get("description") or "unknown")

        # Work on a copy so the caller's Raw object is untouched.
        working = raw.copy()
        try:
            working.pick_types(eeg=True, meg=False, eog=False, ecg=False, exclude="bads")
        except Exception as exc:
            raise ValueError(f"Could not select EEG channels: {exc}") from exc
        if len(working.ch_names) == 0:
            raise ValueError("No EEG channels available after selection")

        if channel_names:
            requested = [c for c in channel_names if c in working.ch_names]
            missing = [c for c in channel_names if c not in working.ch_names]
            if missing:
                warnings_list.append(f"Requested channels not present: {missing}")
            if requested:
                working.pick(requested)

        if config.detrend:
            apply_detrend(working, order=0)

        apply_bandpass(working, config.low_hz, config.high_hz)
        if config.notch_hz is not None:
            try:
                apply_notch(working, config.notch_hz, config.notch_q)
            except ValueError as exc:
                warnings_list.append(f"Notch filtering skipped: {exc}")

        if config.target_sfreq is not None:
            apply_resample(working, config.target_sfreq, method=config.resample_method)

        sfreq = float(working.info["sfreq"])
        data = working.get_data(units="uV")

        bad_report = None
        if config.bad_channel_detection:
            bad_report = detect_bad_channels(
                data,
                working.ch_names,
                flat_std_uv=config.flat_std_uv,
                high_amplitude_uv=config.high_amplitude_uv,
                low_correlation_threshold=config.low_correlation_threshold,
            )
            if bad_report.n_bad:
                warnings_list.append(
                    f"Bad-channel detection flagged {bad_report.n_bad} channel(s): "
                    f"{bad_report.bad_channels}"
                )
                if config.interpolate_bad_channels and len(working.ch_names) > bad_report.n_bad:
                    try:
                        working.info["bads"] = list(bad_report.bad_channels)
                        working.interpolate_bads(reset_bads=True)
                        data = working.get_data(units="uV")
                        warnings_list.append("Flagged bad channels were interpolated.")
                    except Exception as exc:
                        warnings_list.append(f"Bad-channel interpolation failed: {exc}")

        ica_info: Dict = {"applied": False, "reason": "ICA not enabled"}
        if config.ica_enabled:
            working, ica_info = run_ica(
                working,
                n_components=config.ica_n_components,
                random_state=config.ica_random_state,
            )
            if not ica_info.get("applied"):
                warnings_list.append(f"ICA not applied: {ica_info.get('reason')}")
            data = working.get_data(units="uV")

        try:
            windows: List[Window] = segment_recording(
                data,
                sfreq,
                window_seconds=config.window_seconds,
                overlap=config.overlap,
                max_windows=config.max_windows,
            )
        except ValueError as exc:
            raise ValueError(f"Segmentation failed: {exc}") from exc

        window_arrays = extract_window_arrays(data, windows) if keep_windows else []
        window_meta = []
        qc_flags = []
        for window, arr in zip(windows, window_arrays):
            meta = window.to_dict()
            meta.update(
                {
                    "sampling_rate_hz": sfreq,
                    "n_eeg_channels": int(data.shape[0]),
                }
            )
            # Lightweight QC summary per window.
            finite = np.isfinite(arr)
            nonfinite_fraction = float(1.0 - finite.mean()) if arr.size else 0.0
            std = np.nanstd(arr, axis=1) if arr.size else np.array([])
            ptp = (np.nanmax(arr, axis=1) - np.nanmin(arr, axis=1)) if arr.size else np.array([])
            flat_fraction = float(np.mean(std < config.flat_std_uv)) if std.size else 0.0
            high_fraction = float(np.mean(ptp > config.high_amplitude_uv)) if ptp.size else 0.0
            qc_flag = bool(nonfinite_fraction > 0 or flat_fraction > 0 or high_fraction > 0.25)
            meta["qc_flag"] = qc_flag
            meta["qc_nonfinite_fraction"] = nonfinite_fraction
            meta["qc_flat_channel_fraction"] = flat_fraction
            meta["qc_high_amplitude_channel_fraction"] = high_fraction
            window_meta.append(meta)
            qc_flags.append(qc_flag)

        qc = {
            "n_windows": len(windows),
            "qc_flagged_windows": int(sum(qc_flags)),
            "qc_flag_rate": float(np.mean(qc_flags)) if qc_flags else 0.0,
            "bad_channels": list(bad_report.bad_channels) if bad_report else [],
            "bad_channel_details": bad_report.to_dict() if bad_report else {},
            "ica": ica_info,
            "thresholds": {
                "flat_std_uv": config.flat_std_uv,
                "high_amplitude_uv": config.high_amplitude_uv,
                "low_correlation_threshold": config.low_correlation_threshold,
            },
        }

        return PreprocessResult(
            recording_id=rec_id,
            params=config.to_dict(),
            sfreq=sfreq,
            n_channels=int(data.shape[0]),
            channel_names=list(working.ch_names),
            n_samples=int(data.shape[1]),
            duration_seconds=float(data.shape[1] / sfreq),
            windows=window_arrays,
            window_meta=window_meta,
            qc=qc,
            bad_channels=list(bad_report.bad_channels) if bad_report else [],
            ica=ica_info,
            warnings=warnings_list,
            errors=errors,
        )
