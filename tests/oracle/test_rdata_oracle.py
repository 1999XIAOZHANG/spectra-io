"""Cross-check the RData reader against R or the MIT ``rdata`` package.

R is the preferred oracle; when Rscript is not installed the pure Python
``rdata`` package parses the same serialization. Both emit the same neutral
``variables`` document.
"""

from __future__ import annotations

import pytest
from fixtures_gen.matlab import build_rdata
from spectra_io_matlab import read_matlab

pytestmark = pytest.mark.oracle


def _rdata_payload(oracle, path):
    rscript = oracle.tool("Rscript")
    if rscript is not None:
        script = oracle.probe_dir / "rdata.R"
        return oracle.run_script([rscript, "--vanilla", str(script), str(path)], label="rdata.R")
    return oracle.probe("rdata", "rdata_rdata.py", path)


def test_repo_rdata_matches_the_oracle(oracle, tmp_path):
    path = tmp_path / "spectra.rda"
    path.write_bytes(build_rdata(points=8, series=2))

    payload = _rdata_payload(oracle, path)
    assert payload["ok"], payload.get("error")
    variables = payload["variables"]
    assert variables["wavelength"]["shape"] == [8]
    assert variables["spectra"]["shape"] == [8, 2]

    dataset = read_matlab(path)
    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.metadata["mat.container"] == "rdata"
    assert dataset.metadata["rdata.serialization_version"] == 2
