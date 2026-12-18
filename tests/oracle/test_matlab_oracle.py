"""Cross-check the MATLAB reader against scipy.io.

The oracle reads raw variables, so the assertions spell out the mapping the
reader documents: ``wavelength`` is the axis and ``spectra`` is the matrix.
"""

from __future__ import annotations

import struct

import numpy as np
import pytest
from fixtures_gen.matlab import build_mat, build_mat_v7
from helpers import assert_close
from spectra_io_matlab import read_matlab

pytestmark = pytest.mark.oracle


def _axis(variables, name="wavelength"):
    return np.ravel(variables[name]["values"])


def test_mat_v5_matches_scipy(oracle, tmp_path):
    path = tmp_path / "v5.mat"
    path.write_bytes(build_mat(points=8, series=2))

    payload = oracle.probe("scipy", "mat_scipy.py", path)
    assert payload["ok"], payload.get("error")
    variables = payload["variables"]

    dataset = read_matlab(path)
    assert dataset.metadata["mat.x_variable"] == "wavelength"
    assert dataset.metadata["mat.y_variable"] == "spectra"
    assert_close("axis", dataset.x.values, _axis(variables))
    assert_close("series", dataset.y, variables["spectra"]["values"])


def test_mat_v7_matches_scipy(oracle, tmp_path):
    path = tmp_path / "v7.mat"
    path.write_bytes(build_mat_v7(points=8, series=2))

    payload = oracle.probe("scipy", "mat_scipy.py", path)
    assert payload["ok"], payload.get("error")
    variables = payload["variables"]

    dataset = read_matlab(path)
    assert dataset.metadata["mat.version"] == 0x0100
    assert_close("axis", dataset.x.values, _axis(variables))
    assert_close("series", dataset.y, variables["spectra"]["values"])


def test_mat_v7_fixture_declares_padded_compressed_sizes():
    """MATLAB counts the 8-byte zero padding in miCOMPRESSED sizes."""
    raw = build_mat_v7(points=8, series=2)
    position = 128
    count = 0
    while position + 8 <= len(raw):
        data_type, size = struct.unpack_from("<II", raw, position)
        if data_type == 0:
            break
        assert data_type == 15
        assert size % 8 == 0
        position += 8 + size
        count += 1
    assert count == 2
    assert position == len(raw)
