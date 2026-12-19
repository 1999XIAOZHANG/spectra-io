"""Directory probing for dataset-style formats.

Some instruments store one measurement as a directory rather than a single
file: Bruker TopSpin uses ``<name>.d/`` with ``acqus`` and ``fid``/``ser``,
Agilent/Varian uses ``fid`` + ``procpar``, and several chromatography vendors
use their own directory layouts.

The file pipeline reads a head of bytes. A directory has no head, so this module
collects its top-level names and scores plugins against that factual evidence.
It deliberately does not change the reader contract: a reader still receives a
``Path``; it simply may now receive a directory when its plugin declares
``supports_directories=True``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .errors import AmbiguousFormatError, UnknownFormatError
from .sniff import DETECTOR_SCORE, EXTENSION_SCORE, MAGIC_SCORE

if TYPE_CHECKING:
    from .registry import FormatPlugin, FormatRejection


@dataclass(frozen=True)
class DirectoryFacts:
    """Top-level facts about a directory, collected once per detection."""

    path: Path
    names: frozenset[str]
    suffix: str

    def has(self, *names: str) -> bool:
        """True when every given top-level name exists (case-sensitive)."""
        return all(name in self.names for name in names)


def directory_facts(path: Path | str) -> DirectoryFacts:
    """Read the top-level names of a directory."""
    path = Path(path)
    try:
        names = frozenset(entry.name for entry in path.iterdir())
    except OSError as exc:
        raise UnknownFormatError(f"cannot list directory {path.name!r}: {exc}") from exc
    return DirectoryFacts(path=path, names=names, suffix=path.suffix.lower())


def _entries_match(required: tuple[str | tuple[str, ...], ...], names: frozenset[str]) -> bool:
    """Match a required-name expression.

    A string means the entry must exist; a tuple means at least one of its
    names must exist. For example ``("acqus", ("fid", "ser"))`` requires
    ``acqus`` and either ``fid`` or ``ser``.
    """
    for item in required:
        if isinstance(item, tuple):
            if not any(name in names for name in item):
                return False
        elif item not in names:
            return False
    return True


def score_directory(
    plugin: FormatPlugin | FormatRejection,
    facts: DirectoryFacts,
) -> int:
    """Return how strongly a plugin claims a directory.

    Only plugins that opt in with ``supports_directories`` participate. A
    directory detector is content evidence (it can inspect any entry), a
    required-entry match is structural evidence, and the directory suffix is a
    weak hint. The weights mirror the file pipeline so the two rankings stay
    comparable.

    The suffix is additive only on top of structural or content evidence. A
    directory *name* is weaker than a file extension: many vendors use ``.d``,
    ``.raw`` or ``.D`` for unrelated instruments, so an empty ``sample.D/``
    must stay unknown rather than becoming Bruker TopSpin data.
    """
    if not plugin.supports_directories:
        return 0

    if plugin.directory_detector is not None:
        try:
            if plugin.directory_detector(facts):
                return DETECTOR_SCORE
        except Exception:
            return 0

    if not plugin.directory_entries or not _entries_match(plugin.directory_entries, facts.names):
        return 0

    total = MAGIC_SCORE + len(plugin.directory_entries)
    if facts.suffix and facts.suffix in plugin.extensions:
        total += EXTENSION_SCORE
    return total


def sniff_directory(
    facts: DirectoryFacts,
    plugins: Iterable[FormatPlugin | FormatRejection],
) -> FormatPlugin | FormatRejection | None:
    """Pick the best directory plugin, or None when no plugin claims it."""
    ranked = sorted(
        ((score_directory(plugin, facts), plugin) for plugin in plugins),
        key=lambda item: (-item[0], item[1].priority, item[1].name),
    )
    if not ranked or ranked[0][0] <= 0:
        return None

    best_score, best = ranked[0]
    tied = [
        plugin
        for value, plugin in ranked
        if value == best_score and plugin.priority == best.priority
    ]
    if len(tied) > 1 and best_score > EXTENSION_SCORE:
        names = tuple(sorted(plugin.name for plugin in tied))
        raise AmbiguousFormatError(
            "several formats claim the directory with equal evidence: " + ", ".join(names),
            candidates=names,
        )
    return best
