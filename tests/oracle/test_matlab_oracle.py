"""Cross-check the MATLAB reader against scipy.io.

The oracle reads raw variables, so the assertions spell out the mapping the
reader documents: ``wavelength`` is the axis and ``spectra`` is the matrix.
"""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.matlab import build_mat, build_mat_v7
from helpers import assert_close, canonical_mat_v7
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


def test_mat_v7_canonical_matches_scipy(oracle, tmp_path):
    path = tmp_path / "v7.mat"
    path.write_bytes(canonical_mat_v7(points=8, series=2))

    payload = oracle.probe("scipy", "mat_scipy.py", path)
    assert payload["ok"], payload.get("error")
    variables = payload["variables"]

    dataset = read_matlab(path)
    assert dataset.metadata["mat.version"] == 0x0100
    assert_close("axis", dataset.x.values, _axis(variables))
    assert_close("series", dataset.y, variables["spectra"]["values"])


def test_documented_difference_repo_v7_fixture_is_not_a_v73_file(oracle, tmp_path):
    """The repo v7 fixture declares version 0x0200, which scipy reads as v7.3.

    The reader is lenient and parses the payload; scipy insists on HDF5 for that
    version. See docs/testing/oracle-report.md, section "MAT v7".
    """
    path = tmp_path / "v7.mat"
    path.write_bytes(build_mat_v7(points=8, series=2))

    payload = oracle.probe("scipy", "mat_scipy.py", path)
    assert payload["ok"] is False
    assert "v7.3" in payload["error"]

    dataset = read_matlab(path)
    assert dataset.metadata["mat.version"] == 0x0200
    assert dataset.n_points == 8
