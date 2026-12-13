"""EEG file loading via MNE-Python.

Supported formats: EDF, BDF, BrainVision (.vhdr), EEGLAB (.set) and FIF.
Every loader preloads data and raises a descriptive error for unsupported or
unreadable files. Invalid recordings are never silently accepted.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Callable, Dict

from ..config import SUPPORTED_EXTENSIONS

# Reader registry. Values are callables taking (path, **kwargs) and returning an
# MNE Raw object. Kept as a module-level dict so callers can introspect support.
SUPPORTED_READERS: Dict[str, Callable] = {}


def _register() -> None:
    try:
        import mne
    except Exception as exc:  # pragma: no cover - import error is surfaced later
        raise ImportError(
            "MNE-Python is required for EEG ingestion. Install with `pip install mne`."
        ) from exc

    def _read_edf(path, **kwargs):
        return mne.io.read_raw_edf(path, **kwargs)

    def _read_bdf(path, **kwargs):
        return mne.io.read_raw_bdf(path, **kwargs)

    def _read_brainvision(path, **kwargs):
        return mne.io.read_raw_brainvision(path, **kwargs)

    def _read_eeglab(path, **kwargs):
        return mne.io.read_raw_eeglab(path, **kwargs)

    def _read_fif(path, **kwargs):
        return mne.io.read_raw_fif(path, **kwargs)

    SUPPORTED_READERS.update(
        {
            ".edf": _read_edf,
            ".bdf": _read_bdf,
            ".vhdr": _read_brainvision,
            ".set": _read_eeglab,
            ".fif": _read_fif,
        }
    )


_register()


def reader_for_path(path: str | Path) -> Callable:
    """Return the MNE reader callable for ``path``.

    Raises
    ------
    ValueError
        If the extension is unsupported.
    """
    ext = Path(path).suffix.lower()
    reader = SUPPORTED_READERS.get(ext)
    if reader is None:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported EEG format '{ext}' for {path}. Supported: {supported}"
        )
    return reader


def read_raw_eeg(path: str | Path, preload: bool = True, verbose: str = "ERROR"):
    """Read an EEG file into an MNE Raw object.

    Parameters
    ----------
    path:
        Path to an EDF/BDF/BrainVision/EEGLAB/FIF file.
    preload:
        Load all samples into memory (required for preprocessing).
    verbose:
        MNE verbosity level.

    Raises
    ------
    ValueError
        For unsupported formats.
    FileNotFoundError
        If the file does not exist.
    Exception
        Propagated from MNE with the original message for corrupt files.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"EEG file not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")
    reader = reader_for_path(file_path)
    try:
        return reader(str(file_path), preload=preload, verbose=verbose)
    except ValueError:
        raise
    except Exception as exc:  # MNE raises many exception types for bad files
        raise ValueError(f"Could not read EEG file {file_path}: {exc}") from exc


def load_recording(
    path: str | Path,
    recording_id: str | None = None,
    preload: bool = True,
    verbose: str = "ERROR",
):
    """Load a recording and attach a stable ``recording_id``.

    The id is stored on the Raw object's ``info['description']`` and returned
    alongside the object so callers do not need to re-open the file.
    """
    raw = read_raw_eeg(path, preload=preload, verbose=verbose)
    if recording_id is None:
        recording_id = f"rec-{uuid.uuid4().hex[:12]}"
    try:
        raw.info["description"] = str(recording_id)
    except Exception:  # pragma: no cover - info is always a dict in MNE
        pass
    return raw, recording_id
