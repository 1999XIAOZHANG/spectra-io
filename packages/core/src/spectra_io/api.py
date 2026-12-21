"""The public API: read, write, convert, inspect."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .errors import FormatError, SpectraIOError, UnknownFormatError, WriteNotSupportedError
from .lazy import LAZY_ACTIVE, LAZY_REASON, LAZY_REQUESTED
from .model import Dataset, Provenance
from .probe import matching_extension
from .registry import FormatPlugin, Registry, discover_plugins, discover_rejections


@lru_cache(maxsize=1)
def default_registry() -> Registry:
    """The process-wide registry, populated from installed plugins."""
    registry = Registry()
    for plugin in discover_plugins(warnings=registry.warnings):
        try:
            registry.register(plugin, override=True)
        except Exception as exc:
            registry.warnings.append(f"{plugin.name}: {exc}")
    for rejection in discover_rejections(warnings=registry.warnings):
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
    lazy: bool = False,
) -> Dataset:
    """Read a file or directory into a Dataset, detecting the format when not given.

    The default (``lazy=False``) keeps the 1.x contract: the returned Dataset is
    fully loaded. ``lazy=True`` asks the plugin for its memory-mapped path when
    it has one. Laziness is never silent: when the payload cannot be mapped the
    Dataset is returned loaded and ``metadata["lazy.reason"]`` explains why, so
    the caller can inspect :attr:`Dataset.is_lazy` and decide.
    """
    path = Path(path)
    reg = _registry(registry)

    if format is not None:
        plugin = reg.get(format)
    else:
        plugin = reg.detect(path)

    reader = plugin.lazy_reader if lazy else plugin.reader
    if reader is None:
        if plugin.reader is None:
            raise UnknownFormatError(f"plugin {plugin.name!r} cannot read files")
        reader = plugin.reader

    try:
        dataset = reader(path)
    except OSError as exc:
        raise SpectraIOError(f"cannot read {path}: {exc.strerror or exc}") from exc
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
    dataset = dataset.with_provenance(provenance)

    if lazy and not dataset.is_lazy:
        reason = dataset.metadata.get(LAZY_REASON)
        if not reason:
            if plugin.lazy_reader is None:
                reason = f"plugin {plugin.name!r} has no lazy reader"
            else:
                reason = f"plugin {plugin.name!r} could not map this payload"
        dataset.metadata[LAZY_REQUESTED] = True
        dataset.metadata[LAZY_ACTIVE] = False
        dataset.metadata[LAZY_REASON] = str(reason)

    return dataset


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

    try:
        plugin.writer(path, dataset)
    except OSError as exc:
        raise SpectraIOError(f"cannot write {path}: {exc.strerror or exc}") from exc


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
