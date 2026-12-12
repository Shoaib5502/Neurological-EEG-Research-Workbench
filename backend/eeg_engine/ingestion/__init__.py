"""EEG ingestion: format loading, validation and recording metadata."""

from __future__ import annotations

from .loader import SUPPORTED_READERS, load_recording, read_raw_eeg, reader_for_path
from .recording_metadata import RecordingMetadata
from .validation import RecordingValidator, ValidationReport

__all__ = [
    "SUPPORTED_READERS",
    "load_recording",
    "read_raw_eeg",
    "reader_for_path",
    "RecordingMetadata",
    "RecordingValidator",
    "ValidationReport",
]
