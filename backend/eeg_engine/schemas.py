"""Pydantic request/response contracts.

These schemas are the integration surface for Member 2 (database / Neuro Vault)
and Member 3 (frontend). Field names are stable; see ``docs/API_CONTRACT.md``.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    recording_id: str
    status: str
    message: str
    metadata: Dict[str, Any]
    validation: Dict[str, Any]


class PreprocessRequest(BaseModel):
    recording_id: str
    # Optional overrides of PreprocessConfig. Unknown keys are ignored.
    low_hz: Optional[float] = None
    high_hz: Optional[float] = None
    notch_hz: Optional[float] = None
    target_sfreq: Optional[float] = None
    window_seconds: Optional[float] = None
    overlap: Optional[float] = None
    detrend: Optional[bool] = None
    max_windows: Optional[int] = None
    ica_enabled: Optional[bool] = None
    ica_n_components: Optional[int] = None
    bad_channel_detection: Optional[bool] = None
    interpolate_bad_channels: Optional[bool] = None
    resample_method: Optional[str] = None


class PreprocessResponse(BaseModel):
    recording_id: str
    status: str
    sfreq: float
    n_channels: int
    channel_names: List[str]
    duration_seconds: float
    n_windows: int
    qc: Dict[str, Any]
    bad_channels: List[str]
    ica: Dict[str, Any]
    warnings: List[str]
    params: Dict[str, Any]
    message: str = ""


class PredictRequest(BaseModel):
    recording_id: str
    model_id: Optional[str] = None
    task: Optional[str] = None
    save: bool = True


class PredictionPayload(BaseModel):
    prediction_id: str
    recording_id: str
    predicted_class: str
    class_scores: Dict[str, float]
    model_id: str
    model_version: str
    model_type: str
    timestamp: str
    review_status: str
    limitations: List[str]
    research_only: bool = True
    per_window: List[Dict[str, Any]] = Field(default_factory=list)
    qc: Dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class ModelInfo(BaseModel):
    model_id: str
    version: str
    task: str
    model_type: str
    framework: str
    classes: List[str]
    status: str
    created_at: str
    feature_columns: Optional[List[str]] = None
    input_shape: Optional[List[int]] = None
    metrics: Dict[str, Any] = Field(default_factory=dict)
    limitations: List[str] = Field(default_factory=list)
    research_only: bool = True
    artifact_path: str = ""


class ModelsResponse(BaseModel):
    models: List[ModelInfo]
    count: int


class MessageResponse(BaseModel):
    detail: str
