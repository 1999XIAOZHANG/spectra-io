"""Tests for the ASD FieldSpec plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.asd import build_asd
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
