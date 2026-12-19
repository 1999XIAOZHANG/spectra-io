"""Directory-shaped inputs: detection and the API version boundary."""

from __future__ import annotations

import pytest
from spectra_io import (
    PLUGIN_API_VERSION,
    SUPPORTED_PLUGIN_API_VERSIONS,
    AmbiguousFormatError,
    Dataset,
    FormatPlugin,
    FormatRejection,
    KnownButRejectedError,
    PluginError,
    Registry,
    UnknownFormatError,
    read_dataset,
)


def _dataset(values=(1.0, 2.0)) -> Dataset:
    return Dataset.from_arrays([0.0, 1.0], values)


def make_directory_plugin(
    name="topspin",
    *,
    entries=(("acqus", ("fid", "ser")),),
    detector=None,
    priority=20,
    api_version=PLUGIN_API_VERSION,
) -> FormatPlugin:
    return FormatPlugin(
        name=name,
        vendor="Demo",
        extensions=(".d",),
        reader=lambda path: _dataset(),
        supports_directories=True,
        supports_files=False,
        directory_entries=entries,
        directory_detector=detector,
        priority=priority,
        api_version=api_version,
    )


def test_directory_requires_opt_in(tmp_path):
    folder = tmp_path / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= demo\n", encoding="utf-8")

    file_plugin = FormatPlugin(
        name="file-only",
        vendor="Demo",
        extensions=(".d",),
        reader=lambda path: _dataset(),
        priority=20,
    )
    with pytest.raises(UnknownFormatError):
        Registry([file_plugin]).detect(folder)


def test_directory_entries_accept_required_and_alternative_names(tmp_path):
    folder = tmp_path / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= demo\n", encoding="utf-8")
    (folder / "ser").write_bytes(b"\x00\x00")

    plugin = make_directory_plugin()
    assert Registry([plugin]).detect(folder) is plugin


def test_directory_detector_can_inspect_nested_content(tmp_path):
    folder = tmp_path / "sample.raw"
    folder.mkdir()
    (folder / "method").mkdir()

    def detector(facts):
        return (facts.path / "method" / "instrument.xml").exists()

    plugin = make_directory_plugin(
        name="nested",
        entries=(),
        detector=detector,
    )
    (folder / "method" / "instrument.xml").write_text("<x/>", encoding="utf-8")
    assert Registry([plugin]).detect(folder) is plugin


def test_directory_plugin_is_not_used_for_a_file(tmp_path):
    path = tmp_path / "sample.d"
    path.write_bytes(b"acqus")

    plugin = make_directory_plugin()
    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)


def test_a_directory_name_alone_never_claims(tmp_path):
    """An empty ``.d/`` must not become data just because a plugin lists ``.d``.

    Vendors reuse the same directory suffixes for unrelated instruments, so the
    suffix is only a tie-breaker on top of entry or detector evidence.
    """
    empty = tmp_path / "empty.d"
    empty.mkdir()
    stray = tmp_path / "stray.d"
    stray.mkdir()
    (stray / "scan.ms").write_bytes(b"\x00" * 16)

    plugin = make_directory_plugin()
    registry = Registry([plugin])
    for folder in (empty, stray):
        with pytest.raises(UnknownFormatError):
            registry.detect(folder)


@pytest.mark.parametrize("suffix", ["d", "D", "raw", "lcd"])
def test_a_directory_suffix_never_claims_without_layout_evidence(tmp_path, suffix):
    """``.d/``, ``.raw/`` and ``.lcd/`` stay unknown until the layout matches.

    Each vendor ships an empty or half-written project directory sooner or
    later; none of them may be read as data because of the directory name.
    """
    empty = tmp_path / f"empty.{suffix}"
    empty.mkdir()
    partial = tmp_path / f"partial.{suffix}"
    partial.mkdir()
    (partial / "method").write_text("scan", encoding="utf-8")

    plugin = FormatPlugin(
        name=f"project-{suffix.lower()}",
        vendor="Demo",
        extensions=(f".{suffix}",),
        reader=lambda path: _dataset(),
        supports_directories=True,
        supports_files=False,
        directory_entries=("method", ("fid", "data")),
        priority=20,
    )
    registry = Registry([plugin])
    for folder in (empty, partial):
        with pytest.raises(UnknownFormatError):
            registry.detect(folder)

    (partial / "fid").write_bytes(b"\x00\x00")
    assert registry.detect(partial) is plugin


def test_ambiguous_directories_are_reported(tmp_path):
    folder = tmp_path / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= demo\n", encoding="utf-8")

    registry = Registry([make_directory_plugin("one"), make_directory_plugin("two")])
    with pytest.raises(AmbiguousFormatError):
        registry.detect(folder)


def test_directory_rejection_is_actionable(tmp_path):
    folder = tmp_path / "sample.raw"
    folder.mkdir()
    (folder / "sample.raw").write_text("payload", encoding="utf-8")

    rejection = FormatRejection(
        name="vendor-raw",
        vendor="Demo",
        reason="Native project directories are undocumented.",
        suggestion="Export a CSV from the instrument software.",
        supports_directories=True,
        directory_entries=("sample.raw",),
        priority=20,
    )
    with pytest.raises(KnownButRejectedError) as excinfo:
        Registry(rejections=[rejection]).detect(folder)
    assert excinfo.value.format_name == "vendor-raw"
    assert "Export a CSV" in excinfo.value.suggestion


def test_v1_plugins_stay_file_only(tmp_path):
    plugin = FormatPlugin(
        name="legacy",
        vendor="Demo",
        extensions=(".demo",),
        reader=lambda path: _dataset(),
        api_version=1,
        priority=20,
    )
    assert Registry([plugin]).get("legacy") is plugin

    folder = tmp_path / "sample.demo"
    folder.mkdir()
    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(folder)


def test_v1_plugin_cannot_declare_directory_fields():
    plugin = make_directory_plugin(api_version=1)
    with pytest.raises(PluginError, match="set api_version=2"):
        Registry([plugin])


def test_supported_api_versions_include_the_current_version():
    assert PLUGIN_API_VERSION == 2
    assert PLUGIN_API_VERSION in SUPPORTED_PLUGIN_API_VERSIONS
    assert 1 in SUPPORTED_PLUGIN_API_VERSIONS


def test_read_dataset_accepts_a_directory(tmp_path):
    folder = tmp_path / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= demo\n", encoding="utf-8")
    (folder / "fid").write_bytes(b"\x00\x00")

    dataset = read_dataset(folder, registry=Registry([make_directory_plugin()]))

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "topspin"
    assert dataset.provenance.source_path == str(folder)
