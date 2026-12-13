"""EEG processing and AI classification engine.

Research prototype only. Nothing in this package is a medical device and no
output may be used for diagnosis, screening, triage, treatment or patient care.

Typical flow::

    from backend.eeg_engine.ingestion.loader import load_recording
    from backend.eeg_engine.ingestion.validation import RecordingValidator
    from backend.eeg_engine.preprocessing.pipeline import PreprocessingPipeline, PreprocessConfig
    from backend.eeg_engine.features.extractor import extract_window_features

    raw = load_recording("recording.edf", recording_id="rec-001")
    report = RecordingValidator().validate(raw)
    if not report.ok:
        raise ValueError(report.errors)
    result = PreprocessingPipeline().run(raw, PreprocessConfig())
    for window in result.windows:
        features = extract_window_features(window, result.sfreq)
"""

from __future__ import annotations

__version__ = "0.1.0"

# Lazily expose the most used entry points without importing TensorFlow/MNE at
# package import time (keeps ``import backend.eeg_engine`` light).
__all__ = ["__version__"]
