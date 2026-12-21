"""Tests for the Bruker OPUS plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.bruker_opus import build_opus, build_opus_multiblock
from spectra_io import FormatError, UnknownFormatError, default_registry
from spectra_io_bruker_opus import plugin
from spectra_io_bruker_opus.reader import parse_opus


def test_a_plain_dot_zero_file_is_not_claimed_as_opus(tmp_path):
    path = tmp_path / "data.0"
    path.write_bytes(b"a numbered data file that is not an OPUS document\n")

    with pytest.raises(UnknownFormatError):
        default_registry().detect(path)


def test_compact_data_block_is_rejected(tmp_path):
    path = tmp_path / "compact.0"
    path.write_bytes(build_opus(n_points=16, compact=True))

    with pytest.raises(FormatError, match="compact"):
        parse_opus(path)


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


def test_one_block_per_signal_with_roles(tmp_path):
    path = tmp_path / "multiblock.0"
    path.write_bytes(build_opus_multiblock(n_points=32, interferogram_points=16))

    dataset = plugin.reader(path)

    assert dataset.roles == ("sample", "background", "interferogram")
    assert dataset.primary.role == "sample"
    assert dataset.sample is not None and dataset.background is not None
    assert dataset.interferogram is not None
    assert dataset.n_points == 32
    assert dataset.interferogram.values.size == 16
    assert np.allclose(dataset.background.values, dataset.sample.values * 0.5)


def test_background_interferogram_keeps_its_own_name(tmp_path):
    path = tmp_path / "background-interferogram.0"
    path.write_bytes(
        build_opus_multiblock(
            n_points=16, interferogram_points=8, include_background_interferogram=True
        )
    )

    dataset = plugin.reader(path)

    assert dataset.roles == ("sample", "background", "interferogram", "interferogram")
    names = [signal.name for signal in dataset.signals]
    assert names == ["absorbance", "background", "sample_interferogram", "background_interferogram"]
    assert dataset.get_signal(name="background_interferogram").role == "interferogram"


def test_block_type_fields_and_roles_stay_in_metadata(tmp_path):
    path = tmp_path / "multiblock.0"
    path.write_bytes(build_opus_multiblock(n_points=16, interferogram_points=8))

    dataset = plugin.reader(path)

    blocks = dataset.metadata["opus.blocks"]
    data_blocks = [block for block in blocks if "signal" in block]
    assert [block["role"] for block in data_blocks] == [
        "sample",
        "background",
        "interferogram",
    ]
    assert [block["quantity"] for block in data_blocks] == [
        "absorbance",
        "spectrum",
        "interferogram",
    ]
    assert [block["beam"] for block in data_blocks] == ["ratioed", "reference", "sample"]
    for block in data_blocks:
        assert {"pos0", "pos1", "pos2", "pos3", "pos4", "pos5"} <= set(block)
    directory = [block for block in blocks if block["kind"] == "directory"]
    assert directory and "role" not in directory[0]


def test_signal_metadata_lists_units_and_point_counts(tmp_path):
    path = tmp_path / "multiblock.0"
    path.write_bytes(build_opus_multiblock(n_points=16, interferogram_points=8))

    dataset = plugin.reader(path)

    signals = dataset.metadata["opus.signals"]
    assert [entry["role"] for entry in signals] == ["sample", "background", "interferogram"]
    assert [entry["n_points"] for entry in signals] == [16, 16, 8]
    assert signals[0]["unit"] == "cm-1"
    assert signals[2]["unit"] == "points"
    assert dataset.metadata["opus.signal_roles"] == ["sample", "background", "interferogram"]


def test_single_block_file_has_one_signal(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=16))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    assert dataset.roles == ("sample",)
    assert "opus.signal_roles" not in dataset.metadata
