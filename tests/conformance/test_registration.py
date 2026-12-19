"""Registration is declarative: the plugin package is the single source.

Adding a format means adding a package under ``packages/formats/<vendor>/<format>``.
Everything else is either discovered from that package (entry point, fixture
generator, support matrix) or checked here. A package that is not registered in
one of those places fails this module, so the failure cannot stay green.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from fixtures_gen import GENERATORS
from spectra_io import (
    ENTRY_POINT_GROUP,
    PRIORITY_CONTAINER,
    PRIORITY_EXTENSION_ONLY,
    PRIORITY_FORMAT_MAGIC,
    PRIORITY_GENERIC_DETECTOR,
    PRIORITY_VENDOR_DETECTOR,
    PRIORITY_WEAK_DETECTOR,
    REJECTION_ENTRY_POINT_GROUP,
    FormatPlugin,
    FormatRejection,
    default_registry,
)
from spectra_io.probe import CONTAINER_SIGNATURES, OLE2_SIGNATURE

ROOT = Path(__file__).resolve().parents[2]
FORMATS_DIR = ROOT / "packages" / "formats"
DOCS_MATRIX = ROOT / "docs" / "formats" / "README.md"

#: Priorities a bundled plugin is allowed to use. The default (100) is
#: deliberately absent: a plugin that forgets to declare a priority must fail.
ALLOWED_PRIORITIES = {
    PRIORITY_FORMAT_MAGIC,
    PRIORITY_VENDOR_DETECTOR,
    PRIORITY_CONTAINER,
    PRIORITY_WEAK_DETECTOR,
    PRIORITY_GENERIC_DETECTOR,
    PRIORITY_EXTENSION_ONLY,
}


@dataclass(frozen=True)
class SourcePlugin:
    """One plugin package found on disk."""

    vendor: str
    format: str
    module: str
    source_root: Path


def _declares(package_dir: Path, group: str) -> bool:
    pyproject = package_dir / "pyproject.toml"
    return pyproject.exists() and f'"{group}"' in pyproject.read_text(encoding="utf-8")


def discover_source_plugins() -> list[SourcePlugin]:
    """Find every plugin package by scanning the source tree."""
    found: list[SourcePlugin] = []
    for vendor_dir in sorted(FORMATS_DIR.iterdir()):
        if not vendor_dir.is_dir():
            continue
        for format_dir in sorted(vendor_dir.iterdir()):
            src = format_dir / "src"
            if not src.is_dir() or not _declares(format_dir, ENTRY_POINT_GROUP):
                continue
            for module_dir in sorted(src.iterdir()):
                if module_dir.is_dir() and (module_dir / "__init__.py").exists():
                    found.append(
                        SourcePlugin(
                            vendor=vendor_dir.name,
                            format=format_dir.name,
                            module=module_dir.name,
                            source_root=src,
                        )
                    )
    return found


def discover_source_rejections() -> list[SourcePlugin]:
    """Find every reject-only package by scanning the source tree."""
    found: list[SourcePlugin] = []
    for vendor_dir in sorted(FORMATS_DIR.iterdir()):
        if not vendor_dir.is_dir():
            continue
        for format_dir in sorted(vendor_dir.iterdir()):
            src = format_dir / "src"
            if not src.is_dir() or not _declares(format_dir, REJECTION_ENTRY_POINT_GROUP):
                continue
            for module_dir in sorted(src.iterdir()):
                if module_dir.is_dir() and (module_dir / "__init__.py").exists():
                    found.append(
                        SourcePlugin(
                            vendor=vendor_dir.name,
                            format=format_dir.name,
                            module=module_dir.name,
                            source_root=src,
                        )
                    )
    return found


def load_module(source: SourcePlugin):
    entry = str(source.source_root)
    if entry not in sys.path:
        sys.path.insert(0, entry)
    return importlib.import_module(source.module)


def load_plugin(source: SourcePlugin) -> FormatPlugin:
    """Import a plugin package and return its FormatPlugin."""
    module = load_module(source)
    plugin = getattr(module, "plugin", None)
    assert isinstance(plugin, FormatPlugin), f"{source.module} does not export a FormatPlugin"
    return plugin


def installed_entry_points() -> list:
    """Every installed plugin entry point."""
    return list(entry_points(group=ENTRY_POINT_GROUP))


SOURCE_PLUGINS = discover_source_plugins()
SOURCE_REJECTIONS = discover_source_rejections()


def test_the_source_tree_has_plugins():
    assert SOURCE_PLUGINS, "no plugin packages were found under packages/formats"


def test_the_source_tree_has_rejection_packages():
    assert SOURCE_REJECTIONS, "no reject-only packages were found under packages/formats"


def test_every_plugin_package_publishes_its_entry_point():
    published = {entry.value.partition(":")[0]: entry for entry in installed_entry_points()}
    for source in SOURCE_PLUGINS:
        assert source.module in published, (
            f"{source.module} is not registered under the {ENTRY_POINT_GROUP!r} entry-point group"
        )
        entry = published[source.module]
        assert entry.value == f"{source.module}:plugin"
        assert entry.load().name == load_plugin(source).name


def test_every_installed_entry_point_belongs_to_a_package_in_this_repo():
    source_modules = {source.module for source in SOURCE_PLUGINS}
    for entry in installed_entry_points():
        module_name = entry.value.partition(":")[0]
        assert module_name in source_modules, (
            f"entry point {entry.name!r} points at {entry.value!r}, which has no "
            "source package under packages/formats"
        )


def test_entry_point_names_are_unique():
    names = [entry.name for entry in installed_entry_points()]
    assert len(names) == len(set(names))


def test_every_rejection_package_publishes_its_entry_point():
    published = {
        entry.value.partition(":")[0]: entry
        for entry in entry_points(group=REJECTION_ENTRY_POINT_GROUP)
    }
    for source in SOURCE_REJECTIONS:
        assert source.module in published, (
            f"{source.module} is not registered under the "
            f"{REJECTION_ENTRY_POINT_GROUP!r} entry-point group"
        )
        entry = published[source.module]
        assert entry.value == f"{source.module}:rejections"
        assert entry.load()


def test_every_rejection_entry_point_belongs_to_a_package_in_this_repo():
    source_modules = {source.module for source in SOURCE_REJECTIONS}
    for entry in entry_points(group=REJECTION_ENTRY_POINT_GROUP):
        module_name = entry.value.partition(":")[0]
        assert module_name in source_modules, (
            f"rejection entry point {entry.name!r} points at {entry.value!r}, "
            "which has no source package under packages/formats"
        )


def test_rejections_explain_themselves_and_declare_a_priority():
    for source in SOURCE_REJECTIONS:
        module = load_module(source)
        declarations = getattr(module, "rejections", None)
        assert declarations, f"{source.module} does not export rejections"
        for rejection in declarations:
            assert isinstance(rejection, FormatRejection)
            assert rejection.reason, f"{rejection.name} has no reason"
            assert rejection.suggestion, f"{rejection.name} has no suggestion"
            assert rejection.priority in ALLOWED_PRIORITIES, (
                f"{rejection.name} uses the default or an undocumented priority"
            )


def test_directory_plugins_declare_their_layout():
    for source in SOURCE_PLUGINS:
        plugin = load_plugin(source)
        if plugin.supports_directories:
            assert plugin.directory_entries or plugin.directory_detector, (
                f"{plugin.name} opts into directories but declares no layout"
            )
        if plugin.directory_entries or plugin.directory_detector:
            assert plugin.supports_directories, (
                f"{plugin.name} declares directory fields without supports_directories"
            )


def test_every_self_identifying_plugin_has_a_fixture_generator():
    missing = []
    for source in SOURCE_PLUGINS:
        plugin = load_plugin(source)
        if _needs_generator(plugin) and plugin.name not in GENERATORS:
            missing.append(plugin.name)
    assert not missing, "missing fixture generators for: " + ", ".join(sorted(missing))


def test_every_plugin_declares_an_explicit_priority():
    for source in SOURCE_PLUGINS:
        plugin = load_plugin(source)
        assert plugin.priority in ALLOWED_PRIORITIES, (
            f"{plugin.name} uses the default or an undocumented priority "
            f"({plugin.priority}); declare one of the PRIORITY_* constants"
        )


def test_only_generic_readers_may_be_fallbacks():
    """The generic fallback is a claim about content, not a priority trick.

    A fallback wins extension-only ties, so a vendor plugin that sets the flag
    could reclaim plain CSV/TXT files without any content evidence. Only a
    reader with no vendor signature and a generic priority may declare it.
    """
    fallbacks = set()
    for source in SOURCE_PLUGINS:
        plugin = load_plugin(source)
        if not plugin.fallback:
            continue
        fallbacks.add(plugin.name)
        assert not plugin.magic, f"{plugin.name} has a magic signature, it is not generic"
        assert plugin.container is None, f"{plugin.name} requires a container"
        assert plugin.priority >= PRIORITY_GENERIC_DETECTOR, (
            f"{plugin.name} claims a vendor priority; a fallback must be a generic reader"
        )
        assert plugin.can_read, f"{plugin.name} is a fallback without a reader"

    assert "csv" in fallbacks, "the delimited table reader is the last generic fallback"


def test_containers_are_declared_not_hidden_in_magic():
    for source in SOURCE_PLUGINS:
        plugin = load_plugin(source)
        if plugin.container is not None:
            assert plugin.container in CONTAINER_SIGNATURES
        for entry in plugin.magic:
            signature = bytes(entry[1]) if isinstance(entry, tuple) else bytes(entry)
            assert signature != OLE2_SIGNATURE, (
                f"{plugin.name} treats the generic OLE2 container signature as a "
                "format magic; declare container=OLE2 instead"
            )


def test_omnic_registers_every_readable_extension():
    plugin = default_registry().get("thermo-omnic")
    assert {".spa", ".spg", ".srs"} <= set(plugin.extensions)
    assert len(plugin.magic) >= 2


def test_support_matrix_is_generated_from_the_same_set_of_plugins():
    generator = _load_support_matrix()
    discovered = {plugin.name for plugin in generator.discover()}
    registered = {plugin.name for plugin in default_registry().all()}
    assert discovered == registered
    assert DOCS_MATRIX.read_text(encoding="utf-8") == generator.render(generator.discover())


def _needs_generator(plugin: FormatPlugin) -> bool:
    return bool(plugin.magic or plugin.detector or plugin.container or plugin.supports_directories)


def _load_support_matrix():
    path = ROOT / "tools" / "support-matrix" / "generate.py"
    spec = importlib.util.spec_from_file_location("support_matrix_generate", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
