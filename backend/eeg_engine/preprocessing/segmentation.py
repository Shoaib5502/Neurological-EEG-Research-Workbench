"""Segment preprocessed EEG into fixed-length, possibly overlapping windows."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import numpy as np


@dataclass
class Window:
    """A single analysis window in sample coordinates."""

    index: int
    start_sample: int
    stop_sample: int
    start_seconds: float
    stop_seconds: float

    @property
    def n_samples(self) -> int:
        return self.stop_sample - self.start_sample

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "start_sample": self.start_sample,
            "stop_sample": self.stop_sample,
            "start_seconds": self.start_seconds,
            "stop_seconds": self.stop_seconds,
            "n_samples": self.n_samples,
        }


def segment_recording(
    data: np.ndarray,
    sfreq: float,
    window_seconds: float = 4.0,
    overlap: float = 0.5,
    max_windows: Optional[int] = None,
) -> List[Window]:
    """Return non-empty window boundaries covering ``data``.

    Parameters
    ----------
    data:
        ``(n_channels, n_samples)`` array.
    sfreq:
        Sampling frequency in Hz.
    window_seconds:
        Window length in seconds.
    overlap:
        Fractional overlap in ``[0, 1)``.
    max_windows:
        Optional cap on the number of windows (protects memory for long
        recordings). Windows are taken from the start of the recording.

    Raises
    ------
    ValueError
        If the recording is shorter than one window or parameters are invalid.
    """
    if data.ndim != 2:
        raise ValueError(f"Expected 2-D (channels x samples) data; got shape {data.shape}")
    if sfreq <= 0:
        raise ValueError(f"sfreq must be positive; got {sfreq}")
    if window_seconds <= 0:
        raise ValueError("window_seconds must be > 0")
    if not 0.0 <= overlap < 1.0:
        raise ValueError("overlap must be in [0, 1)")

    n_samples = data.shape[1]
    window_n = int(round(window_seconds * sfreq))
    if window_n < 8:
        raise ValueError(
            f"Window length {window_n} samples is too short for feature extraction (>= 8 required)"
        )
    if n_samples < window_n:
        raise ValueError(
            f"Recording has {n_samples} samples, shorter than one {window_seconds}s "
            f"window ({window_n} samples at {sfreq} Hz)"
        )
    step = max(1, int(round(window_n * (1.0 - overlap))))
    starts = list(range(0, n_samples - window_n + 1, step))
    # Ensure the final samples are covered when the step does not divide evenly.
    last_start = n_samples - window_n
    if starts[-1] != last_start:
        starts.append(last_start)
    if max_windows is not None and max_windows > 0:
        if len(starts) > max_windows:
            starts = starts[:max_windows]
    windows = []
    for index, start in enumerate(starts):
        stop = start + window_n
        windows.append(
            Window(
                index=index,
                start_sample=int(start),
                stop_sample=int(stop),
                start_seconds=float(start / sfreq),
                stop_seconds=float(stop / sfreq),
            )
        )
    return windows


def extract_window_arrays(data: np.ndarray, windows: List[Window]) -> List[np.ndarray]:
    """Slice ``data`` into window arrays."""
    return [np.asarray(data[:, w.start_sample:w.stop_sample], dtype=np.float64) for w in windows]
