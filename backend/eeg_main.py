"""Development entry point for the separate EEG processing API.

For production data use, first integrate its file store with the security API,
patient ownership, encryption, and audited access controls. See docs/API_CONTRACT.md.
"""
from __future__ import annotations
import os
import uvicorn


def main() -> None:
    uvicorn.run("backend.app:app", host=os.environ.get("EEG_API_HOST", "0.0.0.0"),
                port=int(os.environ.get("PORT", os.environ.get("EEG_API_PORT", "8000"))),
                log_level="info")


if __name__ == "__main__":
    main()
