"""EEG preprocessing: filtering, artefact handling and segmentation."""

from __future__ import annotations

from .artifact_removal import BadChannelReport, detect_bad_channels, run_ica
from .filtering import apply_bandpass, apply_notch, apply_resample, enforce_nyquist
from .pipeline import PreprocessResult, PreprocessingPipeline
from .segmentation import Window, segment_recording

__all__ = [
    "apply_bandpass",
    "apply_notch",
    "apply_resample",
    "enforce_nyquist",
    "BadChannelReport",
    "detect_bad_channels",
    "run_ica",
    "Window",
    "segment_recording",
    "PreprocessResult",
    "PreprocessingPipeline",
]
