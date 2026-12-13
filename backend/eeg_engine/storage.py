"""Filesystem storage for uploads, preprocessing output and predictions.

Layout (all under the repository ``data/`` tree, which is git-ignored)::

    data/uploads/<recording_id>.<ext>          raw uploaded recording
    data/uploads/<recording_id>.metadata.json  validation/metadata report
    data/processed/<recording_id>/windows.npy  segmented windows (channels x time)
    data/processed/<recording_id>/windows.meta.json
    data/processed/<recording_id>/preprocess_report.json
    data/predictions/<prediction_id>.json      prediction responses

The store is intentionally simple and dependency-free so Member 2 can replace
it with database/Neuro Vault persistence behind the same method names.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .config import SUPPORTED_EXTENSIONS

# storage.py lives at <repo>/backend/eeg_engine/storage.py -> parents[2] is the repo.
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = REPO_ROOT / "data"


def _default_data_root() -> Path:
    """Allow deployments/tests to redirect storage via environment variable."""
    override = os.environ.get("EEG_ENGINE_DATA_DIR")
    return Path(override) if override else DEFAULT_DATA_ROOT

_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")


def new_recording_id() -> str:
    return f"rec-{uuid.uuid4().hex[:12]}"


def new_prediction_id() -> str:
    return f"pred-{uuid.uuid4().hex[:12]}"


def _safe_id(value: str) -> str:
    cleaned = _SAFE_ID.sub("-", str(value)).strip("-")
    return cleaned or "unknown"


class Store:
    """Local filesystem store for the EEG engine."""

    def __init__(self, root: Optional[str | Path] = None):
        self.root = Path(root) if root is not None else _default_data_root()
        self.uploads_dir = self.root / "uploads"
        self.processed_dir = self.root / "processed"
        self.predictions_dir = self.root / "predictions"
        for directory in (self.uploads_dir, self.processed_dir, self.predictions_dir):
            directory.mkdir(parents=True, exist_ok=True)

    # -- uploads -------------------------------------------------------------
    def save_upload(self, recording_id: str, filename: str, content: bytes) -> Path:
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported upload extension '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
            )
        recording_id = _safe_id(recording_id)
        destination = self.uploads_dir / f"{recording_id}{ext}"
        destination.write_bytes(content)
        return destination

    def upload_path(self, recording_id: str) -> Optional[Path]:
        recording_id = _safe_id(recording_id)
        for ext in SUPPORTED_EXTENSIONS:
            candidate = self.uploads_dir / f"{recording_id}{ext}"
            if candidate.exists():
                return candidate
        return None

    def save_metadata(self, recording_id: str, metadata: Dict) -> Path:
        recording_id = _safe_id(recording_id)
        path = self.uploads_dir / f"{recording_id}.metadata.json"
        _atomic_json(path, metadata)
        return path

    def load_metadata(self, recording_id: str) -> Dict:
        path = self.uploads_dir / f"{_safe_id(recording_id)}.metadata.json"
        if not path.exists():
            raise FileNotFoundError(f"No metadata for recording {recording_id}")
        return json.loads(path.read_text())

    # -- preprocessing -------------------------------------------------------
    def save_preprocess_result(self, recording_id: str, result) -> Dict[str, Path]:
        recording_id = _safe_id(recording_id)
        directory = self.processed_dir / recording_id
        directory.mkdir(parents=True, exist_ok=True)
        windows = np.asarray(result.windows, dtype=np.float32)
        windows_path = directory / "windows.npy"
        if windows.size:
            np.save(windows_path, windows)
        meta_path = directory / "windows.meta.json"
        _atomic_json(meta_path, list(result.window_meta))
        report_path = directory / "preprocess_report.json"
        _atomic_json(report_path, result.to_dict(include_windows=False))
        return {"windows": windows_path, "meta": meta_path, "report": report_path}

    def load_windows(self, recording_id: str) -> Tuple[np.ndarray, float, List[dict]]:
        recording_id = _safe_id(recording_id)
        directory = self.processed_dir / recording_id
        windows_path = directory / "windows.npy"
        meta_path = directory / "windows.meta.json"
        report_path = directory / "preprocess_report.json"
        if not windows_path.exists():
            raise FileNotFoundError(f"No preprocessed windows for recording {recording_id}")
        windows = np.load(windows_path)
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else []
        sfreq = float(result_sfreq(report_path))
        return windows, sfreq, meta

    def preprocess_report(self, recording_id: str) -> Dict:
        path = self.processed_dir / _safe_id(recording_id) / "preprocess_report.json"
        if not path.exists():
            raise FileNotFoundError(f"No preprocessing report for recording {recording_id}")
        return json.loads(path.read_text())

    # -- predictions ---------------------------------------------------------
    def save_prediction(self, prediction_id: str, payload: Dict) -> Path:
        prediction_id = _safe_id(prediction_id)
        path = self.predictions_dir / f"{prediction_id}.json"
        _atomic_json(path, payload)
        return path

    def load_prediction(self, prediction_id: str) -> Dict:
        path = self.predictions_dir / f"{_safe_id(prediction_id)}.json"
        if not path.exists():
            raise FileNotFoundError(f"Unknown prediction_id: {prediction_id}")
        return json.loads(path.read_text())

    def list_predictions(self, recording_id: Optional[str] = None) -> List[Dict]:
        records = []
        for path in sorted(self.predictions_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text())
            except json.JSONDecodeError:
                continue
            if recording_id is None or payload.get("recording_id") == recording_id:
                records.append(payload)
        return records

    def list_recordings(self) -> List[str]:
        ids = set()
        for path in self.uploads_dir.glob("*.metadata.json"):
            ids.add(path.stem[: -len(".metadata")])
        return sorted(ids)


def result_sfreq(report_path: Path) -> float:
    if not report_path.exists():
        raise FileNotFoundError(f"No preprocessing report at {report_path}")
    report = json.loads(report_path.read_text())
    return float(report.get("sfreq", 0.0))


def _atomic_json(path: Path, payload: Dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(payload, handle, indent=2, default=_json_default)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _json_default(value):
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
