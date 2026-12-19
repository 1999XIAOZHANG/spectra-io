"""Regression tests for content that sits past the old 4 KiB probe window.

SPECS and NeXus both have long headers: a SpecsLab 2 comment / DOCTYPE block
pushes the first ``specs.de`` type id past 4 KiB, and an HDF5 object header may
follow a long user block or many root groups. The core window is 64 KiB
(``spectra_io.sniff.DEFAULT_HEAD_BYTES``) so both are still claimed by content
instead of falling through to "unknown" (SPECS) or the generic HDF5 plugin
(NeXus).

The tests also pin the remaining boundary: content past the window is *not*
claimed, which keeps detection a prefix read rather than a whole-file scan.
"""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.specs_xml import build_specs_xml
from spectra_io import Registry, UnknownFormatError, read_dataset
from spectra_io.sniff import DEFAULT_HEAD_BYTES
from spectra_io_specs_xml import plugin as specs_plugin

SPECS_MARKER = b"specs.de"


def _padded_specs_xml(*, padding: int) -> bytes:
    """A SpecsLab 2 document with a long comment before the DOCTYPE.

    XML comments are legal anywhere in the prolog, so the reader still parses
    the document; only the offset of the first ``specs.de`` moves.
    """
    document = build_specs_xml()
    doctype = "<!DOCTYPE any ["
    assert doctype in document
    padding_comment = "<!-- " + "x" * padding + " -->\n"
    return document.replace(doctype, padding_comment + doctype, 1).encode("utf-8")


def test_the_specs_fixture_starts_inside_the_window():
    assert 0 < _padded_specs_xml(padding=0).find(SPECS_MARKER) < 4096


def test_specs_type_ids_past_four_kib_are_still_detected(tmp_path):
    raw = _padded_specs_xml(padding=8192)
    offset = raw.find(SPECS_MARKER)
    assert 4096 < offset < DEFAULT_HEAD_BYTES

    path = tmp_path / "long-header.xml"
    path.write_bytes(raw)

    # The old window alone is not enough, which is why the core had to grow.
    assert specs_plugin.detector(raw[:4096], ".xml") is False
    assert specs_plugin.detector(raw[:DEFAULT_HEAD_BYTES], ".xml") is True

    registry = Registry([specs_plugin])
    assert registry.detect(path).name == "specs-xml"

    dataset = read_dataset(path, registry=registry)
    assert dataset.provenance.format_name == "specs-xml"
    assert dataset.metadata["specs.region_count"] == 2
    assert len(dataset.signals) == 2


def test_specs_type_ids_past_the_window_lose_content_evidence(tmp_path):
    raw = _padded_specs_xml(padding=DEFAULT_HEAD_BYTES + 4096)
    assert raw.find(SPECS_MARKER) > DEFAULT_HEAD_BYTES
    assert specs_plugin.detector(raw[:DEFAULT_HEAD_BYTES], ".xml") is False

    # ``.xml`` alone still claims SPECS by extension, but only with the weak
    # extension score: another ``.xml`` plugin at a lower priority would win.
    path = tmp_path / "far-header.xml"
    path.write_bytes(raw)
    registry = Registry([specs_plugin])
    assert registry.detect(path).name == "specs-xml"

    # Without the shared extension there is no evidence left at all.
    bare = tmp_path / "far-header.dat"
    bare.write_bytes(raw)
    with pytest.raises(UnknownFormatError):
        registry.detect(bare)


HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"


def _synthetic_hdf5(*, marker_offset: int) -> bytes:
    """An HDF5 superblock followed by filler and the NeXus class markers."""
    filler = b"\x00" * (marker_offset - len(HDF5_SIGNATURE))
    return HDF5_SIGNATURE + filler + b"NX_class" + b"NXentry" + b"NXdata"


def _build_long_header_nexus(tmp_path, *, padding_bytes: int):
    """A real NeXus file whose root groups are preceded by padding groups."""
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "long-header.h5"
    with h5py.File(path, "w") as handle:
        for index in range(8):
            group = handle.create_group(f"padding_{index:02d}")
            group.attrs["note"] = "x" * padding_bytes
        entry = handle.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        entry.create_dataset("definition", data="NXxas")
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        data.attrs["signal"] = "counts"
        data.attrs["axes"] = ["energy"]
        energy = data.create_dataset("energy", data=np.arange(8.0))
        energy.attrs["units"] = "eV"
        counts = data.create_dataset("counts", data=np.arange(8.0))
        counts.attrs["units"] = "counts"
    return path


def test_a_real_nexus_entry_past_four_kib_is_detected(tmp_path):
    from spectra_io_hdf5 import plugin as hdf5_plugin
    from spectra_io_nexus import plugin as nexus_plugin

    path = _build_long_header_nexus(tmp_path, padding_bytes=1000)
    raw = path.read_bytes()
    offset = raw.find(b"NX_class")
    assert 4096 < offset < DEFAULT_HEAD_BYTES

    assert nexus_plugin.detector(raw[:4096], ".h5") is False
    assert nexus_plugin.detector(raw[:DEFAULT_HEAD_BYTES], ".h5") is True

    registry = Registry([hdf5_plugin, nexus_plugin])
    assert registry.detect(path).name == "nexus"

    dataset = read_dataset(path, registry=registry)
    assert dataset.provenance.format_name == "nexus"
    assert dataset.n_points == 8


def test_a_nexus_entry_past_the_window_falls_back_to_the_container(tmp_path):
    from spectra_io_hdf5 import plugin as hdf5_plugin
    from spectra_io_nexus import plugin as nexus_plugin

    path = _build_long_header_nexus(tmp_path, padding_bytes=10_000)
    raw = path.read_bytes()
    assert raw.find(b"NX_class") > DEFAULT_HEAD_BYTES

    assert nexus_plugin.detector(raw[:DEFAULT_HEAD_BYTES], ".h5") is False
    assert Registry([hdf5_plugin, nexus_plugin]).detect(path).name == "hdf5"


def test_the_nexus_window_is_covered_without_h5py(tmp_path, monkeypatch):
    """The window contract is testable without the optional HDF5 extra."""
    import spectra_io_nexus
    from spectra_io_hdf5 import plugin as hdf5_plugin
    from spectra_io_nexus import plugin as nexus_plugin

    monkeypatch.setattr(spectra_io_nexus, "_h5py_available", lambda: True)
    raw = _synthetic_hdf5(marker_offset=20 * 1024)
    path = tmp_path / "synthetic.h5"
    path.write_bytes(raw)

    assert nexus_plugin.detector(raw[:4096], ".h5") is False
    assert nexus_plugin.detector(raw, ".h5") is True
    assert Registry([hdf5_plugin, nexus_plugin]).detect(path).name == "nexus"
