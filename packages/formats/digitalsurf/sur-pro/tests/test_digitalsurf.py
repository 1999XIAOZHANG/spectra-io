"""Tests for the Digital Surf SUR/PRO plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.digitalsurf import (
    build_sur_hypcard,
    build_sur_spectrum,
    build_sur_surface,
)
from spectra_io import PRIORITY_FORMAT_MAGIC, FormatError, Registry, read_dataset
from spectra_io_digitalsurf import parse_comment, plugin, read_digitalsurf
from spectra_io_digitalsurf.constants import HEADER_SIZE, SIGNATURES


def test_plugin_declares_its_contract():
    assert plugin.name == "digitalsurf"
    assert plugin.vendor == "Digital Surf"
    assert plugin.extensions == (".sur", ".pro")
    assert plugin.magic == SIGNATURES
    assert plugin.priority == PRIORITY_FORMAT_MAGIC
    assert HEADER_SIZE == 512


def test_detection_uses_the_container_signature(tmp_path):
    registry = Registry([plugin])
    for suffix in (".sur", ".pro"):
        path = tmp_path / f"sample{suffix}"
        path.write_bytes(build_sur_spectrum(points=8))
        assert registry.detect(path).name == "digitalsurf"


def test_compressed_signature_is_detected(tmp_path):
    registry = Registry([plugin])
    path = tmp_path / "compressed.sur"
    path.write_bytes(build_sur_spectrum(points=8, compressed=True))
    assert registry.detect(path).name == "digitalsurf"


def test_spectrum_is_read_as_a_spectral_axis(tmp_path):
    path = tmp_path / "spectrum.sur"
    path.write_bytes(build_sur_spectrum(points=16))

    dataset = read_dataset(path, registry=Registry([plugin]))

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "nm"
    assert dataset.x.values[0] == pytest.approx(400.0)
    assert dataset.x.is_increasing()
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "digitalsurf"
    assert dataset.metadata["digitalsurf.object_type"] == "spectrum"
    assert dataset.metadata["digitalsurf.comment"]["Synthetic"]["Operator"] == "spectra-io"


def test_multi_spectrum_uses_a_series_axis(tmp_path):
    path = tmp_path / "series.pro"
    path.write_bytes(build_sur_spectrum(points=16, series=3))

    dataset = read_digitalsurf(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 3
    assert dataset.y.shape == (16, 3)
    assert not np.allclose(dataset.y[:, 0], dataset.y[:, 2])


def test_compressed_spectrum_decodes_the_stream_directory(tmp_path):
    path = tmp_path / "compressed.sur"
    path.write_bytes(build_sur_spectrum(points=12, series=2, compressed=True))

    dataset = read_digitalsurf(path)

    assert dataset.n_points == 12
    assert dataset.n_series == 2
    assert np.isfinite(dataset.y).all()


def test_hyperspectral_map_is_a_wavelength_first_cube(tmp_path):
    path = tmp_path / "map.sur"
    path.write_bytes(build_sur_hypcard(points=5, lines=3, bands=8))

    dataset = read_digitalsurf(path)

    assert dataset.metadata["digitalsurf.object_type"] == "hyperspectral-map"
    assert dataset.primary.dims == ("wavelength", "x", "y")
    assert dataset.n_points == 8
    assert dataset.primary.shape == (8, 5, 3)
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()


def test_descending_wavelength_is_reversed(tmp_path):
    path = tmp_path / "descending.sur"
    path.write_bytes(build_sur_hypcard(bands=8, descending_bands=True))

    dataset = read_digitalsurf(path)

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == pytest.approx(430.0)
    assert dataset.x.values[-1] == pytest.approx(500.0)


def test_surface_is_read_as_a_spatial_map(tmp_path):
    path = tmp_path / "surface.sur"
    path.write_bytes(build_sur_surface(points=6, lines=4))

    dataset = read_digitalsurf(path)

    assert dataset.primary.dims == ("x", "y")
    assert dataset.n_points == 6
    assert dataset.primary.shape == (6, 4)
    assert dataset.metadata["digitalsurf.object_type"] == "surface"
    assert "spatial" in " ".join(dataset.provenance.notes)


def test_unknown_signature_is_a_format_error(tmp_path):
    path = tmp_path / "broken.sur"
    path.write_bytes(b"NOTDIGITALSU" + b"\x00" * 600)

    with pytest.raises(FormatError):
        read_digitalsurf(path)


def test_unsupported_object_type_is_refused(tmp_path):
    payload = bytearray(build_sur_spectrum(points=8))
    payload[18:20] = (14).to_bytes(2, "little")  # force-curve object type
    path = tmp_path / "force.sur"
    path.write_bytes(bytes(payload))

    with pytest.raises(FormatError, match="not supported"):
        read_digitalsurf(path)


def test_comment_parser_handles_sections_and_scalars():
    parsed = parse_comment("$_Header\n$Grating=600\n$Unit=nm\nfree text\n")

    assert parsed["Header"]["Grating"] == 600
    assert parsed["Header"]["Unit"] == "nm"
