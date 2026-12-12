"""Ingestion tests: format loading, validation and metadata."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from helpers_eeg import make_raw, write_brainvision, write_edf, write_fif

from backend.eeg_engine.ingestion.loader import load_recording, reader_for_path
from backend.eeg_engine.ingestion.validation import RecordingValidator, ValidationConfig


def test_reader_for_unsupported_extension():
    with pytest.raises(ValueError):
        reader_for_path("recording.txt")


def test_load_edf_and_fif(tmp_path):
    pytest.importorskip("edfio")
    raw = make_raw()
    edf = write_edf(tmp_path / "rec.edf", raw)
    fif = write_fif(tmp_path / "rec.fif", raw)
    for path in (edf, fif):
        loaded, rid = load_recording(path, recording_id="rec-x")
        assert rid == "rec-x"
        assert loaded.info["sfreq"] == pytest.approx(256.0)
        assert loaded.n_times > 0


def test_load_brainvision(tmp_path):
    pytest.importorskip("pybv")
    raw = make_raw()
    vhdr = write_brainvision(tmp_path / "rec", raw)
    loaded, _ = load_recording(vhdr, recording_id="rec-bv")
    assert loaded.info["sfreq"] == pytest.approx(256.0)
    assert len(loaded.ch_names) == 4


def test_load_missing_and_corrupt(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_recording(tmp_path / "missing.edf")
    corrupt = tmp_path / "corrupt.edf"
    corrupt.write_bytes(b"not an eeg file")
    with pytest.raises(ValueError):
        load_recording(corrupt)


def test_validation_accepts_good_recording(tmp_path):
    raw = make_raw()
    path = write_edf(tmp_path / "good.edf", raw)
    report = RecordingValidator().validate(raw, recording_id="r1", path=path, subject_id="sub-01")
    assert report.ok
    assert report.errors == []
    assert report.metadata.sfreq == pytest.approx(256.0)
    assert report.metadata.n_eeg_channels == 4
    assert report.metadata.subject_id == "sub-01"
    assert report.metadata.subject_id_source == "caller"


def test_validation_rejects_short_recording():
    raw = make_raw(seconds=1.0)
    report = RecordingValidator().validate(raw, recording_id="r2")
    assert not report.ok
    assert any("too short" in error for error in report.errors)


def test_validation_rejects_flat_channel():
    raw = make_raw(flat_channels=(1,))
    report = RecordingValidator().validate(raw, recording_id="r3")
    assert not report.ok
    assert any("Flat" in error for error in report.errors)


def test_validation_rejects_nonfinite_samples():
    raw = make_raw(nan_indices=(5, 6, 7))
    report = RecordingValidator().validate(raw, recording_id="r4")
    assert not report.ok
    assert any("Non-finite" in error for error in report.errors)


def test_validation_expected_sfreq_mismatch():
    raw = make_raw(sfreq=256.0)
    config = ValidationConfig(expected_sfreq=128.0)
    report = RecordingValidator(config).validate(raw, recording_id="r5")
    assert not report.ok
    assert any("Sampling frequency" in error for error in report.errors)


def test_validation_expected_channel_mismatch():
    raw = make_raw()
    config = ValidationConfig(expected_channels=["F3", "F4"])
    report = RecordingValidator(config).validate(raw, recording_id="r6")
    assert not report.ok
    assert any("Missing expected EEG channels" in error for error in report.errors)


def test_metadata_inference_is_conservative():
    from backend.eeg_engine.ingestion.recording_metadata import infer_subject_id

    assert infer_subject_id("/data/ds004584/sub-01/eeg/sub-01_task-rest_eeg.vhdr") == "sub-01"
    assert infer_subject_id("/data/chbmit/chb01/chb01_01.edf", "chbmit") == "chb01"
    # No silent identity inference for arbitrary filenames.
    assert infer_subject_id("/data/unknown/recording.edf") is None
