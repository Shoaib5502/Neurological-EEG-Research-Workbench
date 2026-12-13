"""EEG upload and preprocessing endpoints.

Contracts for Member 3 (frontend):
* ``POST /api/eeg/upload`` accepts a multipart EEG file (EDF/BDF/BrainVision
  .vhdr/EEGLAB .set/FIF) plus optional research identifiers, and returns a
  ``recording_id`` plus a validation report.
* ``POST /api/eeg/preprocess`` runs the documented preprocessing pipeline on a
  previously uploaded recording and stores the windows for prediction.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..config import PreprocessConfig
from ..ingestion.loader import load_recording
from ..ingestion.validation import RecordingValidator
from ..preprocessing.pipeline import PreprocessingPipeline
from ..schemas import PreprocessRequest, PreprocessResponse, UploadResponse
from ..storage import Store, new_recording_id

router = APIRouter(tags=["eeg"])


@router.post("/api/eeg/upload", response_model=UploadResponse)
def upload_eeg(
    file: UploadFile = File(..., description="EEG file: .edf, .bdf, .vhdr, .set or .fif"),
    subject_id: Optional[str] = Form(None),
    participant_id: Optional[str] = Form(None),
    dataset_id: Optional[str] = Form(None),
    label: Optional[str] = Form(None),
) -> UploadResponse:
    """Validate and store an uploaded EEG recording.

    Invalid recordings are rejected with HTTP 422 and a structured validation
    report. Valid recordings receive a ``recording_id`` used by subsequent
    endpoints.
    """
    store = Store()
    filename = file.filename or "recording.edf"
    try:
        content = file.file.read()
    except Exception as exc:  # pragma: no cover - upload read failure
        raise HTTPException(status_code=400, detail=f"Could not read upload: {exc}")
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    recording_id = new_recording_id()
    try:
        path = store.save_upload(recording_id, filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc))

    try:
        raw, rid = load_recording(path, recording_id=recording_id)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not read EEG file: {exc}")

    report = RecordingValidator().validate(
        raw,
        recording_id=rid,
        path=path,
        subject_id=subject_id,
        participant_id=participant_id,
        dataset_id=dataset_id,
        label=label,
    )
    metadata_dict = report.metadata.to_dict() if report.metadata else {}
    if not report.ok:
        # Keep the file and metadata for audit, but reject the recording.
        store.save_metadata(rid, metadata_dict)
        raise HTTPException(
            status_code=422,
            detail={
                "message": "EEG recording failed validation",
                "recording_id": rid,
                "errors": report.errors,
                "checks": report.checks,
                "metadata": metadata_dict,
            },
        )

    store.save_metadata(rid, metadata_dict)
    return UploadResponse(
        recording_id=rid,
        status="validated",
        message="Recording validated and stored. Call /api/eeg/preprocess to segment it.",
        metadata=metadata_dict,
        validation={"ok": True, "warnings": report.warnings, "checks": report.checks},
    )


@router.post("/api/eeg/preprocess", response_model=PreprocessResponse)
def preprocess_eeg(request: PreprocessRequest) -> PreprocessResponse:
    """Run the reproducible preprocessing pipeline and store analysis windows."""
    store = Store()
    path = store.upload_path(request.recording_id)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown recording_id {request.recording_id}; upload it first",
        )

    metadata: Dict[str, Any] = {}
    try:
        metadata = store.load_metadata(request.recording_id)
    except FileNotFoundError:
        metadata = {}

    try:
        raw, rid = load_recording(path, recording_id=request.recording_id)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not read EEG file: {exc}")

    report = RecordingValidator().validate(
        raw,
        recording_id=rid,
        path=path,
        subject_id=metadata.get("subject_id"),
        participant_id=metadata.get("participant_id"),
        dataset_id=metadata.get("dataset_id"),
        label=metadata.get("label"),
    )
    if not report.ok:
        raise HTTPException(
            status_code=422,
            detail={"message": "Recording failed validation", "errors": report.errors},
        )

    overrides = {
        key: value
        for key, value in request.model_dump().items()
        if key != "recording_id" and value is not None
    }
    try:
        config = PreprocessConfig.from_dict(overrides)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid preprocessing parameters: {exc}")

    pipeline = PreprocessingPipeline()
    try:
        result = pipeline.run(raw, config, recording_id=request.recording_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Preprocessing failed: {exc}")

    store.save_preprocess_result(request.recording_id, result)
    return PreprocessResponse(
        recording_id=request.recording_id,
        status="preprocessed",
        sfreq=result.sfreq,
        n_channels=result.n_channels,
        channel_names=list(result.channel_names),
        duration_seconds=result.duration_seconds,
        n_windows=result.n_windows,
        qc=result.qc,
        bad_channels=list(result.bad_channels),
        ica=result.ica,
        warnings=list(result.warnings),
        params=result.params,
        message="Windows stored. Call /api/predict with this recording_id.",
    )


@router.get("/api/eeg/recordings")
def list_recordings() -> Dict[str, List[str]]:
    """List uploaded recording ids."""
    return {"recording_ids": Store().list_recordings()}


@router.get("/api/eeg/recordings/{recording_id}")
def get_recording(recording_id: str) -> Dict[str, Any]:
    """Return stored metadata and preprocessing status for a recording."""
    store = Store()
    try:
        metadata = store.load_metadata(recording_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Unknown recording_id: {recording_id}")
    try:
        report = store.preprocess_report(recording_id)
        preprocessed = True
    except FileNotFoundError:
        report = None
        preprocessed = False
    return {
        "recording_id": recording_id,
        "metadata": metadata,
        "preprocessed": preprocessed,
        "preprocess_report": report,
    }
