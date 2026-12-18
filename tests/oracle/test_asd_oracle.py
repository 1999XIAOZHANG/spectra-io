"""Cross-check the ASD reader against pyASDReader.

pyASDReader is an independent MIT-licensed implementation of the vendor's
published binary layout. The synthetic fixtures use the vendor header values,
so the oracle parses them directly.
"""

from __future__ import annotations

import pytest
from fixtures_gen.asd import build_asd
from helpers import assert_close
from spectra_io_asd import read_asd

pytestmark = pytest.mark.oracle


@pytest.mark.parametrize("version", [1, 6, 7, 8])
def test_asd_target_and_reference_match_pyasdreader(oracle, tmp_path, version):
    path = tmp_path / f"rev{version}.asd"
    path.write_bytes(build_asd(version=version, channels=16))

    payload = oracle.probe("pyASDReader", "asd_pyasdreader.py", path)
    assert payload["ok"], payload.get("error")
    assert payload["revision"] == version

    dataset = read_asd(path)
    assert_close("axis", dataset.x.values, payload["wavelengths"])
    assert_close("sample", dataset.sample.values, payload["spectrum"])
    if version >= 2:
        assert dataset.reference is not None
        assert_close("reference", dataset.reference.values, payload["reference"])
    else:
        assert payload["reference"] is None


def test_repo_fixture_is_accepted_by_pyasdreader(oracle, tmp_path):
    path = tmp_path / "rev7.asd"
    path.write_bytes(build_asd(version=7, channels=16))

    payload = oracle.probe("pyASDReader", "asd_pyasdreader.py", path)
    assert payload["ok"], payload.get("error")

    dataset = read_asd(path)
    assert dataset.n_points == 16


def test_calibration_series_matches_pyasdreader(oracle, tmp_path):
    path = tmp_path / "rev7.asd"
    path.write_bytes(build_asd(version=7, channels=16))

    payload = oracle.probe("pyASDReader", "asd_pyasdreader.py", path)
    assert payload["ok"], payload.get("error")
    assert payload["calibration"]["absolute"]

    dataset = read_asd(path)
    calibration = dataset.get_signal(name="calibration_absolute")
    assert_close("absolute calibration", calibration.values, payload["calibration"]["absolute"])
