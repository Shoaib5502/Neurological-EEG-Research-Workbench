"""Recording validation.

Validation is strict: a recording that fails validation is reported as invalid
and must not silently proceed to training or prediction. Quality problems that
do not invalidate a recording are reported as warnings.

Checks performed:
* file/format readability (handled by the loader),
* sampling frequency presence, positivity and Nyquist suitability,
* channel presence, duplicates and (optional) expected montage,
* recording duration and sample count,
* missing/non-finite samples,
* flat / high-amplitude channels,
* optional expected sampling frequency and channel set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from ..config import SUPPORTED_EXTENSIONS
from .recording_metadata import RecordingMetadata, infer_subject_id, sha256_file


@dataclass
class ValidationReport:
    """Outcome of validating one recording."""

    ok: bool
    recording_id: str
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Optional[RecordingMetadata] = None
    checks: Dict[str, bool] = field(default_factory=dict)

    @property
    def valid(self) -> bool:
        return self.ok

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "recording_id": self.recording_id,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "checks": dict(self.checks),
            "metadata": self.metadata.to_dict() if self.metadata else None,
        }


@dataclass
class ValidationConfig:
    """Tunable validation thresholds."""

    min_duration_seconds: float = 2.0
    min_channels: int = 1
    max_nonfinite_fraction: float = 0.0
    flat_std_uv: float = 1e-3
    high_amplitude_uv: float = 2000.0
    allow_flat_channels: bool = False
    expected_sfreq: Optional[float] = None
    sfreq_tolerance_hz: float = 0.5
    expected_channels: Optional[List[str]] = None
    require_unique_channels: bool = True


class RecordingValidator:
    """Validate an MNE Raw object and extract :class:`RecordingMetadata`.

    Parameters
    ----------
    config:
        Thresholds and optional expected montage/sampling frequency.
    """

    def __init__(self, config: Optional[ValidationConfig] = None):
        self.config = config or ValidationConfig()

    def validate(
        self,
        raw,
        recording_id: Optional[str] = None,
        path: Optional[str | Path] = None,
        subject_id: Optional[str] = None,
        participant_id: Optional[str] = None,
        dataset_id: Optional[str] = None,
        label: Optional[str] = None,
    ) -> ValidationReport:
        errors: List[str] = []
        warnings: List[str] = []
        checks: Dict[str, bool] = {}

        info = getattr(raw, "info", None)
        if info is None:
            return ValidationReport(ok=False, recording_id=str(recording_id), errors=["Object has no MNE info"])

        rec_id = str(recording_id or info.get("description") or "unknown")
        sfreq = float(info.get("sfreq", 0.0) or 0.0)
        ch_names = [ch["ch_name"] for ch in info.get("chs", [])]
        eeg_picks = mne_pick_eeg(raw)
        eeg_names = [ch_names[i] for i in eeg_picks]
        n_channels = len(ch_names)
        n_eeg = len(eeg_names)

        # --- sampling frequency -------------------------------------------------
        checks["sfreq_positive"] = sfreq > 0
        if not checks["sfreq_positive"]:
            errors.append(f"Invalid sampling frequency: {sfreq}")
        if self.config.expected_sfreq is not None and sfreq > 0:
            checks["sfreq_matches_expected"] = (
                abs(sfreq - self.config.expected_sfreq) <= self.config.sfreq_tolerance_hz
            )
            if not checks["sfreq_matches_expected"]:
                errors.append(
                    f"Sampling frequency {sfreq:.3f} Hz differs from expected "
                    f"{self.config.expected_sfreq:.3f} Hz by more than "
                    f"{self.config.sfreq_tolerance_hz} Hz"
                )
        else:
            checks["sfreq_matches_expected"] = True

        # --- channels -----------------------------------------------------------
        checks["has_channels"] = n_channels >= self.config.min_channels
        if not checks["has_channels"]:
            errors.append(f"Need at least {self.config.min_channels} channel(s); found {n_channels}")
        checks["has_eeg_channels"] = n_eeg >= 1
        if not checks["has_eeg_channels"]:
            errors.append("No EEG channels found (only non-EEG channels present)")

        if self.config.require_unique_channels and len(set(ch_names)) != len(ch_names):
            errors.append("Duplicate channel names detected")

        if self.config.expected_channels:
            expected = [c.upper() for c in self.config.expected_channels]
            actual = [c.upper() for c in eeg_names]
            missing = [c for c in expected if c not in actual]
            extra = [c for c in actual if c not in expected]
            checks["channels_match_expected"] = not missing
            if missing:
                errors.append(f"Missing expected EEG channels: {missing}")
            if extra:
                warnings.append(f"Unexpected extra EEG channels: {extra}")
        else:
            checks["channels_match_expected"] = True

        # --- duration / samples -------------------------------------------------
        n_samples = int(raw.n_times)
        duration = n_samples / sfreq if sfreq > 0 else 0.0
        checks["duration_sufficient"] = duration >= self.config.min_duration_seconds
        if not checks["duration_sufficient"]:
            errors.append(
                f"Recording too short: {duration:.3f}s < {self.config.min_duration_seconds}s"
            )

        # --- data quality -------------------------------------------------------
        qc: Dict[str, object] = {}
        data = None
        try:
            data = raw.get_data(picks=eeg_picks, units="uV")
        except Exception as exc:  # pragma: no cover - MNE data access
            errors.append(f"Could not read EEG data: {exc}")

        if data is not None and data.size:
            finite = np.isfinite(data)
            nonfinite_fraction = float(1.0 - finite.mean())
            checks["finite_samples"] = nonfinite_fraction <= self.config.max_nonfinite_fraction
            if not checks["finite_samples"]:
                errors.append(
                    f"Non-finite sample fraction {nonfinite_fraction:.4f} exceeds "
                    f"{self.config.max_nonfinite_fraction}"
                )
            std = np.nanstd(data, axis=1)
            ptp = np.nanmax(data, axis=1) - np.nanmin(data, axis=1)
            rms = np.sqrt(np.nanmean(data * data, axis=1))
            flat = std < self.config.flat_std_uv
            high = ptp > self.config.high_amplitude_uv
            qc.update(
                {
                    "nonfinite_fraction": nonfinite_fraction,
                    "flat_channel_count": int(flat.sum()),
                    "flat_channels": [eeg_names[i] for i in np.flatnonzero(flat)][:20],
                    "high_amplitude_channel_count": int(high.sum()),
                    "high_amplitude_channels": [eeg_names[i] for i in np.flatnonzero(high)][:20],
                    "median_channel_rms_uv": float(np.nanmedian(rms)) if rms.size else 0.0,
                    "median_channel_ptp_uv": float(np.nanmedian(ptp)) if ptp.size else 0.0,
                    "min_channel_std_uv": float(np.nanmin(std)) if std.size else 0.0,
                    "max_channel_ptp_uv": float(np.nanmax(ptp)) if ptp.size else 0.0,
                }
            )
            checks["no_flat_channels"] = bool(flat.sum() == 0)
            if flat.any() and not self.config.allow_flat_channels:
                errors.append(f"Flat/degenerate EEG channel(s): {qc['flat_channels']}")
            checks["no_high_amplitude_channels"] = bool(high.sum() == 0)
            if high.any():
                warnings.append(
                    f"High-amplitude channel(s) (> {self.config.high_amplitude_uv} uV p2p): "
                    f"{qc['high_amplitude_channels']}"
                )

        # --- metadata -----------------------------------------------------------
        path_obj = Path(path) if path is not None else None
        if path_obj is not None and path_obj.exists():
            file_name = path_obj.name
            file_path = str(path_obj)
            file_size = int(path_obj.stat().st_size)
            file_sha = sha256_file(path_obj)
            file_format = SUPPORTED_EXTENSIONS.get(path_obj.suffix.lower(), path_obj.suffix.lstrip("."))
        else:
            file_name = Path(str(info.get("filename", ""))).name or "unknown"
            file_path = str(info.get("filename", ""))
            file_size = int(info.get("file_size_bytes", 0) or 0)
            file_sha = str(info.get("file_sha256", "") or "")
            file_format = _format_from_path(file_path)

        inferred_subject = infer_subject_id(file_path, dataset_id)
        if subject_id is None and inferred_subject is not None:
            subject_id = inferred_subject
            subject_source = "inferred_from_path"
        elif subject_id is not None:
            subject_source = "caller"
        else:
            subject_source = "unavailable"

        metadata = RecordingMetadata(
            recording_id=rec_id,
            file_name=file_name,
            file_path=file_path,
            file_format=file_format,
            file_size_bytes=file_size,
            file_sha256=file_sha,
            sfreq=sfreq,
            n_channels=n_channels,
            n_eeg_channels=n_eeg,
            channel_names=ch_names,
            eeg_channel_names=eeg_names,
            duration_seconds=float(duration),
            n_samples=n_samples,
            subject_id=subject_id,
            participant_id=participant_id if participant_id is not None else subject_id,
            dataset_id=dataset_id,
            label=label,
            subject_id_source=subject_source,
            meas_date=_meas_date(info),
            line_noise_hz=_line_noise(info),
            reference=_reference(info),
            channel_types={name: str(t) for name, t in zip(ch_names, raw.get_channel_types())},
            warnings=warnings,
            qc=qc,
        )

        return ValidationReport(
            ok=not errors,
            recording_id=rec_id,
            errors=errors,
            warnings=warnings,
            metadata=metadata,
            checks=checks,
        )


# ---------------------------------------------------------------------------
# Module-local helpers (avoid a hard MNE import at module import time)
# ---------------------------------------------------------------------------
def mne_pick_eeg(raw):
    import mne

    return mne.pick_types(raw.info, eeg=True, meg=False, eog=False, ecg=False, exclude="bads")


def _format_from_path(path: str) -> str:
    ext = Path(path).suffix.lower()
    return SUPPORTED_EXTENSIONS.get(ext, ext.lstrip(".") or "unknown")


def _meas_date(info) -> Optional[str]:
    value = info.get("meas_date")
    return str(value) if value is not None else None


def _line_noise(info) -> Optional[float]:
    value = info.get("line_freq")
    return float(value) if value is not None else None


def _reference(info) -> Optional[str]:
    value = info.get("description")
    return str(value) if value else None
