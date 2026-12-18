"""Tests for the Allotrope Simple Model writer."""

from __future__ import annotations

import json

import numpy as np
from fixtures_gen.allotrope_asm import ABSORBANCE, WAVELENGTHS, build_asm_document
from spectra_io import Axis, Dataset, Signal, default_registry, write_dataset
from spectra_io_allotrope_asm import plugin


def _dataset(*, unit: str | None = "nm", multi: bool = False) -> Dataset:
    x = Axis(WAVELENGTHS, unit=unit, label="wavelength")
    if multi:
        y = np.column_stack([ABSORBANCE, np.asarray(ABSORBANCE) * 2.0])
        signal = Signal(
            values=y,
            dims=("x", "series"),
            coords={"x": x, "series": Axis([0.0, 1.0])},
        )
        dataset = Dataset.from_signal(signal)
    else:
        dataset = Dataset(x=x, y=ABSORBANCE)
    dataset.metadata["y.label"] = "absorbance"
    dataset.metadata["y.unit"] = "mAU"
    return dataset


def _aggregate(document: dict) -> dict:
    return document["spectrophotometry aggregate document"]["measurement aggregate document"]


def _measurements(document: dict) -> list[dict]:
    return _aggregate(document)["measurement document"]


def test_the_envelope_follows_the_asm_vocabulary(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset())

    document = json.loads(path.read_text(encoding="utf-8"))

    assert document["$asm.manifest"].startswith("https://purl.allotrope.org/")
    assert document["spectrophotometry aggregate document"]["$asm.tfl"] == "spectrophotometry"
    assert len(_measurements(document)) == 1


def test_the_data_cube_carries_the_spectrum(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset())

    measurement = _measurements(json.loads(path.read_text(encoding="utf-8")))[0]
    cube = measurement["spectrum data cube"]

    assert cube["dimensions"][0]["name"] == "wavelength"
    assert cube["dimensions"][0]["unit"] == "nm"
    assert cube["measures"][0]["name"] == "absorbance"
    assert cube["measures"][0]["unit"] == "mAU"
    assert np.allclose(cube["measures"][0]["values"], ABSORBANCE)
    assert np.allclose(cube["dimensions"][0]["values"], WAVELENGTHS)


def test_every_series_becomes_a_measurement(tmp_path):
    path = tmp_path / "series.asm.json"
    plugin.writer(path, _dataset(multi=True))

    measurements = _measurements(json.loads(path.read_text(encoding="utf-8")))
    assert len(measurements) == 2
    assert np.allclose(
        measurements[1]["spectrum data cube"]["measures"][0]["values"],
        np.asarray(ABSORBANCE) * 2.0,
    )


def test_the_written_document_matches_the_canonical_fixture(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset())

    written = _measurements(json.loads(path.read_text(encoding="utf-8")))[0]
    canonical = _measurements(build_asm_document())[0]

    assert np.allclose(
        written["spectrum data cube"]["measures"][0]["values"],
        canonical["spectrum data cube"]["measures"][0]["values"],
    )
    assert np.allclose(
        written["spectrum data cube"]["dimensions"][0]["values"],
        canonical["spectrum data cube"]["dimensions"][0]["values"],
    )


def test_metadata_drives_the_sample_and_device_documents(tmp_path):
    dataset = _dataset()
    dataset.metadata["sample.id"] = "SAMPLE-1"
    dataset.metadata["acq.instrument.manufacturer"] = "Agilent"
    dataset.metadata["acq.instrument.model"] = "Cary 60"

    path = tmp_path / "sample.asm.json"
    plugin.writer(path, dataset)

    measurement = _measurements(json.loads(path.read_text(encoding="utf-8")))[0]
    assert measurement["sample document"]["sample identifier"] == "SAMPLE-1"
    assert measurement["device system document"]["model number"] == "Cary 60"


def test_missing_units_fall_back_to_a_generic_unit(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset(unit=None))

    measurement = _measurements(json.loads(path.read_text(encoding="utf-8")))[0]
    cube = measurement["spectrum data cube"]
    assert cube["dimensions"][0]["unit"] == "arbitrary unit"


def test_the_converter_is_recorded(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset())

    aggregate = _aggregate(json.loads(path.read_text(encoding="utf-8")))
    system = aggregate["data system document"]
    assert system["ASM converter name"] == "spectra-io"
    assert system["file name"] == "sample.asm.json"


def test_the_asm_json_suffix_selects_the_writer(tmp_path):
    path = tmp_path / "sample.asm.json"
    write_dataset(path, _dataset(), registry=default_registry())

    assert path.exists()
    assert "spectrophotometry aggregate document" in path.read_text(encoding="utf-8")


def test_a_plain_json_suffix_selects_the_writer(tmp_path):
    path = tmp_path / "sample.json"
    write_dataset(path, _dataset(), registry=default_registry())
    json.loads(path.read_text(encoding="utf-8"))


def test_an_explicit_format_writes_any_file_name(tmp_path):
    path = tmp_path / "sample.data"
    write_dataset(path, _dataset(), format="allotrope-asm", registry=default_registry())
    json.loads(path.read_text(encoding="utf-8"))


def test_the_file_ends_with_a_newline(tmp_path):
    path = tmp_path / "sample.asm.json"
    plugin.writer(path, _dataset())
    assert path.read_text(encoding="utf-8").endswith("}\n")


def test_the_writer_is_registered_as_write_only():
    assert plugin.can_write
    assert not plugin.can_read
    assert plugin.extensions[0] == ".asm.json"
