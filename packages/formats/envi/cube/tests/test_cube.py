"""Tests for the ENVI cube and ERDAS LAN reader."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.envi_cube import (
    build_cube,
    build_header,
    build_lan,
    cube_values,
    lan_values,
)
from spectra_io import FormatError, Registry
from spectra_io_envi_cube import plugin


def _write_cube(tmp_path, name="sample.dat", **kwargs):
    payload, header = build_cube(**kwargs)
    path = tmp_path / name
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(header, encoding="utf-8")
    return path


def test_bsq_bil_bip_read_the_same_bytes(tmp_path):
    expected = cube_values(samples=16, lines=12, bands=8).astype(np.float64)
    first = None
    for interleave in ("bsq", "bil", "bip"):
        path = _write_cube(tmp_path, name=f"{interleave}.dat", interleave=interleave)
        dataset = plugin.reader(path)
        values = dataset.primary.values
        assert np.array_equal(values, expected), interleave
        if first is None:
            first = values
        else:
            assert np.array_equal(values, first)


@pytest.mark.parametrize("data_type", [1, 2, 3, 4, 5, 12])
@pytest.mark.parametrize("byte_order", [0, 1])
def test_data_types_and_byte_orders(tmp_path, data_type, byte_order):
    path = _write_cube(
        tmp_path,
        data_type=data_type,
        byte_order=byte_order,
        interleave="bil",
    )

    dataset = plugin.reader(path)

    expected = cube_values().astype(np.float64)
    assert np.array_equal(dataset.primary.values, expected)
    assert dataset.metadata["envi.data_type"] == data_type
    assert dataset.metadata["envi.byte_order"] == byte_order


def test_a_cube_is_one_three_dimensional_signal(tmp_path):
    path = _write_cube(tmp_path)

    dataset = plugin.reader(path)

    assert len(dataset.signals) == 1
    signal = dataset.primary
    assert signal.ndim == 3
    assert signal.dims == ("row", "col", "x")
    assert signal.shape == (12, 16, 8)
    assert signal.coord("row").size == 12
    assert signal.coord("col").size == 16
    assert signal.x.size == 8
    assert signal.x.unit == "nm"
    assert signal.x.values[0] == 400.0
    assert dataset.metadata["wavelength_source"] == "header"


def test_a_missing_header_names_the_expected_file(tmp_path):
    path = tmp_path / "sample.dat"
    payload, _ = build_cube()
    path.write_bytes(payload)

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "header" in str(excinfo.value)
    assert "sample.hdr" in str(excinfo.value)
    assert "export" in str(excinfo.value)


def test_without_wavelength_the_band_index_is_used(tmp_path):
    path = _write_cube(tmp_path, wavelengths=[])

    dataset = plugin.reader(path)

    assert np.array_equal(dataset.x.values, np.arange(8, dtype=np.float64))
    assert dataset.metadata["wavelength_source"] == "band_index"


def test_header_offset_and_payload_sibling(tmp_path):
    payload, header = build_cube(header_offset=64, data_type=12)
    payload_path = tmp_path / "image.img"
    payload_path.write_bytes(payload)
    (tmp_path / "image.img.hdr").write_text(header, encoding="utf-8")

    dataset = plugin.reader(payload_path)

    assert np.array_equal(dataset.primary.values, cube_values().astype(np.float64))


def test_a_short_payload_is_rejected(tmp_path):
    payload, header = build_cube()
    path = tmp_path / "short.dat"
    path.write_bytes(payload[:-8])
    path.with_suffix(".hdr").write_text(header, encoding="utf-8")

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_unknown_data_type_is_rejected(tmp_path):
    payload, header = build_cube()
    path = tmp_path / "unknown.dat"
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(header.replace("data type = 4", "data type = 6"), "utf-8")

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "data type" in str(excinfo.value)


def test_unknown_interleave_is_rejected(tmp_path):
    payload, header = build_cube()
    path = tmp_path / "unknown.dat"
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(
        header.replace("interleave = bsq", "interleave = bsp"), "utf-8"
    )

    with pytest.raises(FormatError):
        plugin.reader(path)


def test_lan_is_one_three_dimensional_signal(tmp_path):
    path = tmp_path / "indian_pines.lan"
    path.write_bytes(build_lan(rows=145, cols=145, bands=220))

    dataset = plugin.reader(path)

    # 145 x 145 pixels must stay one cube, not 21025 records.
    assert len(dataset.signals) == 1
    signal = dataset.primary
    assert signal.ndim == 3
    assert signal.shape == (145, 145, 220)
    assert signal.dims == ("row", "col", "x")
    assert dataset.x.size == 220
    assert dataset.metadata["wavelength_source"] == "band_index"
    assert dataset.metadata["erdas.interleave"] == "bil"

    expected = lan_values(rows=145, cols=145, bands=220).astype(np.float64)
    assert np.array_equal(signal.values, expected)
    assert np.array_equal(
        signal.values[0, 0],
        np.array([(index * 7) % 60000 for index in range(220)]),
    )


def test_lan_without_head74_is_rejected(tmp_path):
    path = tmp_path / "broken.lan"
    path.write_bytes(b"NOTLAN" + b"\x00" * 200)

    with pytest.raises(FormatError) as excinfo:
        plugin.reader(path)

    assert "HEAD74" in str(excinfo.value)


def test_lan_does_not_get_claimed_by_envi_sli(tmp_path):
    path = tmp_path / "image.lan"
    path.write_bytes(build_lan(rows=2, cols=3, bands=4))

    assert plugin.reader(path).primary.shape == (2, 3, 4)


def test_dat_does_not_conflict_with_envi_sli_or_text_tables(tmp_path):
    from spectra_io_envi_sli import plugin as sli_plugin
    from spectra_io_horiba_labspec import plugin as horiba_plugin
    from spectra_io_spectral_table import plugin as table_plugin

    registry = Registry([plugin, sli_plugin, table_plugin, horiba_plugin])

    binary = _write_cube(tmp_path)
    assert registry.detect(binary).name == "envi-cube"

    text = tmp_path / "notes.dat"
    text.write_text("wavelength,intensity\n400,1\n410,2\n420,3\n", encoding="utf-8")
    assert registry.detect(text).name == "spectral-table"

    library = tmp_path / "library.sli"
    library.write_bytes(build_cube()[0])
    library.with_suffix(".hdr").write_text(build_header(), encoding="utf-8")
    assert registry.detect(library).name == "envi-sli"


def test_plain_text_dat_stays_with_the_text_plugins(tmp_path):
    from spectra_io_horiba_labspec import plugin as horiba_plugin
    from spectra_io_spectral_table import plugin as table_plugin

    registry = Registry([plugin, table_plugin, horiba_plugin])

    plain = tmp_path / "export.dat"
    plain.write_text("400,0.1\n500,0.2\n600,0.3\n", encoding="utf-8")

    assert registry.detect(plain).name == "horiba-labspec"


def test_detects_the_lan_magic_from_content(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_lan(rows=2, cols=2, bands=2))

    with open(path, "rb") as handle:
        head = handle.read(16)

    assert plugin.detector(head, ".bin")
