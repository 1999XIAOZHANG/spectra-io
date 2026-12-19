"""Conformance for the 1.5.0 Bruker OPUS multi-block roles.

An OPUS acquisition block can hold the sample spectrum, the background it was
ratioed against and the interferogram in one file. The reader must expose one
Signal per data block, map the block type bit fields to
``sample``/``background``/``interferogram``, and keep the raw block type in
metadata. The primary signal is chosen by block type, never by file order.
"""

from __future__ import annotations

import struct

import pytest
from fixtures_gen.bruker_opus import build_opus, build_opus_multiblock
from spectra_io import FormatError, default_registry, read_dataset

FORMAT = "bruker-opus"


def test_multiblock_file_routes_and_exposes_every_role(tmp_path):
    path = tmp_path / "sample.0"
    path.write_bytes(build_opus_multiblock(n_points=32, interferogram_points=16))

    assert default_registry().detect(path).name == FORMAT
    dataset = read_dataset(path)

    assert dataset.provenance.format_name == FORMAT
    assert dataset.roles == ("sample", "background", "interferogram")
    assert dataset.primary.role == "sample"
    assert dataset.x.is_increasing()
    assert dataset.sample is not None
    assert dataset.background is not None
    assert dataset.interferogram is not None
    assert dataset.background.values.size == dataset.sample.values.size


def test_primary_is_chosen_by_block_type_not_file_order(tmp_path):
    path = tmp_path / "reordered.0"
    path.write_bytes(
        build_opus_multiblock(
            n_points=16,
            interferogram_points=8,
            order=("interferogram", "background", "sample"),
        )
    )

    dataset = read_dataset(path)

    assert [signal.name for signal in dataset.signals] == [
        "sample_interferogram",
        "background",
        "absorbance",
    ]
    assert dataset.primary.role == "sample"
    assert dataset.primary.name == "absorbance"
    assert dataset.provenance.notes  # the multi-block note is present


def test_block_type_metadata_is_preserved_per_signal(tmp_path):
    path = tmp_path / "sample.0"
    path.write_bytes(build_opus_multiblock(n_points=16, interferogram_points=8))

    dataset = read_dataset(path)

    data_blocks = [block for block in dataset.metadata["opus.blocks"] if "signal" in block]
    assert [block["role"] for block in data_blocks] == [
        "sample",
        "background",
        "interferogram",
    ]
    for block in data_blocks:
        assert block["type"] > 0
        for field in ("pos0", "pos1", "pos2", "pos3", "pos4", "pos5"):
            assert isinstance(block[field], int)
    assert [entry["role"] for entry in dataset.metadata["opus.signals"]] == [
        "sample",
        "background",
        "interferogram",
    ]


def test_each_signal_is_reachable_by_role_and_by_name(tmp_path):
    path = tmp_path / "sample.0"
    path.write_bytes(build_opus_multiblock(n_points=16, interferogram_points=8))

    dataset = read_dataset(path)

    table = dataset.to_table("interferogram")
    assert table["role"][0] == "interferogram"
    assert dataset.get_signal(role="background").name == "background"
    assert dataset.get_signal(name="absorbance").role == "sample"


def test_a_file_without_data_blocks_is_rejected(tmp_path):
    raw = bytearray(build_opus(n_points=16))
    # Third directory entry: turn the data block into another data-status block.
    struct.pack_into("<i", raw, 24 + 2 * 12, 0x00000417)

    path = tmp_path / "no-data.0"
    path.write_bytes(bytes(raw))

    with pytest.raises(FormatError):
        read_dataset(path)


def test_single_block_file_keeps_the_old_shape(tmp_path):
    path = tmp_path / "synthetic.0"
    path.write_bytes(build_opus(n_points=16))

    dataset = read_dataset(path)

    assert len(dataset.signals) == 1
    assert dataset.roles == ("sample",)
    assert "opus.signal_roles" not in dataset.metadata
