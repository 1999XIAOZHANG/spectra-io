"""Tests for the Rigaku ``.rasx`` plugin."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pytest
from fixtures_gen.rigaku_rasx import (
    build_conditions_xml,
    build_profile,
    build_rasx,
    build_root_xml,
)
from fixtures_gen.xrd_ascii import angles, counts
from spectra_io import FormatError, Registry
from spectra_io_rigaku_rasx import detect, plugin

ROOT = Path(__file__).resolve().parents[5]


def _write(tmp_path, raw: bytes, name: str = "synthetic.rasx") -> Path:
    path = tmp_path / name
    path.write_bytes(raw)
    return path


def _zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _one_scan(profile: str | None = None, *, root: str | None = None) -> bytes:
    axis = angles()
    body = profile if profile is not None else build_profile(axis, counts(axis))
    return _zip(
        {
            "root.xml": (root or build_root_xml(1)).encode("utf-8"),
            "Data0/MesurementConditions0.xml": build_conditions_xml(0).encode("utf-8"),
            "Data0/Profile0.txt": body.encode("utf-8"),
        }
    )


def test_two_data_folders_become_two_signals(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_rasx()))

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["Data0", "Data1"]
    assert dataset.n_points == 651
    assert dataset.x.unit == "deg"
    assert dataset.x.label == "2Theta/Theta"
    assert dataset.x.is_increasing()
    assert dataset.y.dtype == np.float64
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "rigaku-rasx"
    assert dataset.metadata["rasx.scan_count"] == 2


def test_the_committed_fixture_matches_the_generator():
    fixture = ROOT / "tests" / "fixtures" / "rigaku-rasx" / "sample.rasx"

    assert fixture.read_bytes() == build_rasx()


def test_conditions_are_mapped_to_vendor_metadata(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_rasx()))
    measurement = dataset.metadata["vendor"]["measurements"][0]

    assert measurement["target"] == "Cu"
    assert measurement["wavelength_angstrom"] == pytest.approx(1.5406)
    assert measurement["scan_axis"] == "2Theta/Theta"
    assert measurement["start"] == pytest.approx(5.0)
    assert measurement["stop"] == pytest.approx(70.0)
    assert measurement["step"] == pytest.approx(0.1)
    assert measurement["sample_name"] == "Synthetic powder 0"
    assert measurement["slits"]["MeasurementConditions.Slits.Divergence"] == "1.000"
    assert "condition_fields" not in measurement
    assert dataset.metadata["y.unit"] == "counts"
    assert dataset.metadata["rasx.confidence"] == "reported"


def test_the_attenuator_is_kept_but_not_applied(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_rasx()))
    second = dataset.metadata["rasx.scan_records"][1]

    assert second["attenuator"]["present"] is True
    assert second["attenuator"]["varies"] is True
    assert second["attenuator"]["min"] == pytest.approx(1.0)
    assert second["attenuator"]["max"] == pytest.approx(4.0)
    assert dataset.metadata["rasx.attenuator_applied"] is False
    assert dataset.metadata["rasx.attenuator_varies"] is True
    assert np.allclose(dataset.signals[1].values, counts(angles(), scale=1.2))


def test_a_descending_profile_is_reversed(tmp_path):
    axis = angles()
    profile = build_profile(axis[::-1], counts(axis)[::-1])
    dataset = plugin.reader(_write(tmp_path, _one_scan(profile)))

    assert dataset.x.is_increasing()
    assert dataset.metadata["x.reordered"] is True
    assert dataset.metadata["rasx.scan_records"][0]["reversed"] is True


def test_a_two_column_profile_is_accepted(tmp_path):
    axis = angles()
    profile = "\n".join(
        f"{angle:.4f}\t{value:.2f}" for angle, value in zip(axis, counts(axis), strict=True)
    )
    dataset = plugin.reader(_write(tmp_path, _one_scan(profile + "\n")))

    assert dataset.n_points == 651
    assert "rasx.attenuator_present" not in dataset.metadata
    assert dataset.metadata["rasx.scan_records"][0]["columns"] == 2


def test_a_utf16_profile_is_decoded(tmp_path):
    dataset = plugin.reader(_write(tmp_path, build_rasx(scans=1, encoding="utf-16")))

    assert dataset.n_points == 651
    assert np.all(np.isfinite(dataset.y))


def test_header_and_comment_lines_are_skipped(tmp_path):
    axis = angles()
    profile = "# angle\tcounts\tattenuator\n" + build_profile(axis, counts(axis))
    dataset = plugin.reader(_write(tmp_path, _one_scan(profile)))

    assert dataset.n_points == 651
    assert dataset.metadata["rasx.scan_records"][0]["skipped_lines"] == 1


def test_a_non_monotonic_profile_is_rejected(tmp_path):
    axis = angles()
    axis[1] = axis[0]
    profile = build_profile(axis, counts(axis))

    with pytest.raises(FormatError, match="non-monotonic"):
        plugin.reader(_write(tmp_path, _one_scan(profile)))


def test_a_profile_with_too_few_rows_is_rejected(tmp_path):
    profile = "5.0000\t40.80\t1\n"

    with pytest.raises(FormatError, match="at least 2"):
        plugin.reader(_write(tmp_path, _one_scan(profile, root=build_root_xml(1))))


def test_a_non_zip_file_is_rejected(tmp_path):
    path = _write(tmp_path, b"not a ZIP archive")

    with pytest.raises(FormatError, match="ZIP") as info:
        plugin.reader(path)
    assert info.value.format_name == "rigaku-rasx"


def test_a_zip_without_root_xml_is_rejected(tmp_path):
    raw = _zip({"Data0/Profile0.txt": build_profile(angles(), counts(angles())).encode()})

    with pytest.raises(FormatError, match="root.xml"):
        plugin.reader(_write(tmp_path, raw))


def test_a_zip_without_data_folders_is_rejected(tmp_path):
    raw = _zip({"root.xml": b'<?xml version="1.0"?><RASX><Other/></RASX>'})

    with pytest.raises(FormatError, match=r"Data\*"):
        plugin.reader(_write(tmp_path, raw))


def test_malformed_root_xml_falls_back_to_data_folders(tmp_path):
    raw = _one_scan(root="<RASX><Data0></RASX>")
    dataset = plugin.reader(_write(tmp_path, raw))

    assert dataset.n_points == 651
    assert "root.xml is not well-formed" in dataset.metadata["rasx.root_error"]


def test_data_folders_missing_from_root_xml_are_read(tmp_path):
    axis = angles()
    raw = _zip(
        {
            "root.xml": build_root_xml(1).encode(),
            "Data0/Profile0.txt": build_profile(axis, counts(axis)).encode(),
            "Data1/Profile1.txt": build_profile(axis, counts(axis, scale=1.2)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert [signal.name for signal in dataset.signals] == ["Data0", "Data1"]


def test_a_data_folder_without_a_profile_is_skipped(tmp_path):
    raw = _zip(
        {
            "root.xml": build_root_xml(2).encode(),
            "Data0/Profile0.txt": build_profile(angles(), counts(angles())).encode(),
            "Data1/MesurementConditions1.xml": build_conditions_xml(1).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert len(dataset.signals) == 1
    assert dataset.metadata["rasx.skipped_folders"] == ["Data1"]


def test_broken_conditions_do_not_block_the_data(tmp_path):
    axis = angles()
    raw = _zip(
        {
            "root.xml": build_root_xml(1).encode(),
            "Data0/MesurementConditions0.xml": b"<MeasurementConditions>",
            "Data0/Profile0.txt": build_profile(axis, counts(axis)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert dataset.n_points == 651
    assert dataset.x.label == "2Theta"
    assert "not well-formed" in dataset.metadata["rasx.scan_records"][0]["conditions_error"]


def test_backslash_member_names_are_accepted(tmp_path):
    axis = angles()
    raw = _zip(
        {
            "root.xml": build_root_xml(1).encode(),
            "Data0\\MesurementConditions0.xml": build_conditions_xml(0).encode(),
            "Data0\\Profile0.txt": build_profile(axis, counts(axis)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert dataset.n_points == 651


def test_a_root_level_file_starting_with_data_is_not_a_folder(tmp_path):
    axis = angles()
    raw = _zip(
        {
            "root.xml": build_root_xml(0).encode(),
            "DataNotes.txt": b"not a measurement",
            "Data0/Profile0.txt": build_profile(axis, counts(axis)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert dataset.metadata["rasx.data_folders"] == ["Data0"]


def test_a_wrapped_data_element_is_read(tmp_path):
    root = '<?xml version="1.0"?><RASX><Data>Data0</Data></RASX>'
    axis = angles()
    raw = _zip(
        {
            "root.xml": root.encode(),
            "Data0/Profile0.txt": build_profile(axis, counts(axis)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert [signal.name for signal in dataset.signals] == ["Data0"]


def test_a_namespaced_root_xml_is_tolerated(tmp_path):
    root = '<?xml version="1.0"?><RASX xmlns="urn:rigaku:rasx"><Data0/><Data1/></RASX>'
    axis = angles()
    raw = _zip(
        {
            "root.xml": root.encode(),
            "Data0/Profile0.txt": build_profile(axis, counts(axis)).encode(),
            "Data1/Profile1.txt": build_profile(axis, counts(axis)).encode(),
        }
    )
    dataset = plugin.reader(_write(tmp_path, raw))

    assert [signal.name for signal in dataset.signals] == ["Data0", "Data1"]


def test_detect_requires_the_rasx_suffix_and_a_zip_magic():
    head = build_rasx()[:4096]

    assert detect(head, ".rasx")
    assert detect(head, ".RASX")
    assert not detect(head, ".ras")
    assert not detect(head, ".zip")
    assert not detect(b"not a ZIP", ".rasx")


def test_the_extension_alone_is_weak_evidence(tmp_path):
    path = _write(tmp_path, b"not a ZIP archive")

    assert Registry([plugin]).detect(path).name == "rigaku-rasx"
    with pytest.raises(FormatError):
        plugin.reader(path)


def test_the_plugin_contract():
    assert plugin.name == "rigaku-rasx"
    assert plugin.extensions == (".rasx",)
    assert plugin.experimental is True
    assert plugin.can_read
    assert not plugin.can_write
    assert plugin.detector is not None
