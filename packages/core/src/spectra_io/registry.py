"""The plugin registry: what a format plugin is and how plugins are found."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from .errors import PluginError, UnknownFormatError
from .model import Dataset
from .sniff import DEFAULT_PRIORITY, sniff_file

#: Bumped whenever the plugin contract changes in a breaking way.
PLUGIN_API_VERSION = 1

#: The entry-point group every format plugin publishes itself under.
ENTRY_POINT_GROUP = "spectra_io.formats"

#: A magic signature: bytes at offset 0, or an (offset, bytes) pair.
Magic = bytes | tuple[int, bytes]


@dataclass(frozen=True)
class FormatPlugin:
    """Everything the core needs to know about one file format.

    reader: called with a path, returns a Dataset.
    writer: optional; called with (path, dataset).
    container: the physical envelope the format lives in, for example
        ``"ole2"``. It is a precondition, not format evidence: an OLE2 file is
        shared by many vendors, so a plugin must still match a magic signature,
        a detector or an extension.
    magic: format-specific signatures matched against the first bytes of the
        file. Use (offset, bytes) when the signature does not start at byte 0.
        Never put a generic container signature here; declare ``container``
        instead.
    detector: optional content check, for formats that share an extension
        with other vendors (for example a .csv that is really a SCiO export).
        It receives the file head and the file suffix, so a plugin can require
        both before claiming a file.
    priority: tie-breaker only. Lower wins, and it is consulted only when two
        plugins have the same evidence score. Use one of the PRIORITY_*
        constants from :mod:`spectra_io.sniff`.
    """

    name: str
    vendor: str
    extensions: tuple[str, ...] = ()
    magic: tuple[Magic, ...] = ()
    reader: Callable[[Path], Dataset] | None = None
    writer: Callable[[Path, Dataset], None] | None = None
    description: str = ""
    priority: int = DEFAULT_PRIORITY
    experimental: bool = False
    api_version: int = PLUGIN_API_VERSION
    detector: Callable[[bytes, str], bool] | None = None
    container: str | None = None

    @property
    def can_read(self) -> bool:
        return self.reader is not None

    @property
    def can_write(self) -> bool:
        return self.writer is not None

    def matches_magic(self, head: bytes) -> bool:
        """True when the file starts with one of the plugin signatures."""
        for entry in self.magic:
            if isinstance(entry, tuple):
                offset, signature = int(entry[0]), bytes(entry[1])
            else:
                offset, signature = 0, bytes(entry)
            if signature and head[offset : offset + len(signature)] == signature:
                return True
        return False


class Registry:
    """A collection of format plugins."""

    def __init__(self, plugins: Iterable[FormatPlugin] = ()) -> None:
        self._plugins: dict[str, FormatPlugin] = {}
        self.warnings: list[str] = []
        for plugin in plugins:
            self.register(plugin)

    def register(self, plugin: FormatPlugin, *, override: bool = False) -> FormatPlugin:
        """Add a plugin to the registry."""
        if plugin.api_version != PLUGIN_API_VERSION:
            raise PluginError(
                f"plugin {plugin.name!r} targets API version {plugin.api_version}, "
                f"core supports {PLUGIN_API_VERSION}"
            )
        if plugin.name in self._plugins and not override:
            raise PluginError(f"plugin {plugin.name!r} is already registered")
        self._plugins[plugin.name] = plugin
        return plugin

    def unregister(self, name: str) -> None:
        self._plugins.pop(name, None)

    def get(self, name: str) -> FormatPlugin:
        try:
            return self._plugins[name]
        except KeyError:
            raise UnknownFormatError(
                f"no plugin named {name!r}",
                candidates=tuple(sorted(self._plugins)),
            ) from None

    def all(self) -> tuple[FormatPlugin, ...]:
        """All registered plugins, ordered by vendor then name."""
        return tuple(sorted(self._plugins.values(), key=lambda p: (p.vendor, p.name)))

    def __contains__(self, name: object) -> bool:
        return name in self._plugins

    def __len__(self) -> int:
        return len(self._plugins)

    def __iter__(self) -> Iterator[FormatPlugin]:
        return iter(self.all())

    def detect(self, path: Path | str) -> FormatPlugin:
        """Find the plugin that claims the given file."""
        path = Path(path)
        plugin = sniff_file(path, self.all())
        if plugin is None:
            raise UnknownFormatError(
                f"cannot determine the format of {path.name}",
                candidates=tuple(sorted(self._plugins)),
            )
        return plugin


def discover_plugins(group: str = ENTRY_POINT_GROUP) -> list[FormatPlugin]:
    """Load every plugin published under the entry-point group."""
    plugins: list[FormatPlugin] = []
    for entry in entry_points(group=group):
        try:
            plugin = entry.load()
        except Exception as exc:
            raise PluginError(f"cannot load plugin {entry.name!r}: {exc}") from exc
        if not isinstance(plugin, FormatPlugin):
            raise PluginError(f"entry point {entry.name!r} did not provide a FormatPlugin")
        plugins.append(plugin)
    return plugins
