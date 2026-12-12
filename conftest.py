"""Pytest path setup.

Ensures ``import backend.eeg_engine`` works when running ``pytest`` from the
repository root without installing the package.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for candidate in (ROOT, ROOT / "backend"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
