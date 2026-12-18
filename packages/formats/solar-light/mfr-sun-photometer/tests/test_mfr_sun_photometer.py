"""Tests for the MFR sun photometer plugin."""

from __future__ import annotations

import pytest
from fixtures_gen.mfr_sun_photometer import CHANNELS, build_mfr_sun_photometer
from spectra_io import FormatError
from spectra_io_mfr_sun_photometer import plugin


def test_reads_fixed_filter_channels(tmp_path):
    path = tmp_path / "site.out"
    path.write_text(build_mfr_sun_photometer(n_records=5), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == len(CHANNELS)
    assert dataset.n_series == 5
    assert dataset.x.values.tolist() == list(CHANNELS)
    assert dataset.metadata["mfr.site"] == "Mauna Loa"
    assert dataset.metadata["mfr.record_numbers"][0] == "1"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "site.out"
    path.write_text(build_mfr_sun_photometer(n_records=2), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".out")


def test_a_missing_channel_header_is_an_error(tmp_path):
    path = tmp_path / "broken.out"
    path.write_text("MFR-7 Sun Photometer\nSite: nowhere\n1 2 3\n", encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)
