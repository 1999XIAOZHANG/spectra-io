"""Cross-check the ASD reader against pyASDReader.

pyASDReader is an independent MIT-licensed implementation of the vendor's
published binary layout. The committed synthetic fixtures are only partially
canonical, so the tests either repair the three offending header values in a
temporary copy or pin the divergence.
"""

from __future__ import annotations

import pytest
from fixtures_gen.asd import build_asd
from helpers import asd_for_oracle, asd_with_canonical_classifier, assert_close
from spectra_io import FormatError
from spectra_io_asd import read_asd

pytestmark = pytest.mark.oracle


@pytest.mark.parametrize("version", [1, 6, 7, 8])
def test_asd_target_and_reference_match_pyasdreader(oracle, tmp_path, version):
    path = tmp_path / f"rev{version}.asd"
    path.write_bytes(asd_for_oracle(build_asd(version=version, channels=16), version=version))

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


def test_documented_difference_repo_fixture_is_rejected_by_pyasdreader(oracle, tmp_path):
    """The synthetic header uses integration time 16 and a reference flag of 1.

    The vendor enumeration only allows 8, 17, 34, ... milliseconds, and VB6
    booleans use -1 for true, so pyASDReader cannot parse the committed fixture
    while spectra-io is lenient. See docs/testing/oracle-report.md, "ASD".
    """
    path = tmp_path / "rev7.asd"
    path.write_bytes(build_asd(version=7, channels=16))

    payload = oracle.probe("pyASDReader", "asd_pyasdreader.py", path)
    assert payload["ok"] is False
    assert "metadata" in payload["error"]

    dataset = read_asd(path)
    assert dataset.n_points == 16


def test_documented_difference_calibration_block_offset(oracle, tmp_path):
    """The reader skips 21 classifier strings where the vendor layout has 20.

    After dropping one empty string, pyASDReader finds the absolute calibration
    series while the reader raises a truncated-header FormatError: its
    calibration offset is two bytes late. No reader change is made here; this
    test pins the divergence reported in docs/testing/oracle-report.md.
    """
    path = tmp_path / "rev7_canonical.asd"
    path.write_bytes(asd_with_canonical_classifier(build_asd(version=7, channels=16)))

    payload = oracle.probe("pyASDReader", "asd_pyasdreader.py", path)
    assert payload["ok"], payload.get("error")
    assert payload["calibration"]["absolute"]

    with pytest.raises(FormatError, match="calibration"):
        read_asd(path)
