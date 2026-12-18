"""Tests for the multi-signal and multidimensional data model."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import (
    ROLE_BACKGROUND,
    ROLE_INTERFEROGRAM,
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)


def test_signal_accepts_multidimensional_coordinates():
    values = np.arange(2 * 3 * 4, dtype=np.float64).reshape(2, 3, 4)
    cube = Signal(
        values=values,
        dims=("row", "column", "wavelength"),
        coords={
            "row": Axis([0.0, 1.0], unit="um", label="row"),
            "column": Axis([10.0, 20.0, 30.0], unit="um", label="column"),
            "wavelength": Axis([400.0, 500.0, 600.0, 700.0], unit="nm", label="wavelength"),
        },
        axis_dim="wavelength",
    )

    assert cube.ndim == 3
    assert cube.shape == (2, 3, 4)
    assert cube.n_points == 4
    assert cube.n_series == 6
    assert cube.x.unit == "nm"
    assert cube.to_2d().shape == (4, 6)

    x, y = cube.series(4)
    assert np.array_equal(x, cube.x.values)
    assert np.array_equal(y, values[1, 1, :])


def test_dataset_holds_sample_background_and_interferogram():
    x = Axis([400.0, 500.0, 600.0], unit="cm-1")
    sample = Signal(values=[1.0, 2.0, 3.0], dims=("x",), coords={"x": x}, name="sample")
    background = Signal(
        values=[0.5, 0.5, 0.5],
        dims=("x",),
        coords={"x": x},
        role=ROLE_BACKGROUND,
        name="background",
    )
    interferogram = Signal(
        values=np.arange(8, dtype=np.float64),
        dims=("x",),
        coords={"x": Axis(np.arange(8), unit="points", label="OPD")},
        role=ROLE_INTERFEROGRAM,
        name="sample",
    )
    provenance = Provenance(format_name="demo", producer="tests")
    metadata = Metadata({"sample.id": "S1"})

    dataset = Dataset.from_signals(
        [sample, background, interferogram],
        metadata=metadata,
        provenance=provenance,
    )

    assert dataset.primary is sample
    assert dataset.sample is sample
    assert dataset.background is background
    assert dataset.interferogram is interferogram
    assert dataset.reference is None
    assert dataset.roles == (ROLE_SAMPLE, ROLE_BACKGROUND, ROLE_INTERFEROGRAM)
    assert dataset.get_signal(role="background") is background
    assert dataset.get_signal(name="sample") is sample
    assert dataset.x is x
    assert np.array_equal(dataset.y, sample.values)
    assert dataset.n_points == 3
    assert dataset.n_series == 1

    copied = dataset.with_provenance(provenance)
    assert copied.provenance is provenance
    assert copied.metadata is metadata
    assert copied.background is background


def test_hyperspectral_cube_through_dataset():
    values = np.arange(2 * 2 * 5, dtype=np.float64).reshape(2, 2, 5)
    cube = Signal(
        values=values,
        dims=("x", "y", "wavelength"),
        coords={
            "x": Axis([0.0, 1.0], label="x"),
            "y": Axis([10.0, 20.0], label="y"),
            "wavelength": Axis([400.0, 450.0, 500.0, 550.0, 600.0], unit="nm"),
        },
        axis_dim="wavelength",
    )
    dataset = Dataset.from_signal(cube)

    assert dataset.x.unit == "nm"
    assert dataset.n_points == 5
    assert dataset.n_series == 4
    assert dataset.to_2d().shape == (5, 4)
    assert dataset.y.shape == (5, 4)

    x, y = dataset.series(3)
    assert np.array_equal(y, values[1, 1, :])

    single = dataset.select(3)
    assert len(single.signals) == 1
    assert single.signals[0].dims == ("wavelength",)
    assert np.array_equal(single.y, values[1, 1, :])


def test_signal_roles_and_names_survive_with_signal_and_normalized():
    sample = Signal(
        values=[1.0, -4.0, 2.0],
        dims=("x",),
        coords={"x": Axis([1.0, 2.0, 3.0])},
    )
    dataset = Dataset.from_signal(sample)
    background = Signal(
        values=[2.0, 2.0, 2.0],
        dims=("x",),
        coords={"x": Axis([1.0, 2.0, 3.0])},
        role=ROLE_BACKGROUND,
        name="background",
    )
    reference = Signal(
        values=[1.0, 1.0, 1.0],
        dims=("x",),
        coords={"x": Axis([1.0, 2.0, 3.0])},
        role=ROLE_REFERENCE,
        name="reference",
    )

    extended = dataset.with_signal(background)
    assert extended.primary is sample
    assert extended.background is background

    promoted = dataset.with_signal(reference, primary=True)
    assert promoted.primary is reference
    assert promoted.sample is sample

    normalized = extended.normalized()
    assert normalized.roles == (ROLE_SAMPLE, ROLE_BACKGROUND)
    assert float(np.max(np.abs(normalized.primary.values))) == 1.0
    assert float(np.max(np.abs(normalized.background.values))) == 1.0


def test_to_table_can_select_a_signal():
    x = Axis([1.0, 2.0])
    sample = Signal(values=[1.0, 2.0], dims=("x",), coords={"x": x})
    background = Signal(
        values=[10.0, 20.0],
        dims=("x",),
        coords={"x": x},
        role=ROLE_BACKGROUND,
        name="bg",
    )
    dataset = Dataset.from_signals([sample, background])

    assert np.array_equal(dataset.to_table()["y0"], [1.0, 2.0])
    table = dataset.to_table(signal="bg")
    assert np.array_equal(table["y0"], [10.0, 20.0])


def test_to_table_keeps_the_signal_role_as_a_column():
    x = Axis([1.0, 2.0])
    sample = Signal(values=[1.0, 2.0], dims=("x",), coords={"x": x})
    background = Signal(
        values=[10.0, 20.0],
        dims=("x",),
        coords={"x": x},
        role=ROLE_BACKGROUND,
        name="bg",
    )
    dataset = Dataset.from_signals([sample, background])

    table = dataset.to_table()
    assert set(table) == {"x", "y0", "role"}
    assert list(table["role"]) == [ROLE_SAMPLE, ROLE_SAMPLE]

    background_table = dataset.to_table(signal="bg")
    assert list(background_table["role"]) == [ROLE_BACKGROUND, ROLE_BACKGROUND]


def test_legacy_dataset_is_a_single_sample_signal():
    dataset = Dataset.from_arrays([1.0, 2.0, 3.0], [4.0, 5.0, 6.0], unit="cm-1")
    assert len(dataset.signals) == 1
    signal = dataset.signals[0]
    assert signal.role == ROLE_SAMPLE
    assert signal.dims == ("x",)
    assert signal.coords["x"].unit == "cm-1"
    assert dataset.z is None

    matrix = Dataset(x=[1.0, 2.0], y=[[1.0, 2.0], [3.0, 4.0]], z=[0.0, 1.0])
    assert matrix.signals[0].dims == ("x", "series")
    assert matrix.n_series == 2
    assert matrix.z is not None
    assert np.array_equal(matrix.z.values, [0.0, 1.0])


def test_legacy_two_dimensional_dataset_without_z_keeps_z_empty():
    dataset = Dataset(x=[1.0, 2.0], y=[[1.0, 2.0], [3.0, 4.0]])
    assert dataset.n_series == 2
    assert dataset.z is None
    assert "series" in dataset.signals[0].coords


def test_signal_rejects_inconsistent_shapes_and_dimensions():
    with pytest.raises(FormatError):
        Signal(values=np.zeros((2, 3)), dims=("x",), coords={"x": Axis([0.0, 1.0])})
    with pytest.raises(FormatError):
        Signal(
            values=np.zeros((2, 2)),
            dims=("x", "x"),
            coords={"x": Axis([0.0, 1.0])},
        )
    with pytest.raises(FormatError):
        Signal(
            values=np.zeros((2, 2)),
            dims=("x", "series"),
            coords={"x": Axis([0.0, 1.0]), "series": Axis([0.0])},
        )
    with pytest.raises(FormatError):
        Signal(values=np.zeros(2), dims=("x",), coords={})
    with pytest.raises(FormatError):
        Signal(values=np.zeros(2), dims=("x",), coords={"x": Axis([0.0, 1.0])}, axis_dim="y")


def test_dataset_rejects_invalid_multi_signal_construction():
    with pytest.raises(FormatError):
        Dataset.from_signals([])
    with pytest.raises(FormatError):
        Dataset(signals=(Signal(values=[1.0], dims=("x",), coords={"x": Axis([0.0])}),), primary=2)
    with pytest.raises(FormatError):
        Dataset(x=[0.0, 1.0], y=np.zeros((2, 2, 2)))
