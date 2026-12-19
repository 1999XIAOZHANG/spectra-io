"""VAMAS region splitting and anomaly handling through the public API."""

from __future__ import annotations

import pytest
from fixtures_gen.vamas_xps import (
    build_vamas,
    build_vamas_irregular_multivariable,
    build_vamas_multivariable,
    build_vamas_non_finite,
    build_vamas_regions,
)
from spectra_io import FormatError, Registry, read_dataset
from spectra_io_csv import plugin as csv_plugin
from spectra_io_vamas_xps import plugin


def _registry():
    return Registry([plugin, csv_plugin])


def _write(tmp_path, text, name="sample.vms"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_regions_are_split_into_independent_signals(tmp_path):
    path = _write(tmp_path, build_vamas_regions())

    dataset = read_dataset(path, registry=_registry())

    assert [signal.name for signal in dataset.signals] == ["survey", "C 1s", "O 1s"]
    assert [signal.n_points for signal in dataset.signals] == [201, 101, 101]
    assert dataset.metadata["vamas.region_split"] == "one_block_per_region"


def test_regular_and_irregular_multivariable_blocks_split_the_same_way(tmp_path):
    registry = _registry()
    regular = read_dataset(
        _write(tmp_path, build_vamas_multivariable(), "regular.vms"), registry=registry
    )
    irregular = read_dataset(
        _write(tmp_path, build_vamas_irregular_multivariable(), "irregular.vms"), registry=registry
    )

    assert [signal.name for signal in regular.signals] == ["C 1s", "C 1s Background"]
    assert [signal.name for signal in irregular.signals] == ["O 1s", "O 1s Background"]


def test_a_non_finite_block_is_rejected_instead_of_guessed(tmp_path):
    path = _write(tmp_path, build_vamas_non_finite())

    with pytest.raises(FormatError, match="non-finite"):
        read_dataset(path, registry=_registry())


def test_detection_is_content_driven_for_both_scan_modes(tmp_path):
    regular = _write(tmp_path, build_vamas())
    irregular = _write(tmp_path, build_vamas_irregular_multivariable(), "irregular.vms")

    registry = _registry()
    assert registry.detect(regular).name == "vamas-xps"
    assert registry.detect(irregular).name == "vamas-xps"
