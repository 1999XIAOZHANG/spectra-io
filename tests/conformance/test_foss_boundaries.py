"""FOSS boundary behaviour must hold through the registry, not only directly."""

from __future__ import annotations

import pytest
from fixtures_gen.foss_nsas_da import build_cn, build_da
from fixtures_gen.foss_winisi import build_winisi
from spectra_io import FormatError, Registry, read_dataset
from spectra_io_foss_nsas_da import plugin as nsas_plugin
from spectra_io_foss_winisi import plugin as winisi_plugin


def _registry():
    return Registry([winisi_plugin, nsas_plugin])


def test_a_winisi_file_without_an_index_is_routed_by_its_header(tmp_path):
    path = tmp_path / "sample.nir"
    path.write_bytes(build_winisi(file_type=1, constituents=0, samples=2, with_trailer=False))

    dataset = read_dataset(path, registry=_registry())

    assert dataset.n_series == 2
    assert dataset.metadata["foss_winisi.layout"] == "unindexed"


def test_the_ambiguous_winisi_span_is_resolved_by_the_index(tmp_path):
    indexed = tmp_path / "indexed.nir"
    indexed.write_bytes(build_winisi(file_type=1, constituents=0, samples=32))
    plain = tmp_path / "plain.nir"
    plain.write_bytes(build_winisi(file_type=1, constituents=0, samples=33, with_trailer=False))

    registry = _registry()
    assert read_dataset(indexed, registry=registry).metadata["foss_winisi.layout"] == "indexed"
    assert read_dataset(plain, registry=registry).metadata["foss_winisi.layout"] == "unindexed"


@pytest.mark.parametrize("points", [700, 1050, 1700, 4200])
def test_every_supported_nsas_geometry_is_routed(tmp_path, points):
    path = tmp_path / f"geometry-{points}.DA"
    path.write_bytes(build_da(points=points, samples=1))

    dataset = read_dataset(path, registry=_registry())

    assert dataset.n_points == points
    assert dataset.metadata["foss_nsas_da.geometry_supported"] is True


def test_a_vision_nsas_file_is_rejected_after_extension_routing(tmp_path):
    data = bytearray(build_da(points=700, samples=1))
    data[0x0E:0x10] = (3101).to_bytes(2, "little")
    path = tmp_path / "vision.da"
    path.write_bytes(bytes(data))

    assert not nsas_plugin.detector(bytes(data), ".da")
    with pytest.raises(FormatError, match="Vision"):
        read_dataset(path, registry=_registry())


def test_nsas_reference_values_survive_the_registry_round_trip(tmp_path):
    path = tmp_path / "beer.da"
    path.write_bytes(build_da(points=700, samples=1, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=1, constituents=2))

    dataset = read_dataset(path, registry=_registry())

    assert dataset.metadata["foss_nsas_da.targets"] == [{"water": 1.5, "oil": 1.75}]
    assert dataset.metadata["foss_nsas_da.reference_slots"] == 32
