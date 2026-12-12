"""Prediction and model-registry endpoints.

Contracts for Member 2/3:
* ``POST /api/predict`` returns a prediction payload containing
  ``prediction_id``, ``recording_id``, ``predicted_class``, ``class_scores``,
  ``model_id``, ``model_version``, ``timestamp``, ``review_status``,
  ``limitations`` and ``research_only``.
* ``GET /api/predictions/{prediction_id}`` retrieves a stored prediction.
* ``GET /api/models`` lists registered, versioned models.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException

from ..inference.model_registry import ModelRegistry
from ..inference.predictor import Predictor
from ..schemas import ModelsResponse, PredictRequest, PredictionPayload
from ..storage import Store

router = APIRouter(tags=["predictions"])


def _get_predictor() -> Predictor:
    return Predictor(registry=ModelRegistry(), store=Store())


def _resolve_model(registry: ModelRegistry, model_id: Optional[str], task: Optional[str]):
    if model_id:
        try:
            return registry.get(model_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
    if task:
        record = registry.default_for_task(task)
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"No active model registered for task '{task}'",
            )
        return record
    active = registry.list_models(status="active")
    if len(active) == 1:
        return active[0]
    raise HTTPException(
        status_code=400,
        detail="model_id or task is required when more than one model is registered",
    )


@router.post("/api/predict", response_model=PredictionPayload)
def predict(request: PredictRequest) -> Dict[str, Any]:
    """Predict a research class for a preprocessed recording."""
    store = Store()
    registry = ModelRegistry()
    predictor = Predictor(registry=registry, store=store)
    record = _resolve_model(registry, request.model_id, request.task)

    try:
        windows, sfreq, _meta = store.load_windows(request.recording_id)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"Recording {request.recording_id} has no preprocessed windows: {exc}",
        )

    try:
        result = predictor.predict_windows(
            record.model_id, windows, sfreq, recording_id=request.recording_id
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=f"Prediction failed: {exc}")

    result.recording_id = request.recording_id
    if request.save:
        store.save_prediction(result.prediction_id, result.to_dict())
    return result.to_dict()


@router.get("/api/predictions/{prediction_id}", response_model=PredictionPayload)
def get_prediction(prediction_id: str) -> Dict[str, Any]:
    """Retrieve a stored prediction by id."""
    try:
        return Store().load_prediction(prediction_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/api/predictions")
def list_predictions(recording_id: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
    """List stored predictions, optionally filtered by recording."""
    return {"predictions": Store().list_predictions(recording_id)}


@router.get("/api/models", response_model=ModelsResponse)
def list_models(task: Optional[str] = None, status: Optional[str] = "active") -> ModelsResponse:
    """List registered models (versioned)."""
    registry = ModelRegistry()
    records = registry.list_models(task=task, status=status)
    models = []
    for record in records:
        data = record.to_dict()
        data.pop("preprocess_params", None)
        models.append(data)
    return ModelsResponse(models=models, count=len(models))


@router.get("/api/models/{model_id}")
def get_model(model_id: str) -> Dict[str, Any]:
    """Return one model's registry entry."""
    try:
        return ModelRegistry().get(model_id).to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
