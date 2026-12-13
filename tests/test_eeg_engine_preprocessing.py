"""Preprocessing tests: filtering, bad channels, segmentation, pipeline."""

from __future__ import annotations

import numpy as np
import pytest
from helpers_eeg import make_raw

from backend.eeg_engine.config import PreprocessConfig
from backend.eeg_engine.preprocessing.artifact_removal import detect_bad_channels
from backend.eeg_engine.preprocessing.filtering import (
    apply_bandpass,
    apply_notch,
    apply_resample,
    enforce_nyquist,
)
from backend.eeg_engine.preprocessing.pipeline import PreprocessingPipeline
from backend.eeg_engine.preprocessing.segmentation import segment_recording


def test_enforce_nyquist_clamps():
    assert enforce_nyquist(100.0, 256.0) == pytest.approx(100.0)
    assert enforce_nyquist(200.0, 256.0) == pytest.approx(127.0)
    with pytest.raises(ValueError):
        enforce_nyquist(10.0, 1.0)


def test_bandpass_changes_signal_and_keeps_sfreq():
    raw = make_raw(seconds=6)
    before = raw.get_data().copy()
    apply_bandpass(raw, 0.5, 40.0)
    after = raw.get_data()
    assert raw.info["sfreq"] == pytest.approx(256.0)
    assert not np.allclose(before, after)


def test_notch_and_resample():
    raw = make_raw(seconds=6)
    apply_notch(raw, 50.0)
    assert raw.info["sfreq"] == pytest.approx(256.0)
    apply_resample(raw, 128.0)
    assert raw.info["sfreq"] == pytest.approx(128.0)


def test_detect_bad_channels_flags_flat_and_high_amplitude():
    data = np.random.default_rng(0).normal(0, 20, (4, 2000))
    data[1] = 0.0  # flat
    data[2, 100:140] += 5000.0  # high amplitude burst
    report = detect_bad_channels(data, ["a", "b", "c", "d"])
    assert "b" in report.flat_channels
    assert "c" in report.high_amplitude_channels
    assert set(report.bad_channels) >= {"b", "c"}


def test_segmentation_count_and_overlap():
    data = np.zeros((2, 1280))
    windows = segment_recording(data, 128.0, window_seconds=4.0, overlap=0.5)
    # 10 s recording, 4 s windows, 2 s step -> 4 windows (0,2,4,6)
    assert len(windows) == 4
    assert windows[0].n_samples == 512
    assert windows[1].start_sample - windows[0].start_sample == 256
    assert windows[-1].stop_sample == 1280


def test_segmentation_rejects_short_recording():
    with pytest.raises(ValueError):
        segment_recording(np.zeros((2, 100)), 128.0, window_seconds=4.0)


def test_pipeline_produces_windows_and_qc():
    raw = make_raw(seconds=12)
    result = PreprocessingPipeline().run(
        raw,
        PreprocessConfig(target_sfreq=128.0, window_seconds=4.0, overlap=0.5),
        recording_id="pipe-1",
    )
    assert result.n_windows > 0
    assert result.sfreq == pytest.approx(128.0)
    assert result.n_channels == 4
    assert result.qc["n_windows"] == result.n_windows
    assert len(result.window_meta) == result.n_windows
    assert all(w.shape == (4, 512) for w in result.windows)
    assert result.params["target_sfreq"] == 128.0


def test_pipeline_flags_flat_channel_as_bad():
    raw = make_raw(seconds=8, flat_channels=(2,))
    result = PreprocessingPipeline().run(
        raw, PreprocessConfig(target_sfreq=128.0, window_seconds=4.0), recording_id="pipe-2"
    )
    assert result.bad_channels
    assert any("EEG03" in name for name in result.bad_channels)


def test_pipeline_config_validation():
    with pytest.raises(ValueError):
        PreprocessConfig(low_hz=10, high_hz=5)
    with pytest.raises(ValueError):
        PreprocessConfig(overlap=1.0)
