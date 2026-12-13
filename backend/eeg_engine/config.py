"""Central configuration and shared constants for the EEG engine.

All preprocessing defaults are defined here so that training and inference use
exactly the same pipeline. Every value is recorded in the preprocessing report
and in model metadata, making runs reproducible and auditable.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, Tuple

# Canonical EEG frequency bands (Hz). Gamma is capped below the Nyquist limit
# enforced at runtime for each recording's sampling rate.
BANDS: Dict[str, Tuple[float, float]] = {
    "delta": (0.5, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 45.0),
}

# File formats supported by the ingestion layer (MNE-Python readers).
SUPPORTED_EXTENSIONS = {
    ".edf": "European Data Format",
    ".bdf": "Biosemi Data Format",
    ".set": "EEGLAB SET",
    ".vhdr": "BrainVision header",
    ".fif": "MNE FIF",
}

# Columns that identify a window/participant and must never be model features.
METADATA_COLUMNS = frozenset(
    {
        "dataset_id",
        "subject_id",
        "participant_id",
        "person_id",
        "case_id",
        "recording",
        "recording_id",
        "recording_path",
        "label",
        "window_index",
        "start_seconds",
        "sampling_rate_hz",
        "n_eeg_channels",
        "qc_flag",
    }
)

# Prefix used for signal-quality / quality-control features. QC fields are kept
# separate from disease predictors and are excluded from model input by default.
QC_PREFIX = "qc_"

# Research classes used across the workbench. Seizure event detection is a
# separate task and is explicitly NOT an epilepsy diagnosis.
RESEARCH_CLASSES = {
    "healthy": "Healthy",
    "alzheimers": "Alzheimer's",
    "parkinsons": "Parkinson's",
    "epilepsy_cohort": "Epilepsy (cohort label only)",
    "ictal": "Ictal",
    "non_ictal": "Non-ictal",
}

# Standard limitations attached to every prediction response. Member 2/3 should
# surface these verbatim in storage and the frontend.
STANDARD_LIMITATIONS = [
    "Research prototype only; not a clinically validated medical device.",
    "Not intended for diagnosis, screening, triage, treatment or patient-care decisions.",
    "Model performance has not been established on independently collected real-patient cohorts.",
    "Predicted research class is an associational model output, not a clinical finding.",
]


@dataclass
class PreprocessConfig:
    """Reproducible preprocessing parameters.

    Defaults follow the existing raw-EEG research pipeline: 0.5-40 Hz FIR
    band-pass, optional 50/60 Hz notch, resample to 128 Hz, 4 s windows with
    50% overlap. Change values only with a documented rationale and record the
    resulting configuration in model metadata.
    """

    low_hz: float = 0.5
    high_hz: float = 40.0
    notch_hz: float | None = None
    notch_q: float = 30.0
    target_sfreq: float | None = 128.0
    window_seconds: float = 4.0
    overlap: float = 0.5
    detrend: bool = True
    max_windows: int = 512
    ica_enabled: bool = False
    ica_n_components: int | None = None
    ica_random_state: int = 42
    bad_channel_detection: bool = True
    interpolate_bad_channels: bool = False
    flat_std_uv: float = 1e-3
    high_amplitude_uv: float = 1000.0
    low_correlation_threshold: float = 0.1
    resample_method: str = "polyphase"

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if self.low_hz <= 0:
            raise ValueError("low_hz must be > 0")
        if self.high_hz <= self.low_hz:
            raise ValueError("high_hz must be greater than low_hz")
        if self.notch_hz is not None and self.notch_hz <= 0:
            raise ValueError("notch_hz must be > 0 when provided")
        if self.target_sfreq is not None and self.target_sfreq <= 0:
            raise ValueError("target_sfreq must be > 0 when provided")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be > 0")
        if not 0.0 <= self.overlap < 1.0:
            raise ValueError("overlap must be in [0, 1)")
        if self.max_windows < 1:
            raise ValueError("max_windows must be >= 1")
        if self.ica_n_components is not None and self.ica_n_components < 1:
            raise ValueError("ica_n_components must be >= 1 when provided")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "PreprocessConfig":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in (data or {}).items() if k in known})


@dataclass
class FeatureConfig:
    """Feature-extraction parameters."""

    bands: Dict[str, Tuple[float, float]] = field(default_factory=lambda: dict(BANDS))
    nperseg_seconds: float = 2.0
    include_qc: bool = True

    def to_dict(self) -> dict:
        return {
            "bands": {k: list(v) for k, v in self.bands.items()},
            "nperseg_seconds": self.nperseg_seconds,
            "include_qc": self.include_qc,
        }


DEFAULT_PREPROCESS = PreprocessConfig()
DEFAULT_FEATURES = FeatureConfig()
