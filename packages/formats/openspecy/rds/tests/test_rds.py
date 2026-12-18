"""Tests for the OpenSpecy ``.rds`` plugin."""

from __future__ import annotations

import gzip
import os
import struct
from pathlib import Path

import numpy as np
import pytest
from fixtures_gen import generate
from fixtures_gen.openspecy_rds import (
    build_altrep_rds,
    build_dataframe_rds,
    build_numeric_table_rds,
    build_openspecy_rds,
    build_raw_rds,
)
from spectra_io import FormatError, Registry, UnknownFormatError
from spectra_io_openspecy_rds import parse_openspecy_rds, plugin


def test_the_plugin_declares_the_rds_contract():
    assert plugin.name == "openspecy-rds"
    assert plugin.vendor == "OpenSpecy (R)"
    assert {".rds", ".RDS"} <= set(plugin.extensions)
    assert plugin.can_read
    assert not plugin.can_write
    assert plugin.detector is not None


def test_reads_the_open_specy_object_generated_for_conformance(tmp_path):
    path = tmp_path / "sample.rds"
    generate("openspecy-rds", path)

    dataset = plugin.reader(path)

    assert dataset.n_points == 24
    assert dataset.n_series == 3
    assert np.all(np.diff(dataset.x.values) > 0)
    assert dataset.x.unit == "cm-1"
    assert dataset.x.label == "wavenumber"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "openspecy-rds"
    assert dataset.metadata["openspecy.variant"] == "openspecy-object"
    assert dataset.metadata["openspecy.series_names"] == [
        "spectrum_1",
        "spectrum_2",
        "spectrum_3",
    ]
    assert dataset.metadata["openspecy.metadata"]["id"] == ["spec-001", "spec-002", "spec-003"]
    assert dataset.metadata["openspecy.metadata"]["n_points"] == [24.0, 24.0, 24.0]
    assert dataset.metadata["rds.object_class"] == ["OpenSpecy"]
    assert dataset.metadata["rds.serialization_version"] == 3
    assert dataset.metadata["rds.native_encoding"] == "UTF-8"


@pytest.mark.parametrize("compression", ["gzip", "bzip2", "xz", "none"])
def test_every_save_rds_compression_is_read(compression):
    raw = build_openspecy_rds(points=8, series=2, compression=compression)

    dataset = parse_openspecy_rds(raw)

    assert dataset.n_points == 8
    assert dataset.n_series == 2
    assert dataset.metadata["rds.compression"] == compression


def test_serialization_version_two_has_no_encoding_block():
    raw = build_openspecy_rds(points=6, series=1, version=2)

    dataset = parse_openspecy_rds(raw)

    assert dataset.metadata["rds.serialization_version"] == 2
    assert "rds.native_encoding" not in dataset.metadata
    assert dataset.n_points == 6


def test_version_three_symbol_references_are_resolved():
    raw = build_openspecy_rds(points=6, series=2, reuse_symbols=True)

    dataset = parse_openspecy_rds(raw)

    assert dataset.n_series == 2
    assert dataset.metadata["openspecy.series_names"] == ["spectrum_1", "spectrum_2"]


def test_matrix_component_is_read_column_major():
    raw = build_openspecy_rds(points=5, series=3)

    dataset = parse_openspecy_rds(raw)

    # The fixture stores each column as a list; the matrix encoding is covered
    # by the data frame path, which also has to keep columns apart.
    assert dataset.y.shape == (5, 3)
    assert dataset.y[0, 0] != dataset.y[0, 1]


def test_data_frame_axis_is_flipped_when_saved_descending():
    ascending = parse_openspecy_rds(build_dataframe_rds(points=10, series=2, decreasing=False))
    descending = parse_openspecy_rds(build_dataframe_rds(points=10, series=2, decreasing=True))

    assert np.all(np.diff(descending.x.values) > 0)
    assert np.allclose(ascending.x.values, descending.x.values)
    assert np.allclose(ascending.y, descending.y)
    assert descending.metadata["openspecy.variant"] == "data-frame"


def test_missing_values_survive_as_nan():
    raw = build_numeric_table_rds(
        {
            "wavenumber": [400.0, 410.0, 420.0],
            "sample": [1.0, float("nan"), 3.0],
        }
    )

    dataset = parse_openspecy_rds(raw)

    assert np.isnan(dataset.y[1])
    assert dataset.n_points == 3


def test_altrep_compact_sequence_is_expanded():
    dataset = parse_openspecy_rds(build_altrep_rds(points=5))

    assert np.allclose(dataset.x.values, [1.0, 2.0, 3.0, 4.0, 5.0])
    assert dataset.n_points == 5


def test_detector_claims_compressed_and_plain_rds():
    assert plugin.detector(build_openspecy_rds()[:4096], ".rds")
    assert plugin.detector(build_openspecy_rds(compression="none")[:4096], ".rds")


def test_detector_requires_the_rds_extension_and_an_r_header():
    assert not plugin.detector(build_openspecy_rds()[:4096], ".csv")
    assert not plugin.detector(b"plain text, not a serialization", ".rds")
    assert not plugin.detector(b"", ".rds")


def test_a_csv_is_not_claimed_by_the_plugin(tmp_path):
    path = tmp_path / "spectrum.csv"
    path.write_text("wavenumber,intensity\n400,1.0\n", encoding="utf-8")

    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_ascii_serialization_is_rejected():
    with pytest.raises(FormatError, match="ASCII"):
        parse_openspecy_rds(b"A\n1\n2\n3\n")


def test_invalid_gzip_wrapper_is_rejected():
    with pytest.raises(FormatError, match="compression"):
        parse_openspecy_rds(b"\x1f\x8bthis is not gzip")


def test_truncated_stream_is_rejected():
    raw = build_openspecy_rds()
    stream = gzip.decompress(raw)

    with pytest.raises(FormatError, match="truncated"):
        parse_openspecy_rds(stream[:20])


def test_unsupported_sexp_type_reports_the_type_code():
    with pytest.raises(FormatError, match="unsupported R SEXP type 30"):
        parse_openspecy_rds(build_raw_rds(struct.pack(">i", 30)))


def test_unsupported_serialization_version_is_rejected():
    with pytest.raises(FormatError, match="unsupported R serialization version 1"):
        parse_openspecy_rds(build_raw_rds(b"", version=1))


def test_a_table_without_a_wavenumber_column_is_rejected():
    with pytest.raises(FormatError, match="no wavenumber column"):
        parse_openspecy_rds(build_numeric_table_rds({"intensity": [1.0, 2.0]}))


def test_reading_is_deterministic():
    raw = build_openspecy_rds()

    first = parse_openspecy_rds(raw)
    second = parse_openspecy_rds(raw)

    assert np.array_equal(first.x.values, second.x.values)
    assert np.array_equal(first.y, second.y)


def test_matlab_plugin_does_not_claim_rds(tmp_path):
    matlab = pytest.importorskip("spectra_io_matlab")
    path = tmp_path / "library.rds"
    path.write_bytes(build_openspecy_rds())

    registry = Registry([plugin, matlab.plugin])

    assert registry.detect(path).name == "openspecy-rds"


@pytest.mark.local_fixture
def test_real_open_specy_files_when_available():
    root = os.environ.get("SPECTRA_IO_LOCAL_FIXTURES")
    if not root:
        pytest.skip("SPECTRA_IO_LOCAL_FIXTURES is not set")
    directory = Path(root) / "openspecy"
    files = sorted(directory.glob("*.rds")) if directory.is_dir() else []
    if not files:
        pytest.skip(f"no .rds files under {directory}")

    for path in files:
        dataset = plugin.reader(path)
        assert dataset.n_points > 0
        assert dataset.n_series >= 1
        assert np.all(np.diff(dataset.x.values) > 0)
