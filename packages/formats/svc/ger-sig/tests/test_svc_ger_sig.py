"""Tests for the Spectra Vista / GER SIG plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.svc_ger_sig import build_svc_ger_sig
from spectra_io import FormatError
from spectra_io_svc_ger_sig import plugin


def test_reads_reference_target_and_reflectance(tmp_path):
    path = tmp_path / "field.sig"
    path.write_text(build_svc_ger_sig(n_points=16), encoding="utf-8")

    dataset = plugin.reader(path)

    assert dataset.n_points == 16
    assert dataset.signals[0].name == "reflectance"
    assert dataset.signals[1].name == "target"
    assert dataset.signals[2].role == "reference"
    assert dataset.x.unit == "nm"
    assert dataset.metadata["svc.radiometric_factors"] == [1.0, 1.0, 1.0]
    assert dataset.metadata["svc.source_units"] == "Radiance"


def test_the_export_is_recognised_by_content(tmp_path):
    path = tmp_path / "field.sig"
    path.write_text(build_svc_ger_sig(n_points=8), encoding="utf-8")
    assert plugin.detector(path.read_bytes()[:4096], ".sig")


def test_a_wrong_column_count_is_an_error(tmp_path):
    text = "Spectra Vista SIG Data\ndata=\n400.0 1.0 0.5\n"
    path = tmp_path / "broken.sig"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(FormatError):
        plugin.reader(path)


def test_nan_measurements_are_preserved(tmp_path):
    text = (
        "Spectra Vista SIG Data\ndata=\n400.0 1.0 1.0 0.5\n401.0 NaN 1.0 NaN\n402.0 1.0 1.0 0.6\n"
    )
    path = tmp_path / "nan.sig"
    path.write_text(text, encoding="utf-8")
    dataset = plugin.reader(path)
    assert np.isnan(dataset.signals[0].values[1])
