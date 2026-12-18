"""Tests for the Ocean Optics ``.ProcSpec`` plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.ocean_optics_procspec import build_procspec
from spectra_io import FormatError
from spectra_io_ocean_optics_procspec import plugin, read_procspec


def test_transmission_archive(tmp_path):
    path = tmp_path / "sample.ProcSpec"
    path.write_bytes(build_procspec(points=12))

    dataset = read_procspec(path)

    assert dataset.n_points == 12
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.primary.name == "transmittance"
    assert dataset.primary.role == "sample"
    assert dataset.metadata["ocean_optics.signature_status"] == "valid"
    assert dataset.metadata["ocean_optics.processed_type"] == "transmittance"
    assert dataset.reference is not None
    assert dataset.background is not None
    assert np.allclose(dataset.primary.values, 40.0, atol=0.01)


def test_reflectance_processor_types_the_signal(tmp_path):
    path = tmp_path / "reflectance.ProcSpec"
    path.write_bytes(build_procspec(processor="ReflectionCoreProcessor"))

    dataset = read_procspec(path)

    assert dataset.primary.name == "reflectance"
    assert dataset.metadata["y.unit"] == "%"


def test_missing_signature_is_reported(tmp_path):
    path = tmp_path / "unsigned.ProcSpec"
    path.write_bytes(build_procspec(with_signature=False))

    dataset = read_procspec(path)

    assert dataset.metadata["ocean_optics.signature_status"] == "missing"


def test_tampered_signature_is_reported(tmp_path):
    path = tmp_path / "tampered.ProcSpec"
    path.write_bytes(build_procspec(tamper_signature=True))

    dataset = read_procspec(path)

    assert dataset.metadata["ocean_optics.signature_status"] == "mismatch"


def test_detector_needs_the_oceanview_members(tmp_path):
    assert plugin.detector is not None
    assert plugin.detector(build_procspec(), ".procspec")
    assert not plugin.detector(b"PK\x03\x04" + b"\x00" * 200, ".procspec")
    assert not plugin.detector(build_procspec(), ".zip")


def test_archive_without_arrays_raises(tmp_path):
    path = tmp_path / "empty.ProcSpec"
    path.write_bytes(build_procspec(with_arrays=False))

    with pytest.raises(FormatError):
        read_procspec(path)
