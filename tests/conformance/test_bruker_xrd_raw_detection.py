"""Bruker RAW v4 detection, version routing and the weak ``.raw`` extension."""

from __future__ import annotations

import pytest
from fixtures_gen.bruker_opus import build_opus
from fixtures_gen.bruker_xrd_raw import build_bruker_raw, build_raw_version
from spectra_io import PRIORITY_FORMAT_MAGIC, FormatError, FormatPlugin, Registry
from spectra_io_bruker_xrd_raw import plugin


def _registry(*plugins) -> Registry:
    return Registry([plugin, *plugins])


@pytest.mark.parametrize("magic", [b"RAW ", b"RAW2", b"RAW1.01"], ids=["v1", "v2", "v3"])
def test_a_known_but_unsupported_version_is_detected_and_refused(tmp_path, magic):
    registry = _registry()
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_raw_version(magic))

    assert registry.detect(path).name == "bruker-xrd-raw"
    with pytest.raises(FormatError) as info:
        plugin.reader(path)
    assert info.value.format_name == "bruker-xrd-raw"


def test_a_raw4_file_is_claimed_by_magic_without_the_extension(tmp_path):
    registry = _registry()
    path = tmp_path / "pattern.dat"
    path.write_bytes(build_bruker_raw(points=16))

    assert registry.detect(path).name == "bruker-xrd-raw"


def test_a_stronger_magic_reader_keeps_its_raw_file(tmp_path):
    """The ``.raw`` extension is weak evidence and must not steal another format."""
    from spectra_io_bruker_opus import plugin as opus_plugin

    registry = _registry(opus_plugin)
    path = tmp_path / "spectrum.raw"
    path.write_bytes(build_opus(n_points=8))

    assert registry.detect(path).name == "bruker-opus"


def test_a_future_raw_reader_with_content_evidence_wins(tmp_path):
    """A Thermo/Waters reader with a magic number must outrank our extension."""
    other = FormatPlugin(
        name="fake-thermo-raw",
        vendor="Fake",
        extensions=(".raw",),
        magic=(b"THERMO",),
        reader=lambda path: None,
        priority=PRIORITY_FORMAT_MAGIC,
    )
    registry = _registry(other)
    path = tmp_path / "sample.raw"
    path.write_bytes(b"THERMO" + b"\x00" * 64)

    assert registry.detect(path).name == "fake-thermo-raw"


def test_an_unrecognised_raw_file_is_claimed_only_by_extension(tmp_path):
    registry = _registry()
    path = tmp_path / "sample.raw"
    path.write_bytes(b"not a Bruker RAW file")

    assert registry.detect(path).name == "bruker-xrd-raw"
    with pytest.raises(FormatError, match="not a Bruker RAW"):
        plugin.reader(path)
