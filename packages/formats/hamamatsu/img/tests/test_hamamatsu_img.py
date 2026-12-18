"""Tests for the Hamamatsu ITEX ``.img`` plugin."""

from __future__ import annotations

import struct

import numpy as np
import pytest
from fixtures_gen.hamamatsu_img import (
    FILE_TYPE_8BIT,
    FILE_TYPE_16BIT,
    FILE_TYPE_32BIT,
    build_img,
)
from spectra_io import (
    PRIORITY_VENDOR_DETECTOR,
    FormatError,
    Registry,
    UnknownFormatError,
    read_dataset,
)
from spectra_io_hamamatsu_img import parse_comment, plugin, read_hamamatsu
from spectra_io_hamamatsu_img.constants import HEADER_SIZE, HEADER_STRUCT, MAGIC


def test_plugin_declares_its_contract():
    assert plugin.name == "hamamatsu-img"
    assert plugin.vendor == "Hamamatsu"
    assert plugin.extensions == (".img",)
    assert plugin.priority == PRIORITY_VENDOR_DETECTOR
    assert plugin.magic == ()
    assert struct.calcsize(HEADER_STRUCT) == HEADER_SIZE


def test_detection_needs_the_itex_signature_and_a_comment_marker(tmp_path):
    registry = Registry([plugin])
    good = tmp_path / "streak.img"
    good.write_bytes(build_img(width=8, height=4))
    assert registry.detect(good).name == "hamamatsu-img"

    wrong_suffix = tmp_path / "streak.bin"
    wrong_suffix.write_bytes(build_img(width=8, height=4))
    with pytest.raises(UnknownFormatError):
        registry.detect(wrong_suffix)

    no_marker = tmp_path / "empty.img"
    no_marker.write_bytes(MAGIC + b"\x00" * 64)
    # The suffix alone still selects the plugin (extension evidence); the
    # detector is what requires the HPD-TA comment marker.
    assert plugin.detector is not None
    assert plugin.detector(no_marker.read_bytes(), ".img") is False
    with pytest.raises(FormatError):
        read_hamamatsu(no_marker)


def test_calibrated_image_has_wavelength_and_time_axes(tmp_path):
    path = tmp_path / "calibrated.img"
    path.write_bytes(build_img(width=16, height=6))

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.n_points == 16
    assert dataset.n_series == 6
    assert dataset.primary.dims == ("x", "y")
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(550.0)
    assert dataset.x.values[-1] == pytest.approx(700.0)
    assert dataset.primary.coord("y").unit == "µs"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "hamamatsu-img"
    assert dataset.metadata["hamamatsu.image_width"] == 16
    assert dataset.metadata["acq.instrument.model"] == "C10910"
    assert "streak-camera" in " ".join(dataset.provenance.notes)


def test_uncalibrated_image_uses_pixel_axes(tmp_path):
    path = tmp_path / "raw.img"
    path.write_bytes(build_img(width=10, height=4, calibrated=False))

    dataset = read_hamamatsu(path)

    assert dataset.x.unit == "px"
    assert np.array_equal(dataset.x.values, np.arange(10, dtype=np.float64))
    assert dataset.primary.coord("y").unit == "px"
    assert np.array_equal(dataset.primary.coord("y").values, np.arange(4, dtype=np.float64))


@pytest.mark.parametrize("file_type", [FILE_TYPE_8BIT, FILE_TYPE_16BIT, FILE_TYPE_32BIT])
def test_all_unsigned_payload_widths_decode(tmp_path, file_type):
    path = tmp_path / f"type{file_type}.img"
    path.write_bytes(build_img(width=12, height=3, file_type=file_type))

    dataset = read_hamamatsu(path)

    assert dataset.primary.shape == (12, 3)
    assert np.isfinite(dataset.y).all()
    assert dataset.y.max() > 0


def test_compressed_variant_is_refused(tmp_path):
    payload = bytearray(build_img(width=8, height=4))
    payload[12:14] = (1).to_bytes(2, "little", signed=True)
    path = tmp_path / "compressed.img"
    path.write_bytes(bytes(payload))

    with pytest.raises(FormatError, match="compressed"):
        read_hamamatsu(path)


def test_missing_signature_is_a_format_error(tmp_path):
    path = tmp_path / "broken.img"
    path.write_bytes(b"XX" + b"\x00" * 64)

    with pytest.raises(FormatError):
        read_hamamatsu(path)


def test_comment_parser_keeps_quoted_commas():
    parsed = parse_comment(
        '[Scaling]\nScalingXScalingFile="#0012,32",ScalingXUnit=nm[Application]\nDate=02/01/2024'
    )

    assert parsed["Scaling"]["ScalingXScalingFile"] == "#0012,32"
    assert parsed["Scaling"]["ScalingXUnit"] == "nm"
    assert parsed["Application"]["Date"] == "02/01/2024"
