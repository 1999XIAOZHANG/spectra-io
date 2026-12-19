"""Tests for the VAMAS / ISO 14976 XPS plugin."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.vamas_xps import (
    build_vamas,
    build_vamas_additional_parameters,
    build_vamas_inclusion,
    build_vamas_irregular,
    build_vamas_irregular_multivariable,
    build_vamas_multivariable,
    build_vamas_non_finite,
    build_vamas_non_monotonic,
    build_vamas_region_mismatch,
    build_vamas_regions,
    build_vamas_zero_ordinates,
)
from spectra_io import FormatError, Registry
from spectra_io_csv import plugin as csv_plugin
from spectra_io_vamas_xps import detect, plugin

ROOT = Path(__file__).resolve().parents[5]


def _write(tmp_path, text, name="synthetic.vms"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_regular_blocks_become_regions(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas()))

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["survey", "C 1s"]
    assert dataset.signals[0].n_points == 1201
    assert dataset.signals[1].n_points == 201
    assert dataset.metadata["vamas.exp_mode"] == "NOEXP"
    assert dataset.metadata["vamas.scan_mode"] == "REGULAR"
    assert dataset.metadata["vamas.blocks"] == 2
    assert dataset.metadata["vamas.regions"] == ["survey", "C 1s"]


def test_the_binding_energy_axis_is_ascending(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas()))

    assert dataset.x.is_increasing()
    assert dataset.x.unit == "eV"
    assert dataset.x.label == "binding energy"
    assert dataset.metadata["x.reordered"] is True
    assert dataset.metadata["vamas.region_records"][0]["reordered"] is True


def test_the_region_metadata_is_recorded_per_block(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas()))
    records = dataset.metadata["vamas.region_records"]

    assert records[0]["pass_energy"] == pytest.approx(100.0)
    assert records[0]["analyser_mode"] == "FAT"
    assert records[1]["species"] == "C"
    assert records[1]["transition"] == "1s"
    assert records[1]["scans"] == 10
    assert records[1]["dwell_time"] == pytest.approx(200.0)


def test_the_photoemission_peak_sits_where_it_should(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas()))
    peak = int(np.argmax(dataset.signals[0].values))

    assert abs(dataset.x.values[peak] - 284.8) < 2.0


def test_an_irregular_scan_is_read_from_the_stored_abscissa(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_irregular()))

    assert dataset.n_points == 121
    assert dataset.x.is_increasing()
    assert dataset.metadata["vamas.scan_mode"] == "IRREGULAR"
    assert dataset.metadata["vamas.region_records"][0]["variables"] == ["Intensity"]
    # The stored grid is not uniform, so the spacing must vary.
    steps = np.diff(dataset.x.values)
    assert steps.max() > steps.min()


def test_the_inclusion_list_lets_a_block_omit_most_slots(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_inclusion()))

    assert len(dataset.signals) == 2
    records = dataset.metadata["vamas.region_records"]
    assert records[1]["technique"] == "XPS"
    assert records[1]["pass_energy"] == pytest.approx(20.0)
    assert records[1]["n_points"] == 201
    assert records[0]["region"] == "survey"
    assert records[1]["region"] == "narrow"


def test_the_file_is_recognised_by_its_first_line(tmp_path):
    head = _write(tmp_path, build_vamas()).read_bytes()[:4096]

    assert detect(head, ".vms")
    assert detect(head, "")
    assert not detect(head, ".txt")


def test_a_non_vamas_text_is_not_claimed(tmp_path):
    head = b"# comment\n5.0,100\n"

    assert not detect(head, ".vms")


def test_a_vamas_file_is_not_ambiguous_with_the_csv_reader(tmp_path):
    path = _write(tmp_path, build_vamas())
    registry = Registry([plugin, csv_plugin])

    assert registry.detect(path).name == "vamas-xps"


def test_mapping_mode_is_rejected(tmp_path):
    text = build_vamas().replace("\nREGULAR\n", "\nMAPPING\n", 1)
    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, text))

    assert "MAPPING" in str(info.value)


def test_an_unknown_scan_mode_is_rejected(tmp_path):
    text = build_vamas().replace("\nREGULAR\n", "\nWHATEVER\n", 1)
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, text))


def test_a_foreign_first_line_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, "not a vamas file\n"))


def test_a_truncated_file_is_rejected(tmp_path):
    lines = build_vamas().splitlines()
    truncated = "\n".join(lines[:60]) + "\n"
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, truncated))


def test_an_empty_file_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, ""))


def test_the_committed_fixture_matches_the_generator():
    fixture = ROOT / "tests" / "fixtures" / "vamas-xps" / "sample.vms"

    assert fixture.read_text(encoding="utf-8") == build_vamas()
    dataset = plugin.reader(fixture)
    assert [signal.name for signal in dataset.signals] == ["survey", "C 1s"]


def test_three_regions_keep_their_own_axis(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_regions()))

    assert [signal.name for signal in dataset.signals] == ["survey", "C 1s", "O 1s"]
    assert [signal.n_points for signal in dataset.signals] == [201, 101, 101]
    assert dataset.metadata["vamas.exp_mode"] == "NORM"
    assert dataset.metadata["vamas.declared_regions"] == 3
    assert dataset.metadata["vamas.declared_regions_match_blocks"] is True
    assert dataset.metadata["vamas.region_split"] == "one_block_per_region"


def test_a_regular_block_splits_into_one_signal_per_variable(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_multivariable()))

    assert [signal.name for signal in dataset.signals] == ["C 1s", "C 1s Background"]
    assert all(signal.n_points == 11 for signal in dataset.signals)
    assert not np.allclose(
        dataset.signals[0].values, dataset.signals[1].values
    )
    assert dataset.metadata["vamas.region_records"][0]["variables"] == [
        "Intensity",
        "Background",
    ]


def test_an_irregular_block_splits_into_one_signal_per_variable(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_irregular_multivariable()))

    assert [signal.name for signal in dataset.signals] == ["O 1s", "O 1s Background"]
    assert dataset.metadata["vamas.scan_mode"] == "IRREGULAR"
    steps = np.diff(dataset.signals[0].coords["x"].values)
    assert steps.max() > steps.min()


def test_zero_ordinate_count_is_rejected(tmp_path):
    with pytest.raises(FormatError, match="fewer than one ordinate"):
        plugin.reader(_write(tmp_path, build_vamas_zero_ordinates()))


def test_a_non_finite_ordinate_is_rejected(tmp_path):
    with pytest.raises(FormatError, match="non-finite"):
        plugin.reader(_write(tmp_path, build_vamas_non_finite()))


def test_a_non_monotonic_abscissa_is_rejected(tmp_path):
    with pytest.raises(FormatError, match="not monotonic"):
        plugin.reader(_write(tmp_path, build_vamas_non_monotonic()))


def test_a_declared_region_count_mismatch_is_reported_not_guessed(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_region_mismatch()))

    assert len(dataset.signals) == 2
    assert dataset.metadata["vamas.declared_regions"] == 3
    assert dataset.metadata["vamas.declared_regions_match_blocks"] is False


def test_additional_parameters_and_comments_are_kept(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_vamas_additional_parameters()))
    record = dataset.metadata["vamas.region_records"][0]

    assert record["additional_parameters"] == {"operator note": "calibrated text"}
    assert record["comments"] == ["synthetic spectrum"]
    assert dataset.metadata["vamas.header_comments"] == ["Synthetic survey and narrow scans"]
