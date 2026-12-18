"""Tests for the Bruker BRML reader."""

from __future__ import annotations

import struct

import numpy as np
import pytest
from fixtures_gen.bruker_brml import (
    build_brml_zip,
    build_xml_binary,
    build_xml_noscan,
    build_xml_scan,
    scan_axis,
    scan_counts,
)
from spectra_io import FormatError, Registry, read_dataset
from spectra_io_bruker_brml import plugin


def _write(tmp_path, name, payload):
    path = tmp_path / name
    if isinstance(payload, bytes):
        path.write_bytes(payload)
    else:
        path.write_text(payload, encoding="utf-8")
    return path


def test_reads_every_scan_in_a_zip(tmp_path):
    path = _write(tmp_path, "scan.brml", build_brml_zip(n_scans=2, n_points=32))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 2
    assert dataset.metadata["brml.container"] == "zip"
    assert dataset.metadata["brml.scan_count"] == 2
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "bruker-brml"

    expected_x = np.asarray(scan_axis(n_points=32, start=10.0))
    assert np.allclose(dataset.signals[0].x.values, expected_x)
    expected_y = np.asarray(scan_counts(32), dtype=np.float64)
    assert np.array_equal(dataset.signals[0].values, expected_y)
    assert np.allclose(dataset.signals[1].x.values, expected_x + 1.0)


def test_reads_a_single_xml_document(tmp_path):
    path = _write(tmp_path, "scan.brml", build_xml_scan(n_points=24))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    assert dataset.metadata["brml.container"] == "xml"
    assert dataset.signals[0].ndim == 1
    assert dataset.signals[0].x.unit == "deg"
    assert np.array_equal(dataset.signals[0].values, np.asarray(scan_counts(24), dtype=float))


def test_reads_the_stationary_detector_form(tmp_path):
    path = _write(tmp_path, "scan.brml", build_xml_noscan(n_points=20, start=5.0, step=0.5))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    assert np.allclose(dataset.signals[0].x.values, np.arange(20) * 0.5 + 5.0)
    assert np.array_equal(dataset.signals[0].values, np.asarray(scan_counts(20), dtype=float))


def test_reads_a_binary_data_container(tmp_path):
    path = _write(tmp_path, "scan.brml", build_xml_binary(n_points=16))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    assert dataset.metadata["brml.container"] == "xml-binary"
    assert np.allclose(dataset.signals[0].x.values, scan_axis(n_points=16))
    assert np.array_equal(dataset.signals[0].values, np.asarray(scan_counts(16), dtype=float))


def test_reads_several_routes_from_one_document(tmp_path):
    path = _write(tmp_path, "scan.brml", build_xml_scan(n_points=12, routes=2))

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 2
    assert np.allclose(dataset.signals[1].x.values, scan_axis(n_points=12, start=11.0))


def test_an_archive_without_rawdata_is_rejected(tmp_path):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("Experiment0/InstructionContainer.xml", "<Root/>")
    path = _write(tmp_path, "notscan.brml", buffer.getvalue())

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "RawData" in str(excinfo.value)


def test_a_plain_file_is_rejected_with_a_suggestion(tmp_path):
    path = _write(tmp_path, "notes.brml", "just a text file")

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert ".uxd" in str(excinfo.value)


def test_malformed_xml_is_rejected(tmp_path):
    path = _write(tmp_path, "broken.brml", "<RawData><DataRoutes>")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_a_binary_container_needs_an_explicit_encoding(tmp_path):
    path = _write(
        tmp_path,
        "scan.brml",
        "<RawData><DataRoutes><DataRoute><ScanInformation/>"
        '<BinaryData dtype="float64">AAAA</BinaryData>'
        "</DataRoute></DataRoutes></RawData>",
    )

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "base64" in str(excinfo.value)


def test_a_non_float_binary_payload_is_rejected(tmp_path):
    payload = struct.pack("<4f", 1.0, 2.0, 3.0, 4.0)
    import base64

    encoded = base64.b64encode(payload).decode("ascii")
    path = _write(
        tmp_path,
        "scan.brml",
        "<RawData><DataRoutes><DataRoute><ScanInformation/>"
        f'<BinaryData encoding="base64" dtype="float64">{encoded}</BinaryData>'
        "</DataRoute></DataRoutes></RawData>",
    )

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_detects_zip_and_single_xml_by_content(tmp_path):
    registry = Registry([plugin])
    archive = _write(tmp_path, "mystery.bin", build_brml_zip(n_scans=1, n_points=8))
    single = _write(tmp_path, "single.bin", build_xml_scan(n_points=8))

    assert registry.detect(archive).name == "bruker-brml"
    assert registry.detect(single).name == "bruker-brml"
    assert read_dataset(archive, registry=registry).n_points == 8


def test_a_renamed_zip_without_rawdata_is_not_claimed(tmp_path):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("other/data.txt", "hello")
    path = _write(tmp_path, "other.zip", buffer.getvalue())

    with open(path, "rb") as handle:
        head = handle.read(4096)

    assert not plugin.detector(head, ".zip")
