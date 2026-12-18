"""Known-but-rejected formats must be explicit, actionable, and CLI-safe."""

from __future__ import annotations

import pytest
from spectra_io import (
    PRIORITY_EXTENSION_ONLY,
    PRIORITY_FORMAT_MAGIC,
    AmbiguousFormatError,
    FormatPlugin,
    FormatRejection,
    KnownButRejectedError,
    Registry,
    UnknownFormatError,
    default_registry,
)
from spectra_io_cli.main import main


def _rejection(**overrides) -> FormatRejection:
    values = {
        "name": "witec-wip",
        "vendor": "WiTec",
        "extensions": (".wip",),
        "reason": "WiTec native projects are not supported.",
        "suggestion": "Export the project to CSV.",
        "priority": PRIORITY_EXTENSION_ONLY,
    }
    values.update(overrides)
    return FormatRejection(**values)


def test_extension_rejection_raises_known_but_rejected(tmp_path):
    path = tmp_path / "measurement.wip"
    path.write_bytes(b"not a real WiTec project")
    registry = Registry(rejections=[_rejection()])

    with pytest.raises(KnownButRejectedError) as info:
        registry.detect(path)

    assert info.value.format_name == "witec-wip"
    assert info.value.reason == "WiTec native projects are not supported."
    assert info.value.suggestion == "Export the project to CSV."
    assert "known but not supported" in str(info.value)


def test_content_rejection_works_without_the_extension(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(b"CDF\x01" + b"\x00" * 64)
    registry = Registry(
        rejections=[
            _rejection(
                name="andi-ms-netcdf",
                extensions=(".cdf",),
                magic=(b"CDF\x01",),
                priority=PRIORITY_FORMAT_MAGIC,
            )
        ]
    )

    with pytest.raises(KnownButRejectedError) as info:
        registry.detect(path)

    assert info.value.format_name == "andi-ms-netcdf"


def test_supported_plugin_wins_over_a_rejection(tmp_path):
    path = tmp_path / "measurement.wip"
    path.write_bytes(b"anything")
    plugin = FormatPlugin(
        name="fake-wip-reader",
        vendor="Fake",
        extensions=(".wip",),
        reader=lambda path: None,  # detection only; the reader is never called here
        priority=PRIORITY_EXTENSION_ONLY,
    )
    registry = Registry([plugin], rejections=[_rejection()])

    assert registry.detect(path).name == "fake-wip-reader"


def test_unknown_file_stays_unknown(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(b"nothing recognises this")
    registry = Registry(rejections=[_rejection()])

    with pytest.raises(UnknownFormatError):
        registry.detect(path)


def test_equal_rejection_evidence_is_ambiguous(tmp_path):
    path = tmp_path / "mystery.bin"
    path.write_bytes(b"MARK" + b"\x00" * 16)
    registry = Registry(
        rejections=[
            _rejection(name="a", extensions=(), magic=(b"MARK",), priority=PRIORITY_FORMAT_MAGIC),
            _rejection(name="b", extensions=(), magic=(b"MARK",), priority=PRIORITY_FORMAT_MAGIC),
        ]
    )

    with pytest.raises(AmbiguousFormatError):
        registry.detect(path)


def test_bundled_rejections_are_discovered(tmp_path):
    registry = default_registry()
    names = {rejection.name for rejection in registry.rejections()}
    assert {"witec-wip", "andi-ms-netcdf", "mzml-beyond-ms1"} <= names

    path = tmp_path / "measurement.wip"
    path.write_bytes(b"not a real WiTec project")
    with pytest.raises(KnownButRejectedError):
        registry.detect(path)


def test_ms2_mzml_is_rejected(tmp_path):
    path = tmp_path / "spectrum.mzml"
    path.write_text(
        '<?xml version="1.0"?><mzML><cvParam name="ms level" value="2"/></mzML>',
        encoding="utf-8",
    )

    with pytest.raises(KnownButRejectedError) as info:
        default_registry().detect(path)

    assert info.value.format_name == "mzml-beyond-ms1"


def test_ms1_mzml_is_claimed_by_the_reader(tmp_path):
    path = tmp_path / "spectrum.mzml"
    path.write_text(
        '<?xml version="1.0"?><mzML><cvParam name="ms level" value="1"/></mzML>',
        encoding="utf-8",
    )

    assert default_registry().detect(path).name == "mzml"


def test_mixed_ms1_and_ms2_mzml_is_claimed_by_the_reader(tmp_path):
    path = tmp_path / "spectrum.mzml"
    path.write_text(
        '<?xml version="1.0"?><mzML>'
        '<cvParam name="ms level" value="1"/>'
        '<cvParam name="ms level" value="2"/>'
        "</mzML>",
        encoding="utf-8",
    )

    assert default_registry().detect(path).name == "mzml"


def test_andi_ms_netcdf_is_rejected(tmp_path):
    path = tmp_path / "scan.cdf"
    path.write_bytes(b"CDF\x01" + b"\x00" * 64 + b"mass_values intensity_values")

    with pytest.raises(KnownButRejectedError) as info:
        default_registry().detect(path)

    assert info.value.format_name == "andi-ms-netcdf"


def test_generic_classic_netcdf_is_claimed_by_the_reader(tmp_path):
    path = tmp_path / "spectrum.cdf"
    path.write_bytes(b"CDF\x01" + b"\x00" * 64)

    assert default_registry().detect(path).name == "netcdf"


def test_cli_prints_a_hint_without_a_traceback(tmp_path, capsys):
    path = tmp_path / "measurement.wip"
    path.write_bytes(b"not a real WiTec project")

    code = main(["info", str(path)])

    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
    assert "known but not supported" in captured.err
    assert "hint:" in captured.err


def test_cli_reports_ms2_mzml_with_a_hint(tmp_path, capsys):
    path = tmp_path / "spectrum.mzml"
    path.write_text(
        '<?xml version="1.0"?><mzML><cvParam name="ms level" value="2"/></mzML>',
        encoding="utf-8",
    )

    code = main(["info", str(path)])

    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
    assert "mzml-beyond-ms1" in captured.err
    assert "hint:" in captured.err
