"""Tests for the Bruker OPUS plugin."""

from __future__ import annotations

import numpy as np
from fixtures_gen.bruker_opus import build_opus
from spectra_io_bruker_opus import plugin
from spectra_io_bruker_opus.reader import parse_opus


def test_reads_a_synthetic_acquisition_block(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=64))

    dataset = plugin.reader(path)

    assert dataset.n_points == 64
    assert dataset.n_series == 1
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 500.0
    assert dataset.x.values[-1] == 4000.0
    assert dataset.x.unit == "cm-1"


def test_x_axis_is_derived_from_the_header(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=32, first=2000.0, last=1000.0))

    dataset = plugin.reader(path)
    assert dataset.x.values[0] == 1000.0
    assert dataset.x.values[-1] == 2000.0
    assert dataset.metadata["x.reversed"] is True


def test_data_block_is_trimmed_to_the_point_count(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=16))

    opus = parse_opus(path)
    data_blocks = [block for block in opus.blocks if block.kind.is_data]
    assert len(data_blocks) == 1
    assert data_blocks[0].size_bytes == 16 * 4


def test_metadata_keeps_the_block_inventory(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=16))

    dataset = plugin.reader(path)
    blocks = dataset.metadata["opus.blocks"]
    assert len(blocks) == 3
    kinds = {block["kind"] for block in blocks}
    assert "directory" in kinds


def test_values_are_the_generated_gaussian(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=256))

    dataset = plugin.reader(path)
    peak_index = int(np.argmax(dataset.y))
    assert abs(dataset.x.values[peak_index] - 1600.0) < 40.0
