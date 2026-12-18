"""Tests for the canonical data model."""

from __future__ import annotations

import numpy as np
import pytest
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance


def test_axis_is_always_float64_and_flat():
    axis = Axis([1, 2, 3], unit="cm-1")
    assert axis.values.dtype == np.float64
    assert axis.values.ndim == 1
    assert axis.size == 3
    assert axis.unit == "cm-1"


def test_axis_detects_direction():
    assert Axis([1, 2, 3]).is_increasing()
    assert not Axis([3, 2, 1]).is_increasing()


def test_dataset_rejects_mismatched_shapes():
    with pytest.raises(FormatError):
        Dataset(x=Axis([1, 2, 3]), y=np.zeros(4))


def test_dataset_rejects_3d_y():
    with pytest.raises(FormatError):
        Dataset(x=Axis([1, 2]), y=np.zeros((2, 2, 2)))


def test_dataset_series_access():
    ys = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
    ds = Dataset.from_arrays([0, 1, 2], ys)
    assert ds.n_points == 3
    assert ds.n_series == 2
    x, y = ds.series(1)
    assert x.tolist() == [0.0, 1.0, 2.0]
    assert y.tolist() == [2.0, 4.0, 6.0]


def test_dataset_to_2d_promotes_single_series():
    ds = Dataset.from_arrays([0, 1], [1.0, 2.0])
    assert ds.to_2d().shape == (2, 1)


def test_metadata_dotted_paths():
    meta = Metadata()
    meta.set_path("acq.instrument.model", "Acme 5000")
    assert meta.get_path("acq.instrument.model") == "Acme 5000"
    assert meta.get_path("acq.missing", "fallback") == "fallback"


def test_with_provenance_keeps_data():
    ds = Dataset.from_arrays([0, 1], [1.0, 2.0])
    out = ds.with_provenance(Provenance(format_name="demo"))
    assert out.provenance.format_name == "demo"
    assert out.x.values.tolist() == ds.x.values.tolist()
