"""Behaviour every plugin must share, whatever the format."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import (
    ROLE_BACKGROUND,
    Axis,
    Dataset,
    FormatError,
    Signal,
    read_dataset,
    write_dataset,
)
from spectra_io_csv import read_table, write_table


def test_single_series_round_trip(tmp_path, registry):
    x = np.linspace(400.0, 1600.0, 64)
    y = np.exp(-(((x - 1000.0) / 80.0) ** 2))
    dataset = Dataset.from_arrays(x, y, unit="cm-1")
    dataset.metadata["y.unit"] = "counts"

    path = tmp_path / "roundtrip.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)

    assert back.provenance is not None
    assert back.provenance.format_name == "jcamp-dx"
    assert np.allclose(back.x.values, x)
    assert np.allclose(back.y, y)
    assert back.x.unit == "cm-1"


def test_multi_series_round_trip(tmp_path, registry):
    x = np.linspace(0.0, 10.0, 32)
    ys = np.column_stack([x, x**2])
    dataset = Dataset.from_arrays(x, ys, unit="s")

    path = tmp_path / "multi.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)

    assert back.n_series == 2
    assert np.allclose(back.y, ys)


def test_format_is_detected_by_content(tmp_path, registry):
    x = np.linspace(0.0, 1.0, 8)
    dataset = Dataset.from_arrays(x, np.arange(8, dtype=float))

    path = tmp_path / "data.bin"
    write_dataset(path, dataset, format="jcamp-dx", registry=registry)
    back = read_dataset(path, registry=registry)
    assert back.n_points == 8


def test_axis_is_ascending_after_reading(tmp_path, registry):
    x = np.linspace(0.0, 1.0, 8)
    dataset = Dataset.from_arrays(x, np.arange(8, dtype=float))
    path = tmp_path / "axis.jdx"
    write_dataset(path, dataset, registry=registry)
    back = read_dataset(path, registry=registry)
    assert back.x.is_increasing()


def test_truncated_file_raises_format_error(tmp_path, registry):
    path = tmp_path / "broken.jdx"
    path.write_text("##TITLE=broken\n##XYDATA=XY\n1.0 2.0\n3.0\n", encoding="utf-8")
    with pytest.raises(FormatError):
        read_dataset(path, registry=registry)


def test_unknown_file_raises_unknown_format(tmp_path, registry):
    from spectra_io import UnknownFormatError

    path = tmp_path / "mystery.bin"
    path.write_bytes(b"nothing we know")
    with pytest.raises(UnknownFormatError):
        read_dataset(path, registry=registry)


def test_compound_extension_output_is_detected_back_to_its_writer(tmp_path):
    """A writer's own output must resolve to the same plugin on detection.

    ``allotrope-asm`` writes ``.asm.json``. Detection used to look at
    ``Path.suffix`` only, so that declaration could never match and the file was
    handed to another plugin (``shimadzu-uvprobe``), which then reported a
    vendor format error. Detection and output selection must agree on compound
    extensions (v1.5 audit P0-2).
    """
    from spectra_io import UnknownFormatError, default_registry

    registry = default_registry()
    x = np.linspace(400.0, 700.0, 8)
    dataset = Dataset.from_arrays(x, np.linspace(0.1, 0.9, 8), unit="nm")

    path = tmp_path / "spectrum.asm.json"
    write_dataset(path, dataset, registry=registry)

    assert registry.detect(path).name == "allotrope-asm"
    # ASM is write-only: the error must name that plugin, not a vendor format.
    with pytest.raises(UnknownFormatError) as info:
        read_dataset(path, registry=registry)
    assert "allotrope-asm" in str(info.value)


def test_csv_writer_exports_the_primary_signal_of_a_multisignal_dataset(tmp_path):
    x = Axis([400.0, 500.0, 600.0], unit="cm-1")
    sample = Signal(values=[1.0, 2.0, 3.0], dims=("x",), coords={"x": x})
    background = Signal(
        values=[10.0, 20.0, 30.0],
        dims=("x",),
        coords={"x": x},
        role=ROLE_BACKGROUND,
        name="background",
    )
    dataset = Dataset.from_signals([sample, background])

    path = tmp_path / "multisignal.csv"
    write_table(path, dataset)
    back = read_table(path)

    assert np.allclose(back.x.values, x.values)
    assert np.allclose(back.y, sample.values)
    assert back.n_series == 1


def test_csv_writer_flattens_a_hyperspectral_cube(tmp_path):
    values = np.arange(2 * 2 * 4, dtype=np.float64).reshape(2, 2, 4)
    cube = Signal(
        values=values,
        dims=("x", "y", "wavelength"),
        coords={
            "x": Axis([0.0, 1.0]),
            "y": Axis([10.0, 20.0]),
            "wavelength": Axis([400.0, 500.0, 600.0, 700.0], unit="nm"),
        },
        axis_dim="wavelength",
    )
    dataset = Dataset.from_signal(cube)

    path = tmp_path / "cube.csv"
    write_table(path, dataset)
    back = read_table(path)

    assert back.n_points == 4
    assert back.n_series == 4
    assert np.allclose(back.y, values.reshape(4, 4).T)
