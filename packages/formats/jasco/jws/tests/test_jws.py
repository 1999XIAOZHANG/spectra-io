"""Tests for the JASCO .jws plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.jasco_jws import build_jws
from fixtures_gen.jasco_jws_mini import build_jws_mini
from spectra_io_jasco_jws import plugin


def test_reads_a_single_channel(tmp_path):
    path = tmp_path / "synthetic.jws"
    path.write_bytes(build_jws(channels=1, points=1024, first=200.0, last=800.0))

    dataset = plugin.reader(path)

    assert dataset.n_points == 1024
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.metadata["jasco.channels"] == 1


def test_reads_several_channels(tmp_path):
    path = tmp_path / "synthetic.jws"
    path.write_bytes(build_jws(channels=2, points=512, first=200.0, last=800.0))

    dataset = plugin.reader(path)

    assert dataset.n_points == 512
    assert dataset.n_series == 2
    assert dataset.y.shape == (512, 2)


def test_wavenumber_unit_is_guessed(tmp_path):
    path = tmp_path / "synthetic.jws"
    path.write_bytes(build_jws(channels=1, points=1024, first=4000.0, last=400.0))

    dataset = plugin.reader(path)
    assert dataset.x.unit == "cm-1"


def test_reads_a_file_that_uses_the_mini_stream(tmp_path):
    path = tmp_path / "mini.jws"
    path.write_bytes(build_jws_mini(n_points=256))

    dataset = plugin.reader(path)

    assert dataset.n_points == 256
    assert dataset.x.unit == "nm"
    assert dataset.metadata["inst.path"] == "RS-1500"


def test_peak_is_where_it_should_be(tmp_path):
    path = tmp_path / "synthetic.jws"
    path.write_bytes(build_jws(channels=1, points=1024, first=200.0, last=800.0))

    dataset = plugin.reader(path)
    peak = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak] - 500.0) < 10.0
