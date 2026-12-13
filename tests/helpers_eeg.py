"""Shared fixtures/helpers for EEG engine tests (not collected by pytest)."""

from __future__ import annotations

import numpy as np


def make_raw(
    n_channels: int = 4,
    sfreq: float = 256.0,
    seconds: float = 12.0,
    seed: int = 0,
    alpha_hz: float = 10.0,
    flat_channels: tuple[int, ...] = (),
    nan_indices: tuple[int, ...] = (),
):
    """Create an MNE RawArray with realistic microvolt EEG in Volts."""
    rng = np.random.default_rng(seed)
    n = int(round(seconds * sfreq))
    t = np.arange(n) / sfreq
    names = [f"EEG{i+1:02d}" for i in range(n_channels)]
    data = np.zeros((n_channels, n), dtype=np.float64)
    for ch in range(n_channels):
        signal = 30 * np.sin(2 * np.pi * alpha_hz * t + rng.uniform(0, 2 * np.pi))
        signal += 12 * np.sin(2 * np.pi * 6 * t + rng.uniform(0, 2 * np.pi))
        signal += rng.normal(0, 4.0, n)
        data[ch] = signal
    for ch in flat_channels:
        data[ch] = 0.0
    if nan_indices:
        data[0, list(nan_indices)] = np.nan
    # MNE RawArray expects Volts; our amplitudes are microvolts.
    return __import__("mne").io.RawArray(data * 1e-6, __import__("mne").create_info(names, sfreq, "eeg"))


def write_edf(path, raw) -> str:
    import mne

    mne.export.export_raw(str(path), raw, fmt="edf", overwrite=True)
    return str(path)


def write_fif(path, raw) -> str:
    raw.save(str(path), overwrite=True)
    return str(path)


def write_brainvision(path_stem, raw) -> str:
    """Write a BrainVision header + data + marker set; returns the .vhdr path."""
    import mne

    path_stem = str(path_stem)
    mne.export.export_raw(path_stem + ".vhdr", raw, fmt="brainvision", overwrite=True)
    return path_stem + ".vhdr"
