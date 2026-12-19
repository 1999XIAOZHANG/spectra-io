"""The public API: read, write, convert, inspect."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .errors import FormatError, UnknownFormatError, WriteNotSupportedError
from .model import Dataset, Provenance
from .probe import matching_extension
from .registry import FormatPlugin, Registry, discover_plugins, discover_rejections


@lru_cache(maxsize=1)
def default_registry() -> Registry:
    """The process-wide registry, populated from installed plugins."""
    registry = Registry()
    for plugin in discover_plugins():
        try:
            registry.register(plugin, override=True)
        except Exception as exc:
            registry.warnings.append(f"{plugin.name}: {exc}")
    for rejection in discover_rejections():
        try:
            registry.register_rejection(rejection, override=True)
        except Exception as exc:
            registry.warnings.append(f"{rejection.name}: {exc}")
    return registry


def _registry(registry: Registry | None) -> Registry:
    return registry if registry is not None else default_registry()


def list_formats(registry: Registry | None = None) -> tuple[FormatPlugin, ...]:
    """Every format that can currently be read or written."""
    return _registry(registry).all()


def read_dataset(
    path: Path | str,
    *,
    format: str | None = None,
    registry: Registry | None = None,
) -> Dataset:
    """Read a file or directory into a Dataset, detecting the format when not given."""
    path = Path(path)
    reg = _registry(registry)

    if format is not None:
        plugin = reg.get(format)
    else:
        plugin = reg.detect(path)

    if plugin.reader is None:
        raise UnknownFormatError(f"plugin {plugin.name!r} cannot read files")

    dataset = plugin.reader(path)
    if not isinstance(dataset, Dataset):
        raise FormatError(f"plugin {plugin.name!r} did not return a Dataset")

    producer = dataset.provenance.producer if dataset.provenance else None
    revision = dataset.provenance.spec_revision if dataset.provenance else None
    notes = tuple(dataset.provenance.notes) if dataset.provenance else ()
    provenance = Provenance(
        format_name=plugin.name,
        producer=producer,
        source_path=str(path),
        spec_revision=revision,
        notes=notes,
    )
    return dataset.with_provenance(provenance)


def write_dataset(
    path: Path | str,
    dataset: Dataset,
    *,
    format: str | None = None,
    registry: Registry | None = None,
) -> None:
    """Write a Dataset out in the given format (detected from the extension)."""
    path = Path(path)
    reg = _registry(registry)

    if format is not None:
        plugin = reg.get(format)
    else:
        plugin = _plugin_for_output(reg, path)

    if plugin.writer is None:
        raise WriteNotSupportedError(f"plugin {plugin.name!r} cannot write files")

    plugin.writer(path, dataset)


def convert(
    src: Path | str,
    dst: Path | str,
    *,
    registry: Registry | None = None,
    src_format: str | None = None,
    dst_format: str | None = None,
) -> Dataset:
    """Read one file and write it out in another format."""
    dataset = read_dataset(src, format=src_format, registry=registry)
    write_dataset(dst, dataset, format=dst_format, registry=registry)
    return dataset


def _plugin_for_output(registry: Registry, path: Path) -> FormatPlugin:
    """Find a writer for the target path.

    Extension matching is the same as on the detection side
    (:func:`spectra_io.probe.matching_extension`): the whole file name is
    matched, not just the last suffix, so a compound extension such as
    ``.asm.json`` beats a plain ``.json`` writer. The longest match wins.
    """
    name = path.name
    matches: list[tuple[int, FormatPlugin]] = []
    for plugin in registry.all():
        if not plugin.can_write:
            continue
        extension = matching_extension(name, plugin.extensions)
        if extension:
            matches.append((len(extension), plugin))

    if matches:
        matches.sort(key=lambda item: (-item[0], item[1].vendor, item[1].name))
        return matches[0][1]

    suffix = path.suffix.lower()
    raise UnknownFormatError(
        f"no plugin can write {suffix or path.name!r}",
        candidates=tuple(sorted(p.name for p in registry.all() if p.can_write)),
    )
