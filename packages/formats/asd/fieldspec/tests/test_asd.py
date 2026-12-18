"""Tests for the ASD FieldSpec plugin."""

from __future__ import annotations

import struct

import numpy as np
import pytest
from fixtures_gen.asd import _spectrum, build_asd
from spectra_io_asd import read_asd


@pytest.mark.parametrize("version", [1, 6, 7, 8])
def test_asd_revisions(tmp_path, version):
    path = tmp_path / f"rev{version}.asd"
    path.write_bytes(build_asd(version=version, channels=16))

    dataset = read_asd(path)

    assert dataset.n_points == 16
    assert dataset.metadata["asd.version"] == version
    assert dataset.sample is not None
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == 400.0
    if version >= 2:
        assert dataset.reference is not None
        assert dataset.reference.name == "white_reference"
    if version >= 7:
        calibration = dataset.get_signal(name="calibration_absolute")
        assert calibration.role == "reference"
        assert calibration.values.shape == (16,)
        assert np.allclose(calibration.values, _spectrum(16, 2))
        assert dataset.metadata["asd.calibration_series"] == ["calibration_absolute"]


def test_asd_fixture_uses_vendor_header_values(tmp_path):
    raw = build_asd(version=7, channels=16)
    assert struct.unpack_from("<L", raw, 3 + 387)[0] == 17
    assert struct.unpack_from("<h", raw, 484 + 16 * 8)[0] == -1

    path = tmp_path / "rev7.asd"
    path.write_bytes(raw)

    dataset = read_asd(path)

    assert dataset.metadata["asd.integration_ms"] == 17
