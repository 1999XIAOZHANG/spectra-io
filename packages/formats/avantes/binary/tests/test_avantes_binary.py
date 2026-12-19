"""Tests for the Avantes binary plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.avantes_binary import build_avasoft8, build_legacy
from spectra_io import FormatError
from spectra_io_avantes_binary import plugin, read_avantes_binary


@pytest.mark.parametrize("mode", ["trm", "abs"])
def test_legacy_processed_modes(tmp_path, mode):
    path = tmp_path / f"sample.{mode}"
    path.write_bytes(build_legacy(mode=mode, points=16))

    dataset = read_avantes_binary(path)

    assert dataset.n_points == 16
    assert dataset.x.unit == "nm"
    assert dataset.x.is_increasing()
    assert dataset.metadata["avantes.mode"] == ("transmittance" if mode == "trm" else "absorbance")
    primary = dataset.primary
    assert primary.role == "sample"
    assert dataset.reference is not None
    assert dataset.background is not None
    if mode == "trm":
        assert np.allclose(primary.values, np.linspace(35.0, 50.0, 16), atol=0.01)
        assert dataset.metadata["y.unit"] == "%"
    else:
        assert np.all(primary.values > 0.0)


def test_legacy_raw_mode_keeps_one_channel(tmp_path):
    path = tmp_path / "dark.drk"
    path.write_bytes(build_legacy(mode="drk", points=12))

    dataset = read_avantes_binary(path)

    assert dataset.n_points == 12
    assert dataset.metadata["avantes.mode"] == "dark_reference"
    assert dataset.metadata["avantes.single_channel_mode"] == "dark_reference"
    assert np.allclose(dataset.y, 20.0)


@pytest.mark.parametrize(
    ("mode_byte", "name", "suffix"),
    [(0, "raw_scope", ".Raw8"), (2, "transmittance", ".TRM8")],
)
def test_avasoft8_single_subfile(tmp_path, mode_byte, name, suffix):
    path = tmp_path / f"sample{suffix}"
    path.write_bytes(build_avasoft8(points=16, mode=mode_byte))

    dataset = read_avantes_binary(path)

    assert dataset.n_points == 16
    assert dataset.metadata["avantes.magic"] == "AVS84"
    assert dataset.metadata["avantes.mode"] == name
    assert dataset.primary.role == "sample"
    assert dataset.x.is_increasing()


def test_avasoft8_irradiance_keeps_the_calibration_vector(tmp_path):
    path = tmp_path / "eg.IRR8"
    path.write_bytes(build_avasoft8(points=8, mode=4))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.mode"] == "irradiance"
    calibration = dataset.get_signal(name="irradiance_calibration")
    assert calibration.role == "reference"


def test_avasoft8_stacks_multiple_subfiles(tmp_path):
    path = tmp_path / "series.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0, subfiles=3))

    dataset = read_avantes_binary(path)

    assert dataset.n_points == 8
    assert dataset.n_series == 3


def test_detector_claims_both_generations():
    assert plugin.detector is not None
    assert plugin.detector(build_legacy(mode="trm"), ".trm")
    assert plugin.detector(build_avasoft8(), ".raw8")
    # The legacy header is only accepted for the suffixes AvaSoft writes there.
    assert not plugin.detector(build_legacy(mode="trm"), ".txt")
    assert not plugin.detector(b"\x00" * 512, ".trm")


def test_truncated_legacy_file_raises(tmp_path):
    path = tmp_path / "broken.trm"
    path.write_bytes(build_legacy(mode="trm")[:200])

    with pytest.raises(FormatError):
        read_avantes_binary(path)


@pytest.mark.parametrize(
    ("suffix", "mode", "name", "role"),
    [
        (".trm", "transmittance", "transmittance", "sample"),
        (".abs", "absorbance", "absorbance", "sample"),
        (".roh", "raw_scope", "scope", "sample"),
        (".drk", "dark_reference", "dark_reference", "background"),
        (".ref", "white_reference", "white_reference", "reference"),
    ],
)
def test_every_legacy_extension_maps_to_its_role(tmp_path, suffix, mode, name, role):
    path = tmp_path / f"sample{suffix}"
    path.write_bytes(build_legacy(mode=suffix.lstrip("."), points=12))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.mode"] == mode
    assert dataset.metadata["avantes.source_suffix"] == suffix
    assert dataset.primary.name == name
    assert dataset.primary.role == role
    assert dataset.n_points == 12


def test_legacy_single_channel_processed_variant(tmp_path):
    path = tmp_path / "single.abs"
    path.write_bytes(build_legacy(mode="abs", points=8, channels=1))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.channel_layout"] == "single-channel"
    assert dataset.metadata["avantes.missing_channels"] == [
        "white_reference",
        "dark_reference",
    ]
    assert dataset.roles == ("sample",)
    assert np.allclose(dataset.y, 35.0 + np.arange(8))


def test_legacy_ambiguous_channel_count_is_rejected(tmp_path):
    raw = build_legacy(mode="trm", points=8)
    # Two values per pixel are neither one channel nor three interleaved ones.
    path = tmp_path / "ambiguous.trm"
    path.write_bytes(raw[: 400 + 2 * 8 * 4])

    with pytest.raises(FormatError) as info:
        read_avantes_binary(path)
    assert "neither" in str(info.value)


def test_legacy_unparsed_fields_are_explicitly_unknown(tmp_path):
    path = tmp_path / "sample.trm"
    path.write_bytes(build_legacy(mode="trm", points=8))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.integration_time"] is None
    assert dataset.metadata["avantes.detector_temperature"] is None
    reasons = dataset.metadata["avantes.unresolved_fields"]
    assert reasons["integration_time"] == "offset not verified"
    assert reasons["detector_temperature"] == "offset not verified"


def test_avasoft82_two_lane_raw_variant(tmp_path):
    path = tmp_path / "legacy.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0, magic=b"AVS82", lanes=2))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.magic"] == "AVS82"
    assert dataset.metadata["avantes.payload_vectors"] == [2]
    assert dataset.metadata["avantes.missing_payload_vectors"] == [["dark", "reference"]]
    assert [signal.name for signal in dataset.signals] == ["scope"]
    assert dataset.primary.role == "sample"
    assert dataset.x.is_increasing()


def test_avasoft8_three_lane_raw_variant_keeps_the_dark_channel(tmp_path):
    path = tmp_path / "three-lane.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0, lanes=3))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.payload_vectors"] == [3]
    assert dataset.metadata["avantes.missing_payload_vectors"] == [["reference"]]
    assert [signal.name for signal in dataset.signals] == ["scope", "dark_reference"]
    assert dataset.background is not None


def test_avasoft8_processed_mode_needs_all_four_lanes(tmp_path):
    path = tmp_path / "broken.TRM8"
    path.write_bytes(build_avasoft8(points=8, mode=2, lanes=2))

    with pytest.raises(FormatError) as info:
        read_avantes_binary(path)
    assert "4" in str(info.value)


def test_avasoft8_unparsed_fields_are_explicitly_unknown(tmp_path):
    path = tmp_path / "sample.Raw8"
    path.write_bytes(build_avasoft8(points=8, mode=0))

    dataset = read_avantes_binary(path)

    assert dataset.metadata["avantes.integration_time"] is None
    assert dataset.metadata["avantes.detector_temperature"] is None
    reasons = dataset.metadata["avantes.unresolved_fields"]
    assert reasons["spc_date"] == "subfile header offset not verified"


def test_detector_claims_the_avasoft82_variant():
    assert plugin.detector is not None
    assert plugin.detector(build_avasoft8(magic=b"AVS82", lanes=2), ".raw8")
