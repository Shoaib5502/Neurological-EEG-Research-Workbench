"""FastAPI application for the EEG processing and classification engine.

Run with::

    uvicorn backend.app:app --host 0.0.0.0 --port 8000

or ``python backend/main.py``. The app is a research prototype: every endpoint
is documented as non-clinical and predictions carry limitations and a review
status. See ``docs/API_CONTRACT.md``.
"""

from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .eeg_engine import __version__
from .eeg_engine.routes import eeg_routes, prediction_routes

DESCRIPTION = """
EEG processing and AI classification engine for the Neurological EEG Research
Workbench.

**Research prototype only — not a medical device.** No endpoint may be used for
diagnosis, screening, triage, treatment or patient-care decisions. Predictions
are associational model outputs and carry limitations and a review status.
"""


def create_app() -> FastAPI:
    app = FastAPI(
        title="Neurological EEG Research Workbench — EEG Engine API",
        description=DESCRIPTION,
        version=__version__,
        license_info={"name": "See LICENSE"},
    )

    # The frontend (Member 3) may be served from a different origin. Credentials
    # are not used by this prototype; restrict origins in production.
    allowed_origins = os.environ.get("EEG_API_CORS_ORIGINS", "*").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in allowed_origins] or ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(eeg_routes.router)
    app.include_router(prediction_routes.router)

    @app.exception_handler(ValueError)
    async def _value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        return {
            "status": "ok",
            "service": "eeg-engine",
            "version": __version__,
            "research_only": True,
            "medical_device": False,
        }

    @app.get("/api", tags=["meta"])
    def api_info() -> dict:
        return {
            "service": "eeg-engine",
            "version": __version__,
            "endpoints": {
                "upload": "POST /api/eeg/upload",
                "preprocess": "POST /api/eeg/preprocess",
                "predict": "POST /api/predict",
                "prediction": "GET /api/predictions/{prediction_id}",
                "models": "GET /api/models",
                "recordings": "GET /api/eeg/recordings",
            },
            "research_only": True,
        }

    return app


app = create_app()
