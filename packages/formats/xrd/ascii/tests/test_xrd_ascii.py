"""Tests for the XRD ASCII plugin."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.xrd_ascii import build_ras, build_uxd, build_xy, build_xye
from spectra_io import FormatError, Registry
from spectra_io_csv import plugin as csv_plugin
from spectra_io_spectral_table import plugin as spectral_table_plugin
from spectra_io_xrd_ascii import detect, plugin

ROOT = Path(__file__).resolve().parents[5]


def _write(tmp_path, text, suffix=".xy"):
    path = tmp_path / f"synthetic{suffix}"
    path.write_text(text, encoding="utf-8")
    return path


def _uv_vis_xy() -> str:
    """A two-column UV-Vis export that must not look like a diffraction pattern."""
    lines = ["wavelength(nm),absorbance"]
    for index in range(120):
        wavelength = 400.0 + 2.0 * index
        lines.append(f"{wavelength:.1f},{0.8 * np.exp(-(((wavelength - 560.0) / 45.0) ** 2)):.6f}")
    return "\n".join(lines) + "\n"


def test_a_headered_xy_file_is_read(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xy()))

    assert dataset.n_points > 600
    assert dataset.n_series == 1
    assert dataset.x.unit == "deg"
    assert dataset.x.label == "2Theta"
    assert dataset.x.is_increasing()
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "xrd-ascii"
    assert dataset.metadata["xrd.variant"] == "xy"
    assert dataset.metadata["xrd.confidence"] == "reported"


def test_a_headerless_xy_file_is_detected_by_content(tmp_path):
    text = build_xy(header=False)
    head = text.encode("utf-8")[:4096]

    assert detect(head, ".xy")
    dataset = plugin.reader(_write(tmp_path, text))
    assert dataset.n_points > 600


def test_xye_keeps_the_estimated_standard_deviation(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_xye(), ".xye"))

    assert len(dataset.signals) == 2
    assert dataset.signals[1].name == "esd"
    assert dataset.metadata["xrd.esd"] is True
    assert np.all(dataset.signals[1].values > 0)


def test_ras_blocks_become_separate_scans(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_ras(blocks=2), ".ras"))

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["scan 1", "scan 2"]
    assert dataset.metadata["xrd.blocks"] == 2
    assert dataset.metadata["xrd.scan_axis"] == "2Theta/Theta"
    # The second block is scaled up but sits on the same angles.
    assert np.allclose(dataset.signals[1].x.values, dataset.signals[0].x.values)


def test_uxd_header_records_are_kept(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_uxd(), ".uxd"))

    assert dataset.n_points == 651
    assert dataset.x.unit == "deg"
    header = dataset.metadata["xrd.header"]
    assert any(line.startswith("_2Theta") for line in header)


def test_the_content_probe_rejects_a_uv_vis_xy_file():
    head = _uv_vis_xy().encode("utf-8")[:4096]

    assert not detect(head, ".xy")


def test_the_content_probe_ignores_csv_tables():
    head = build_xy().encode("utf-8")[:4096]

    assert not detect(head, ".csv")
    assert not detect(head, ".txt")


def test_a_generic_csv_table_is_not_taken_over(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text(
        "wavelength,absorbance\n400,0.1\n410,0.2\n420,0.3\n430,0.2\n",
        encoding="utf-8",
    )
    registry = Registry([plugin, csv_plugin, spectral_table_plugin])

    assert registry.detect(path).name in {"csv", "spectral-table"}


def test_an_xy_pattern_is_not_ambiguous_with_the_table_readers(tmp_path):
    path = _write(tmp_path, build_xy())
    registry = Registry([plugin, csv_plugin, spectral_table_plugin])

    assert registry.detect(path).name == "xrd-ascii"


def test_a_descending_angle_column_is_reordered(tmp_path):
    lines = build_xy().splitlines()
    body = [line for line in lines if not line.startswith("#")][::-1]
    text = "\n".join(body) + "\n"
    dataset = plugin.reader(_write(tmp_path, text))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.unit"] == "deg"


def test_a_non_monotonic_table_is_rejected(tmp_path):
    rows = ["# 2Theta (deg), Intensity (counts)"]
    for index in range(40):
        angle = 20.0 + (index % 2)
        rows.append(f"{angle:.3f},{100.0 + index:.1f}")
    with pytest.raises(FormatError) as info:
        plugin.reader(_write(tmp_path, "\n".join(rows) + "\n"))

    assert "xrd-ascii" in str(info.value)
    assert "Export" in str(info.value)


def test_a_short_table_is_rejected(tmp_path):
    text = "# 2Theta (deg), Intensity (counts)\n20.0,100\n20.1,110\n"
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, text))


def test_an_empty_file_is_rejected(tmp_path):
    with pytest.raises(FormatError):
        plugin.reader(_write(tmp_path, ""))


def test_the_committed_fixture_matches_the_generator():
    fixture = ROOT / "tests" / "fixtures" / "xrd-ascii" / "sample.xy"

    assert fixture.read_text(encoding="utf-8") == build_xy()
    dataset = plugin.reader(fixture)
    assert dataset.n_points > 600


def test_a_plain_table_named_ras_still_reads(tmp_path):
    """Detection is content-first, so a claimed file must not fail on its name."""
    path = _write(tmp_path, build_xy(), suffix=".ras")

    dataset = plugin.reader(path)

    assert dataset.n_points > 600
