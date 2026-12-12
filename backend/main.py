"""Uvicorn entrypoint for the EEG engine API.

Usage::

    python backend/main.py                 # 0.0.0.0:8000
    PORT=8080 python backend/main.py       # custom port
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow both `python backend/main.py` and `python -m backend.main`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402

from backend.app import app  # noqa: E402


def main() -> None:
    host = os.environ.get("EEG_API_HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", os.environ.get("EEG_API_PORT", "8000")))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
