"""Tests for the NeXus NXentry/NXdata plugin."""

from __future__ import annotations

import sys

import numpy as np
import pytest
from fixtures_gen.hdf5 import build_hdf5
from fixtures_gen.nexus import (
    build_nexus,
    build_nexus_2d,
    build_nexus_descending,
    build_nexus_missing_units,
    build_nexus_multiple_entries,
    build_nexus_without_nxdata,
    counts,
    energy_axis,
)
from spectra_io import (
    PRIORITY_VENDOR_DETECTOR,
    FormatError,
    MissingExtraError,
    Registry,
)
from spectra_io_hdf5 import plugin as hdf5_plugin
from spectra_io_nexus import has_hdf5_signature, plugin, read_nexus
from spectra_io_nexus.constants import HDF5_SIGNATURE, MAX_DATASET_BYTES

pytest.importorskip("h5py")


def _write(tmp_path, data: bytes, name: str = "sample.nxs"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_plugin_declares_the_nexus_contract():
    assert plugin.name == "nexus"
    assert plugin.vendor == "NeXus"
    assert {".nxs", ".h5", ".hdf5"} <= set(plugin.extensions)
    assert plugin.priority == PRIORITY_VENDOR_DETECTOR
    assert plugin.experimental is True
    # The HDF5 signature is a container fact, not a NeXus format magic.
    assert plugin.magic == ()
    assert plugin.detector is not None


def test_signature_is_found_at_offset_zero_and_512():
    assert has_hdf5_signature(HDF5_SIGNATURE + b"\x00" * 8)
    assert has_hdf5_signature(b"\x00" * 512 + HDF5_SIGNATURE)
    assert not has_hdf5_signature(b"\x00" * 512)


def test_detection_needs_the_hdf5_signature_and_the_suffix(tmp_path):
    build_nexus(tmp_path / "sample.h5", points=8)
    head = (tmp_path / "sample.h5").read_bytes()[:4096]

    assert plugin.detector(head, ".h5") is True
    assert plugin.detector(b"\x00" * 4096, ".h5") is False
    assert plugin.detector(head, ".dat") is False


def test_a_nexus_file_is_detected_before_the_generic_hdf5_plugin(tmp_path):
    path = build_nexus(tmp_path / "sample.h5", points=8)
    registry = Registry([hdf5_plugin, plugin])

    assert registry.detect(path).name == "nexus"


def test_a_plain_hdf5_file_stays_with_the_generic_plugin(tmp_path):
    path = tmp_path / "spectra.h5"
    build_hdf5(path, points=8, series=2)
    registry = Registry([hdf5_plugin, plugin])

    assert registry.detect(path).name == "hdf5"


def test_the_nxs_suffix_routes_to_nexus(tmp_path):
    path = build_nexus(tmp_path / "sample.nxs", points=8)
    registry = Registry([hdf5_plugin, plugin])

    assert registry.detect(path).name == "nexus"


def test_an_nxentry_without_nxdata_is_detected_then_rejected(tmp_path):
    path = build_nexus_without_nxdata(tmp_path / "sample.nxs")
    registry = Registry([hdf5_plugin, plugin])

    assert registry.detect(path).name == "nexus"
    with pytest.raises(FormatError, match="no NXdata"):
        read_nexus(path)


def test_reads_a_one_dimensional_nxxas(tmp_path):
    path = build_nexus(tmp_path / "xas.nxs", definition="NXxas", points=16)

    dataset = read_nexus(path)

    assert dataset.n_points == 16
    assert dataset.n_series == 1
    assert dataset.x.unit == "eV"
    assert dataset.x.label == "energy"
    assert dataset.x.is_increasing()
    assert np.allclose(dataset.x.values, energy_axis(16))
    assert np.allclose(dataset.y, counts(16))
    assert dataset.signals[0].role == "sample"
    assert dataset.signals[0].name == "data"
    assert dataset.metadata["vendor"]["definition"] == "NXxas"
    assert dataset.metadata["vendor"]["entry"] == "entry"
    assert dataset.metadata["vendor"]["instrument"] == "spectra-io simulator"
    assert dataset.metadata["vendor"]["source"] == "Synchrotron X-ray"
    assert dataset.metadata["nexus.signal_units"] == "counts"
    assert dataset.metadata["nexus.signal_dataset"] == "/entry/data/counts"
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "nexus"


def test_definition_is_metadata_only(tmp_path):
    path = build_nexus(tmp_path / "unknown.nxs", definition="NXunknown", points=8)

    dataset = read_nexus(path)

    assert dataset.metadata["nexus.definition"] == "NXunknown"
    assert dataset.n_points == 8


def test_reads_a_two_dimensional_nxmpes(tmp_path):
    path = build_nexus_2d(tmp_path / "mpes.nxs", points=8, series=3)

    dataset = read_nexus(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 3
    assert dataset.primary.dims == ("x", "series")
    assert dataset.primary.coord("series").unit == "degree"
    assert dataset.primary.coord("series").values[0] == -5.0
    assert dataset.primary.coord("series").values[-1] == 5.0
    assert np.allclose(dataset.y, counts(8, series=3))
    assert dataset.metadata["nexus.definition"] == "NXmpes"
    assert dataset.metadata["nexus.axes"] == ["energy", "angle"]


def test_a_descending_axis_is_reversed(tmp_path):
    path = build_nexus_descending(tmp_path / "xps.nxs", points=8, series=2)

    dataset = read_nexus(path)

    assert dataset.x.is_increasing()
    assert dataset.x.values[0] == 700.0
    assert dataset.x.values[-1] == 707.0
    assert np.allclose(dataset.y, counts(8, series=2))
    assert dataset.metadata["nexus.axis_reversed"] is True


def test_missing_units_are_reported_not_invented(tmp_path):
    path = build_nexus_missing_units(tmp_path / "nounits.nxs", points=8)

    dataset = read_nexus(path)

    assert dataset.x.unit is None
    assert dataset.metadata["nexus.signal_units"] is None
    assert dataset.metadata["nexus.axis_units_missing"] == ["energy"]


def test_the_old_signal_flag_selects_the_dataset(tmp_path):
    path = build_nexus(tmp_path / "old.nxs", points=8, old_signal_flag=True)

    dataset = read_nexus(path)

    assert dataset.n_points == 8
    assert np.allclose(dataset.y, counts(8))


def test_absolute_axes_are_resolved(tmp_path):
    path = build_nexus(tmp_path / "absolute.nxs", points=8, absolute_axes=True)

    dataset = read_nexus(path)

    assert np.allclose(dataset.x.values, energy_axis(8))
    assert dataset.metadata["nexus.axes"] == ["/entry/data/energy"]


def test_a_parent_relative_axis_is_resolved(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "parent.nxs"
    with h5py.File(path, "w") as handle:
        entry = handle.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        energy = entry.create_dataset("energy", data=energy_axis(8))
        energy.attrs["units"] = "eV"
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data.attrs["signal"] = "counts"
        data.attrs["axes"] = ["../energy"]
        data.create_dataset("counts", data=counts(8))

    dataset = read_nexus(path)

    assert np.allclose(dataset.x.values, energy_axis(8))
    assert dataset.x.label == "energy"


def test_multiple_entries_become_multiple_signals(tmp_path):
    path = build_nexus_multiple_entries(tmp_path / "two.nxs", points=8)

    dataset = read_nexus(path)

    assert len(dataset.signals) == 2
    assert dataset.metadata["nexus.entries"] == ["entry", "entry_background"]
    assert dataset.metadata["nexus.entry"] == "entry"
    assert dataset.signals[1].name == "data"
    assert not np.allclose(dataset.signals[0].values, dataset.signals[1].values)


def test_a_plain_hdf5_file_is_not_nexus(tmp_path):
    path = tmp_path / "plain.h5"
    build_hdf5(path, points=8, series=2)

    with pytest.raises(FormatError, match="no root group"):
        read_nexus(path)


def test_a_dataset_over_the_size_limit_is_refused(tmp_path):
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "huge.nxs"
    with h5py.File(path, "w") as handle:
        entry = handle.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data.attrs["signal"] = "counts"
        data.attrs["axes"] = ["energy"]
        data.create_dataset(
            "counts",
            shape=(MAX_DATASET_BYTES // 8 + 1,),
            dtype="f8",
            chunks=True,
        )
        data.create_dataset("energy", data=np.arange(8.0))

    with pytest.raises(FormatError, match="too large"):
        read_nexus(path)


def test_missing_extra_returns_false_from_the_detector_and_raises_from_the_reader(
    tmp_path, monkeypatch
):
    path = build_nexus(tmp_path / "sample.nxs", points=8)
    head = path.read_bytes()[:4096]
    monkeypatch.setitem(sys.modules, "h5py", None)

    assert plugin.detector(head, ".nxs") is False
    with pytest.raises(MissingExtraError) as info:
        read_nexus(path)

    assert info.value.extra == "hdf5"
    assert info.value.package == "h5py"
    assert "spectra-io-nexus[hdf5]" in str(info.value)


def test_without_h5py_the_nxs_suffix_still_selects_nexus(tmp_path, monkeypatch):
    path = build_nexus(tmp_path / "sample.nxs", points=8)
    registry = Registry([hdf5_plugin, plugin])
    monkeypatch.setitem(sys.modules, "h5py", None)

    assert registry.detect(path).name == "nexus"
    with pytest.raises(MissingExtraError):
        registry.detect(path).reader(path)
