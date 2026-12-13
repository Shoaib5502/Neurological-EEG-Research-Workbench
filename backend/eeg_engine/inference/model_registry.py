"""Model registry and versioning.

The registry is a JSON document (default ``outputs/eeg_engine/registry.json``)
that maps a stable ``model_id`` to a versioned artifact, its task, class list,
feature/input schema, metrics, creation time, status and limitations.

Contract consumed by Member 2 (database/Neuro Vault) and Member 3 (frontend):

* ``model_id`` is the stable identifier used by ``GET /api/models`` and
  ``POST /api/predict``.
* ``version`` changes whenever the artifact or schema changes.
* ``classes`` defines the exact order of ``class_scores`` values.
* ``status`` is ``active`` or ``archived``; only ``active`` models are used by
  default.
* ``limitations`` and ``research_only=True`` must be surfaced with any
  prediction.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from ..config import STANDARD_LIMITATIONS

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REGISTRY_PATH = REPO_ROOT / "outputs" / "eeg_engine" / "registry.json"


def _default_registry_path() -> Path:
    """Allow deployments/tests to redirect the registry via environment variable."""
    override = os.environ.get("EEG_ENGINE_REGISTRY_PATH")
    return Path(override) if override else DEFAULT_REGISTRY_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ModelRecord:
    """One versioned model entry."""

    model_id: str
    version: str
    task: str
    model_type: str  # 'classical' | 'deep'
    framework: str  # 'sklearn' | 'keras'
    classes: List[str]
    artifact_path: str
    created_at: str
    status: str = "active"
    feature_columns: Optional[List[str]] = None
    input_shape: Optional[List[int]] = None
    metrics: Dict = field(default_factory=dict)
    preprocess_params: Dict = field(default_factory=dict)
    limitations: List[str] = field(default_factory=lambda: list(STANDARD_LIMITATIONS))
    research_only: bool = True
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "ModelRecord":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in (data or {}).items() if k in known})


class ModelRegistry:
    """JSON-backed model registry.

    Parameters
    ----------
    path:
        Path to the registry JSON. Defaults to
        ``outputs/eeg_engine/registry.json`` inside the repository.
    """

    def __init__(self, path: Optional[str | Path] = None):
        self.path = Path(path) if path is not None else _default_registry_path()
        self._records: Optional[List[ModelRecord]] = None

    # -- persistence ---------------------------------------------------------
    def load(self, force: bool = False) -> List[ModelRecord]:
        if self._records is not None and not force:
            return list(self._records)
        if not self.path.exists():
            self._records = []
            return []
        try:
            data = json.loads(self.path.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError(f"Corrupt model registry {self.path}: {exc}") from exc
        records = [ModelRecord.from_dict(item) for item in data.get("models", [])]
        self._records = records
        return list(records)

    def _save(self, records: List[ModelRecord]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "updated_at": _utc_now(),
            "models": [record.to_dict() for record in records],
        }
        # Atomic write to avoid a torn registry if the process is interrupted.
        fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(payload, handle, indent=2, default=str)
            os.replace(tmp_name, self.path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        self._records = list(records)

    # -- operations ----------------------------------------------------------
    def register(self, record: ModelRecord) -> ModelRecord:
        records = self.load(force=True)
        # A model_id must be unique; re-registering creates a new version entry.
        if any(r.model_id == record.model_id and r.version == record.version for r in records):
            raise ValueError(f"Model {record.model_id} version {record.version} already registered")
        records.append(record)
        self._save(records)
        return record

    def list_models(self, task: Optional[str] = None, status: Optional[str] = None) -> List[ModelRecord]:
        records = self.load()
        if task is not None:
            records = [r for r in records if r.task == task]
        if status is not None:
            records = [r for r in records if r.status == status]
        return records

    def get(self, model_id: str) -> ModelRecord:
        matches = [r for r in self.load() if r.model_id == model_id]
        if not matches:
            raise KeyError(f"Unknown model_id: {model_id}")
        active = [r for r in matches if r.status == "active"]
        return active[0] if active else matches[-1]

    def default_for_task(self, task: str) -> Optional[ModelRecord]:
        matches = [r for r in self.list_models(status="active") if r.task == task]
        if not matches:
            return None
        return sorted(matches, key=lambda r: r.created_at)[-1]

    def archive(self, model_id: str, version: Optional[str] = None) -> None:
        records = self.load(force=True)
        changed = False
        for record in records:
            if record.model_id == model_id and (version is None or record.version == version):
                record.status = "archived"
                changed = True
        if not changed:
            raise KeyError(f"Unknown model_id/version: {model_id}/{version}")
        self._save(records)

    def resolve_artifact(self, record: ModelRecord) -> Path:
        """Resolve the artifact path relative to the registry directory."""
        artifact = Path(record.artifact_path)
        if not artifact.is_absolute():
            artifact = self.path.parent / artifact
        return artifact
