"""Tests for the plugin registry."""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io import Dataset, FormatPlugin, PluginError, Registry, UnknownFormatError


def make_plugin(name="demo", extensions=(".demo",), magic=(b"DEMO",)) -> FormatPlugin:
    def reader(path: Path) -> Dataset:
        return Dataset.from_arrays([0.0, 1.0], [1.0, 2.0])

    return FormatPlugin(
        name=name,
        vendor="Demo",
        extensions=extensions,
        magic=magic,
        reader=reader,
    )


def test_register_and_get():
    registry = Registry()
    plugin = make_plugin()
    registry.register(plugin)
    assert registry.get("demo") is plugin
    assert "demo" in registry
    assert len(registry) == 1


def test_duplicate_registration_is_rejected():
    registry = Registry([make_plugin()])
    with pytest.raises(PluginError):
        registry.register(make_plugin())


def test_api_version_mismatch_is_rejected():
    plugin = FormatPlugin(name="old", vendor="Demo", api_version=99)
    with pytest.raises(PluginError):
        Registry().register(plugin)


def test_unknown_plugin_name_raises():
    with pytest.raises(UnknownFormatError):
        Registry().get("nope")


def test_detect_prefers_magic_over_extension(tmp_path):
    registry = Registry([make_plugin(name="magic", magic=(b"DEMO",), extensions=(".x",))])
    registry.register(make_plugin(name="ext", magic=(b"NOPE",), extensions=(".demo",)))

    path = tmp_path / "thing.demo"
    path.write_bytes(b"DEMOpayload")

    assert registry.detect(path).name == "magic"


def test_detect_falls_back_to_extension(tmp_path):
    registry = Registry([make_plugin(name="ext", magic=(b"NOPE",), extensions=(".demo",))])
    path = tmp_path / "thing.demo"
    path.write_bytes(b"whatever")
    assert registry.detect(path).name == "ext"


def test_detect_raises_when_nothing_matches(tmp_path):
    registry = Registry([make_plugin()])
    path = tmp_path / "thing.bin"
    path.write_bytes(b"whatever")
    with pytest.raises(UnknownFormatError):
        registry.detect(path)
