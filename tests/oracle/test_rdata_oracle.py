"""Cross-check the RData reader against R or the MIT ``rdata`` package.

R is the preferred oracle; when Rscript is not installed the pure Python
``rdata`` package parses the same serialization. Both emit the same neutral
``variables`` document.
"""

from __future__ import annotations

import pytest
from fixtures_gen.matlab import build_rdata
from helpers import canonical_rdata
from spectra_io import FormatError
from spectra_io_matlab import read_matlab

pytestmark = pytest.mark.oracle


def _rdata_payload(oracle, path):
    rscript = oracle.tool("Rscript")
    if rscript is not None:
        script = oracle.probe_dir / "rdata.R"
        return oracle.run_script([rscript, "--vanilla", str(script), str(path)], label="rdata.R")
    return oracle.probe("rdata", "rdata_rdata.py", path)


def test_documented_difference_repo_rdata_has_no_version_header(oracle, tmp_path):
    """The synthetic RData starts at the pairlist instead of the version block.

    R writes ``RDX2\\nX\\n`` followed by three big-endian integers (format
    version, R version, minimum R version) before the object. The repo fixture
    omits them, so both R and ``rdata`` read the pairlist tag 1026 as the format
    version and refuse the file, while the reader parses it.
    """
    path = tmp_path / "spectra.rda"
    path.write_bytes(build_rdata(points=8, series=2))

    payload = _rdata_payload(oracle, path)
    assert payload["ok"] is False
    assert "1026" in payload["error"]

    dataset = read_matlab(path)
    assert dataset.n_points == 8
    assert dataset.metadata["mat.container"] == "rdata"


def test_canonical_rdata_matches_the_oracle_but_not_the_reader(oracle, tmp_path):
    """With the version block present the oracle parses a file the reader rejects.

    This is the reproducible case for the RData offset difference: the reader
    starts the XDR stream right after ``X\\n`` and therefore reads the version
    integers as SEXP flags.
    """
    path = tmp_path / "spectra.rda"
    path.write_bytes(canonical_rdata(points=8, series=2))

    payload = _rdata_payload(oracle, path)
    assert payload["ok"], payload.get("error")
    variables = payload["variables"]
    assert variables["wavelength"]["shape"] == [8]
    assert variables["spectra"]["shape"] == [8, 2]

    with pytest.raises(FormatError):
        read_matlab(path)
