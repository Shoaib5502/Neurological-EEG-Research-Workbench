"""Recording metadata extraction.

Metadata is deliberately descriptive. It captures what is known about a
recording (identifiers supplied by the caller, acquisition settings read from
the file, and derived quality indicators) without inferring clinical meaning.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """Return a SHA-256 digest for a file (used for provenance/auditing)."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_json(value: Any) -> Any:
    """Convert MNE/numpy values into JSON-serialisable primitives."""
    try:
        import numpy as np

        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, np.ndarray):
            return value.tolist()
    except Exception:  # pragma: no cover - numpy always available in practice
        pass
    if isinstance(value, Path):
        return str(value)
    return value


@dataclass
class RecordingMetadata:
    """Descriptive metadata for one EEG recording.

    ``subject_id``/``participant_id``/``label`` are supplied by the caller and
    are never guessed from filenames except through the explicit manifest
    builder. ``label`` is a *research* label, not a diagnosis.
    """

    recording_id: str
    file_name: str
    file_path: str
    file_format: str
    file_size_bytes: int
    file_sha256: str
    sfreq: float
    n_channels: int
    n_eeg_channels: int
    channel_names: List[str]
    eeg_channel_names: List[str]
    duration_seconds: float
    n_samples: int
    subject_id: Optional[str] = None
    participant_id: Optional[str] = None
    dataset_id: Optional[str] = None
    label: Optional[str] = None
    subject_id_source: str = "caller"
    meas_date: Optional[str] = None
    line_noise_hz: Optional[float] = None
    reference: Optional[str] = None
    channel_types: Dict[str, str] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    qc: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return _clean(asdict(self))

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)


def _clean(data: dict) -> dict:
    """Recursively replace numpy scalars/arrays with JSON-safe values."""
    out: Dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            out[key] = _clean(value)
        elif isinstance(value, (list, tuple)):
            out[key] = [_safe_json(v) for v in value]
        else:
            out[key] = _safe_json(value)
    return out


def infer_subject_id(path: str | Path, dataset_id: Optional[str] = None) -> Optional[str]:
    """Infer a subject identifier from a path when the caller did not supply one.

    This is intentionally conservative: it only recognises BIDS ``sub-*``
    directory segments and CHB-MIT ``chb*`` case folders. The result is marked
    with ``subject_id_source='inferred_from_path'`` so downstream code knows it
    was not authoritatively supplied. The CHB-MIT chb01/chb21 duplicate-person
    issue is *not* silently resolved here; callers must reconcile identities
    explicitly (see DATASET_AUDIT.md).
    """
    # Only directory segments are considered; a BIDS filename such as
    # ``sub-01_task-rest_eeg.vhdr`` is not a subject directory.
    parts = Path(path).parts[:-1]
    for part in reversed(parts):
        lowered = part.lower()
        if lowered.startswith("sub-"):
            return part
        if dataset_id and str(dataset_id).lower() == "chbmit" and lowered.startswith("chb"):
            return part
    return None
