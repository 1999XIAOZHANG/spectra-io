"""Tests for the EMSA/MAS MSA plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.emsa_msa import build_msa
from spectra_io_emsa_msa import plugin


def test_reads_a_spectrum(tmp_path):
    path = tmp_path / "synthetic.msa"
    path.write_text(build_msa(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "eV"
    assert dataset.metadata["msa.title"] == "synthetic EDS spectrum"


def test_the_file_is_recognised_by_content(tmp_path):
    path = tmp_path / "synthetic.msa"
    path.write_text(build_msa(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096])


def test_ordinate_only_data_gets_an_index_axis(tmp_path):
    text = "#FORMAT: 1 1\n#DATATYPE: Y\n#SPECTRUM\n1.0\n2.0\n3.0\n#ENDOFDATA\n"
    path = tmp_path / "synthetic.msa"
    path.write_text(text, encoding="utf-8")

    dataset = plugin.reader(path)
    assert dataset.n_points == 3
    assert dataset.x.values.tolist() == [0.0, 1.0, 2.0]


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.msa"
    path.write_text(build_msa(n_points=64), encoding="utf-8")

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 0.35) < 0.05
