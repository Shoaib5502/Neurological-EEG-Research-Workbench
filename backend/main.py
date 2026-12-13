"""Member 2 security and Neuro Vault API entry point.

Run with ``uvicorn backend.main:app --host 0.0.0.0 --port 8000``.
The separate EEG-processing API remains available as ``backend.app:app`` and
is launched by ``python -m backend.eeg_main``; see its API contract for scope.
"""
from contextlib import asynccontextmanager
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from backend.database.db import init_db, SessionLocal
from backend.security.authentication import bootstrap_admin
from backend.routes.auth_routes import router as auth_router
from backend.routes.patient_routes import router as patient_router
from backend.routes.vault_routes import router as vault_router
from backend.routes.federated_routes import router as federated_router
from backend.routes.security_routes import router as security_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("AUTO_CREATE_SCHEMA", "true").lower() == "true":
        init_db()
    db = SessionLocal()
    try:
        bootstrap_admin(db)
        db.commit()
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Neurological EEG Research Workbench — Security API", version="0.1.0",
                  description="Research-only security, patient and Neuro Vault API. Not a medical device.",
                  lifespan=lifespan)
    app.include_router(auth_router)
    app.include_router(patient_router)
    app.include_router(vault_router)
    app.include_router(federated_router)
    app.include_router(security_router)

    @app.middleware("http")
    async def request_size_limit(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > 2_000_000:
                    return JSONResponse({"detail": "Request body exceeds 2 MB limit"}, status_code=413)
            except ValueError:
                return JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
        return await call_next(request)

    @app.get("/health", tags=["system"])
    def health():
        return {"status": "ok", "purpose": "research prototype only"}
    return app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.getenv("API_HOST", "0.0.0.0"), port=int(os.getenv("API_PORT", "8000")))
