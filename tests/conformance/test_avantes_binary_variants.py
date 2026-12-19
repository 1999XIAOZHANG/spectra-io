"""Conformance for the 1.5.0 Avantes binary variants.

Five legacy suffixes (``.trm``, ``.abs``, ``.roh``, ``.drk``, ``.ref``) and the
AvaSoft 8 containers are read through the public API. Older ``AVS82`` subfiles
can carry fewer than four payload vectors; the reader decodes exactly the lanes
the declared subfile length contains and records the rest as missing. Fields
whose offset is not verified are recorded as explicitly unknown, never guessed.
"""

from __future__ import annotations

import pytest
from fixtures_gen.avantes_binary import build_avasoft8, build_legacy
from spectra_io import FormatError, default_registry, read_dataset

FORMAT = "avantes-binary"


@pytest.mark.parametrize(
    ("suffix", "name", "role"),
    [
        (".trm", "transmittance", "sample"),
        (".abs", "absorbance", "sample"),
        (".roh", "scope", "sample"),
        (".drk", "dark_reference", "background"),
        (".ref", "white_reference", "reference"),
    ],
)
def test_every_legacy_extension_routes_to_its_role(tmp_path, suffix, name, role):
    path = tmp_path / f"sample{suffix}"
    path.write_bytes(build_legacy(mode=suffix.lstrip("."), points=12))

    assert default_registry().detect(path).name == FORMAT
    dataset = read_dataset(path)

    assert dataset.provenance.format_name == FORMAT
    assert dataset.primary.name == name
    assert dataset.primary.role == role
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()


def test_legacy_single_channel_processed_payload(tmp_path):
    path = tmp_path / "single.trm"
    path.write_bytes(build_legacy(mode="trm", points=8, channels=1))

    dataset = read_dataset(path)

    assert dataset.metadata["avantes.channel_layout"] == "single-channel"
    assert dataset.metadata["avantes.missing_channels"] == [
        "white_reference",
        "dark_reference",
    ]
    assert dataset.roles == ("sample",)


def test_legacy_payload_of_an_ambiguous_length_is_rejected(tmp_path):
    raw = build_legacy(mode="trm", points=8)
    path = tmp_path / "ambiguous.trm"
    path.write_bytes(raw[: 400 + 2 * 8 * 4])

    with pytest.raises(FormatError):
        read_dataset(path)


def test_legacy_unverified_fields_are_explicitly_unknown(tmp_path):
    path = tmp_path / "sample.trm"
    path.write_bytes(build_legacy(mode="trm", points=8))

    dataset = read_dataset(path)

    for field in ("integration_time", "detector_temperature", "average_count"):
        assert dataset.metadata[f"avantes.{field}"] is None
    assert dataset.metadata["avantes.unresolved_fields"]["integration_time"]


def test_avasoft82_two_lane_raw_variant(tmp_path):
    path = tmp_path / "old.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0, magic=b"AVS82", lanes=2))

    assert default_registry().detect(path).name == FORMAT
    dataset = read_dataset(path)

    assert dataset.metadata["avantes.payload_vectors"] == [2]
    assert dataset.metadata["avantes.missing_payload_vectors"] == [["dark", "reference"]]
    assert [signal.name for signal in dataset.signals] == ["scope"]
    assert dataset.primary.role == "sample"
    assert dataset.n_points == 8


def test_avasoft8_processed_variant_needs_all_four_lanes(tmp_path):
    path = tmp_path / "broken.TRM8"
    path.write_bytes(build_avasoft8(points=8, mode=2, lanes=2))

    # The signature is still valid, so detection claims the file and only the
    # reader can reject the impossible processed payload.
    assert default_registry().detect(path).name == FORMAT
    with pytest.raises(FormatError):
        read_dataset(path)


def test_avasoft8_unverified_fields_are_explicitly_unknown(tmp_path):
    path = tmp_path / "sample.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0))

    dataset = read_dataset(path)

    for field in ("integration_time", "detector_temperature", "average_count", "spc_date"):
        assert dataset.metadata[f"avantes.{field}"] is None
    assert dataset.metadata["avantes.unresolved_fields"]["spc_date"]
