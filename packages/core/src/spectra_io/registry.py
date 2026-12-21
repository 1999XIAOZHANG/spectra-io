"""The plugin registry: what a format plugin is and how plugins are found."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from importlib.metadata import entry_points
from pathlib import Path

from .directory import DirectoryFacts, directory_facts, score_directory, sniff_directory
from .errors import KnownButRejectedError, PluginError, SpectraIOError, UnknownFormatError
from .model import Dataset
from .sniff import DEFAULT_PRIORITY, read_head, score, sniff

#: Bumped whenever the plugin contract changes in a breaking way. Version 2
#: adds directory inputs; version 1 plugins remain accepted as file-only.
PLUGIN_API_VERSION = 2

#: Plugin API versions this core can register. Additive changes keep old
#: versions working; a breaking change must drop the old version here.
SUPPORTED_PLUGIN_API_VERSIONS = (1, PLUGIN_API_VERSION)

#: The entry-point group every format plugin publishes itself under.
ENTRY_POINT_GROUP = "spectra_io.formats"

#: Reject-only declarations live in a separate group, so they never become a
#: FormatPlugin and never change the read/write contract.
REJECTION_ENTRY_POINT_GROUP = "spectra_io.rejections"

#: A magic signature: bytes at offset 0, or an (offset, bytes) pair.
Magic = bytes | tuple[int, bytes]


@dataclass(frozen=True)
class FormatPlugin:
    """Everything the core needs to know about one file format.

    reader: called with a path, returns a Dataset. The path is normally a file;
        it is a directory only when ``supports_directories`` is true.
    writer: optional; called with (path, dataset).
    lazy_reader: optional; called with a path when the caller asks for
        ``read_dataset(..., lazy=True)``. It must return a Dataset whose signals
        may be memory-mapped, and it must not silently return eager data when
        the payload cannot be mapped: it records the reason in the
        ``lazy.reason`` metadata key instead. Purely additive, so existing
        plugins keep their ``reader`` and API version.
    container: the physical envelope the format lives in, for example
        ``"ole2"``. It is a precondition, not format evidence: an OLE2 file is
        shared by many vendors, so a plugin must still match a magic signature,
        a detector or an extension.
    extensions: file name suffixes the format is usually saved with. They are
        format evidence for named formats, but a pure sequence number such as
        ``.0`` names a position in an acquisition series, not a format, and
        never lets a plugin claim a file on its own.
    magic: format-specific signatures matched against the first bytes of the
        file. Use (offset, bytes) when the signature does not start at byte 0.
        Never put a generic container signature here; declare ``container``
        instead.
    detector: optional content check, for formats that share an extension
        with other vendors (for example a .csv that is really a SCiO export).
        It receives the file head and the file suffix, so a plugin can require
        both before claiming a file.
    supports_directories: opt in to directory inputs. A plugin without this
        flag is never considered for a directory, so the file API is unchanged.
    supports_files: set to false for a directory-only plugin, so an extension
        such as ``.d`` cannot make it claim a regular file.
    directory_entries: required top-level entry names. A string means "must
        exist"; a tuple means "at least one of these must exist". For example
        ``("acqus", ("fid", "ser"))`` is the Bruker TopSpin layout.
    directory_detector: optional content check for directories. It receives
        :class:`~spectra_io.directory.DirectoryFacts` and is useful when the
        layout cannot be expressed as required top-level names.
    priority: tie-breaker only. Lower wins, and it is consulted only when two
        plugins have the same evidence score. Use one of the PRIORITY_*
        constants from :mod:`spectra_io.sniff`.
    fallback: marks a generic reader that deliberately accepts files whose only
        evidence is the extension, after every vendor content detector stayed
        silent. Without it a plain CSV/TXT would be claimed by whichever vendor
        plugin happens to share the extension, and fail with a vendor error.
        A fallback only decides extension-only ties; any content evidence still
        wins, so vendor detection is unchanged. Only plugins without a vendor
        signature may declare it; conformance enforces that.
    """

    name: str
    vendor: str
    extensions: tuple[str, ...] = ()
    magic: tuple[Magic, ...] = ()
    reader: Callable[[Path], Dataset] | None = None
    writer: Callable[[Path, Dataset], None] | None = None
    lazy_reader: Callable[[Path], Dataset] | None = None
    description: str = ""
    priority: int = DEFAULT_PRIORITY
    experimental: bool = False
    api_version: int = PLUGIN_API_VERSION
    detector: Callable[[bytes, str], bool] | None = None
    container: str | None = None
    supports_directories: bool = False
    supports_files: bool = True
    directory_entries: tuple[str | tuple[str, ...], ...] = ()
    directory_detector: Callable[[DirectoryFacts], bool] | None = None
    fallback: bool = False

    @property
    def can_read(self) -> bool:
        return self.reader is not None

    @property
    def can_read_lazily(self) -> bool:
        """True when the plugin offers a memory-mapped read path."""
        return self.lazy_reader is not None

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


@dataclass(frozen=True)
class FormatRejection:
    """A format the project recognises but deliberately does not read.

    The fields mirror the detection half of :class:`FormatPlugin`: extensions,
    magic and an optional detector, all scored by the same Probe/Detection
    chain. It has no reader or writer, so it cannot alter the read/write
    contract; it only turns an otherwise ``UnknownFormatError`` into an
    actionable :class:`KnownButRejectedError`.

    ``reason`` is required: a rejection without an explanation is just an
    unknown format with extra steps. ``suggestion`` should name an export path
    or an alternative format the user can try.
    """

    name: str
    reason: str
    vendor: str = ""
    extensions: tuple[str, ...] = ()
    magic: tuple[Magic, ...] = ()
    detector: Callable[[bytes, str], bool] | None = None
    container: str | None = None
    suggestion: str = ""
    priority: int = DEFAULT_PRIORITY
    supports_directories: bool = False
    supports_files: bool = True
    directory_entries: tuple[str | tuple[str, ...], ...] = ()
    directory_detector: Callable[[DirectoryFacts], bool] | None = None

    def matches_magic(self, head: bytes) -> bool:
        for entry in self.magic:
            if isinstance(entry, tuple):
                offset, signature = int(entry[0]), bytes(entry[1])
            else:
                offset, signature = 0, bytes(entry)
            if signature and head[offset : offset + len(signature)] == signature:
                return True
        return False


class Registry:
    """A collection of format plugins and reject-only declarations."""

    def __init__(
        self,
        plugins: Iterable[FormatPlugin] = (),
        rejections: Iterable[FormatRejection] = (),
    ) -> None:
        self._plugins: dict[str, FormatPlugin] = {}
        self._rejections: dict[str, FormatRejection] = {}
        self.warnings: list[str] = []
        for plugin in plugins:
            self.register(plugin)
        for rejection in rejections:
            self.register_rejection(rejection)

    def register(self, plugin: FormatPlugin, *, override: bool = False) -> FormatPlugin:
        """Add a plugin to the registry."""
        if plugin.api_version not in SUPPORTED_PLUGIN_API_VERSIONS:
            supported = ", ".join(str(version) for version in SUPPORTED_PLUGIN_API_VERSIONS)
            raise PluginError(
                f"plugin {plugin.name!r} targets API version {plugin.api_version}, "
                f"core supports {supported}"
            )
        if plugin.api_version < 2 and (
            plugin.supports_directories
            or plugin.directory_entries
            or plugin.directory_detector is not None
        ):
            raise PluginError(
                f"plugin {plugin.name!r} declares directory support but targets "
                "API version 1; set api_version=2"
            )
        if plugin.name in self._plugins and not override:
            raise PluginError(f"plugin {plugin.name!r} is already registered")
        self._plugins[plugin.name] = plugin
        return plugin

    def unregister(self, name: str) -> None:
        self._plugins.pop(name, None)

    def register_rejection(
        self, rejection: FormatRejection, *, override: bool = False
    ) -> FormatRejection:
        """Add a known-but-rejected format declaration."""
        if not rejection.name:
            raise PluginError("a format rejection must have a name")
        if not rejection.reason:
            raise PluginError(
                f"format rejection {rejection.name!r} must explain why it is rejected"
            )
        if rejection.name in self._rejections and not override:
            raise PluginError(f"format rejection {rejection.name!r} is already registered")
        self._rejections[rejection.name] = rejection
        return rejection

    def rejections(self) -> tuple[FormatRejection, ...]:
        """All reject-only declarations, ordered by vendor then name."""
        return tuple(sorted(self._rejections.values(), key=lambda r: (r.vendor, r.name)))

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
        """Find the plugin that claims the given file or directory.

        A reader wins when its evidence is at least as strong as a rejection.
        A rejection wins only when its content evidence is strictly stronger
        than the reader's evidence; this lets a specific "MS2+ mzML" rejection
        override the MS1 reader's extension-only claim, without letting a
        rejection steal a file that a reader recognises by content.

        Directories take a separate route: only plugins with
        ``supports_directories=True`` participate, and their evidence is the
        top-level entry layout plus an optional directory detector.
        """
        path = Path(path)
        if path.is_dir():
            return self._detect_directory(path)

        try:
            with open(path, "rb") as fh:
                head = read_head(fh)
        except OSError as exc:
            raise SpectraIOError(f"cannot read {path}: {exc.strerror or exc}") from exc
        suffix = path.suffix.lower()
        name = path.name

        plugin = sniff(head, suffix, self._file_plugins(), name)
        rejection = sniff(head, suffix, self._file_rejections(), name)
        if rejection is not None:
            plugin_score = score(plugin, head, suffix, name) if plugin is not None else 0
            rejection_score = score(rejection, head, suffix, name)
            if plugin is None or rejection_score > plugin_score:
                self._raise_rejection(path, rejection)

        if plugin is not None:
            return plugin

        raise UnknownFormatError(
            f"cannot determine the format of {path.name}",
            candidates=tuple(sorted(self._plugins)),
        )

    def _detect_directory(self, path: Path) -> FormatPlugin:
        """Detect a directory-shaped dataset without opening it as a file."""
        facts = directory_facts(path)
        plugin = sniff_directory(facts, self.all())
        rejection = sniff_directory(facts, self.rejections())
        if rejection is not None:
            plugin_score = score_directory(plugin, facts) if plugin is not None else 0
            rejection_score = score_directory(rejection, facts)
            if plugin is None or rejection_score > plugin_score:
                self._raise_rejection(path, rejection)

        if plugin is not None:
            return plugin

        raise UnknownFormatError(
            f"cannot determine the format of directory {path.name!r}",
            candidates=tuple(sorted(self._plugins)),
        )

    def _file_plugins(self) -> tuple[FormatPlugin, ...]:
        return tuple(plugin for plugin in self.all() if plugin.supports_files)

    def _file_rejections(self) -> tuple[FormatRejection, ...]:
        return tuple(rejection for rejection in self.rejections() if rejection.supports_files)

    def _raise_rejection(self, path: Path, rejection: FormatRejection) -> None:
        label = f"{rejection.name} ({rejection.vendor})" if rejection.vendor else rejection.name
        raise KnownButRejectedError(
            f"{path.name} looks like {label}, which is known but not supported",
            format_name=rejection.name,
            reason=rejection.reason,
            suggestion=rejection.suggestion,
            candidates=tuple(item.name for item in self.rejections()),
        )


def discover_plugins(
    group: str = ENTRY_POINT_GROUP,
    *,
    warnings: list[str] | None = None,
) -> list[FormatPlugin]:
    """Load every plugin published under the entry-point group.

    A plugin that fails to import must not take the whole registry down: when
    ``warnings`` is given the failure is recorded there and the remaining
    plugins still load, so one broken third-party package cannot stop every
    other format. Without ``warnings`` the failure is raised, which keeps the
    strict behaviour available for tests and tooling.
    """
    plugins: list[FormatPlugin] = []
    for entry in entry_points(group=group):
        try:
            plugin = entry.load()
            if not isinstance(plugin, FormatPlugin):
                raise PluginError(f"entry point {entry.name!r} did not provide a FormatPlugin")
        except Exception as exc:
            if warnings is None:
                raise PluginError(f"cannot load plugin {entry.name!r}: {exc}") from exc
            warnings.append(f"plugin {entry.name!r} skipped: {exc}")
            continue
        plugins.append(plugin)
    return plugins


def discover_rejections(
    group: str = REJECTION_ENTRY_POINT_GROUP,
    *,
    warnings: list[str] | None = None,
) -> list[FormatRejection]:
    """Load reject-only declarations from their entry-point group.

    An entry point may expose one :class:`FormatRejection` or a tuple/list of
    them, which keeps one package from having to register a dozen entry points.
    A declaration that fails to load is skipped when ``warnings`` is given,
    mirroring :func:`discover_plugins`.
    """
    rejections: list[FormatRejection] = []
    for entry in entry_points(group=group):
        try:
            value = entry.load()
            if isinstance(value, FormatRejection):
                items: Iterable[object] = (value,)
            elif isinstance(value, (tuple, list)):
                items = value
            else:
                raise PluginError(
                    f"entry point {entry.name!r} did not provide FormatRejection declarations"
                )
            for item in items:
                if not isinstance(item, FormatRejection):
                    raise PluginError(
                        f"entry point {entry.name!r} contains a non-FormatRejection value"
                    )
                rejections.append(item)
        except Exception as exc:
            if warnings is None:
                raise PluginError(f"cannot load format rejections {entry.name!r}: {exc}") from exc
            warnings.append(f"rejections {entry.name!r} skipped: {exc}")
    return rejections
