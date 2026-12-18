"""Format detection: score the evidence and choose a plugin.

The detection pipeline is deliberately split in two:

1. :mod:`spectra_io.probe` collects factual evidence: the container, magic
   signatures, content detectors and the extension.
2. This module turns that evidence into a score and ranks the plugins.

The container alone is never enough to claim a format. OLE2, for example, is
shared by JASCO, Agilent and many other vendors, so a plugin that expects OLE2
must still match an extension or a format detector.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .errors import AmbiguousFormatError
from .probe import probe

if TYPE_CHECKING:
    from .registry import FormatPlugin, FormatRejection

#: How many bytes the sniffer reads. Content detectors need enough of the
#: head to see a whole header line, which can be longer than 64 bytes.
HEAD_BYTES = 4096

#: Priority values. Lower wins. Priority is only consulted when two plugins
#: have exactly the same evidence score; it is not a substitute for evidence.
PRIORITY_FORMAT_MAGIC = 10
PRIORITY_VENDOR_DETECTOR = 20
PRIORITY_CONTAINER = 30
PRIORITY_WEAK_DETECTOR = 60
PRIORITY_GENERIC_DETECTOR = 80
PRIORITY_EXTENSION_ONLY = 90
DEFAULT_PRIORITY = 100

# Score weights. A content detector always beats a magic signature, a magic
# signature beats an extension, and the container adds a small bonus once the
# plugin already has format-specific evidence.
DETECTOR_SCORE = 5000
MAGIC_SCORE = 1000
EXTENSION_SCORE = 100
CONTAINER_SCORE = 10


def score(plugin: FormatPlugin | FormatRejection, head: bytes, suffix: str) -> int:
    """Return how strongly a plugin claims the given file head.

    The byte facts come from :func:`spectra_io.probe.probe`; this function only
    turns them into a comparable score. The container is a gate: a plugin that
    declares ``container="ole2"`` is ignored when the bytes are not an OLE2
    document. A matching container only adds a bonus after the plugin has
    matched something format-specific, so an OLE2 file is not claimed by every
    OLE2 plugin.
    """
    facts = probe(plugin, head, suffix)
    if not facts.container_match:
        return 0
    if facts.detector_match:
        return DETECTOR_SCORE + (CONTAINER_SCORE if plugin.container else 0)

    total = facts.magic_hits * MAGIC_SCORE + facts.magic_bytes
    if facts.extension_match:
        total += EXTENSION_SCORE
    if total and plugin.container:
        total += CONTAINER_SCORE
    return total


def sniff(
    head: bytes,
    suffix: str,
    plugins: Iterable[FormatPlugin | FormatRejection],
) -> FormatPlugin | FormatRejection | None:
    """Pick the best plugin for a file head and extension, or None.

    Raises :class:`AmbiguousFormatError` when two plugins have the same score
    and priority *and* that score includes content evidence. The plugin name is
    never used to break such a tie: an arbitrary alphabetical winner hides
    registration mistakes. Extension-only ties are weak evidence and fall back
    to priority.
    """
    ranked = sorted(
        ((score(p, head, suffix), p) for p in plugins),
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
    # An extension-only tie is weak evidence, so priority is enough to settle
    # it. A tie with real content evidence means two formats genuinely claim
    # the same bytes, which must be reported instead of guessed.
    if len(tied) > 1 and best_score > EXTENSION_SCORE:
        names = tuple(sorted(plugin.name for plugin in tied))
        raise AmbiguousFormatError(
            "several formats claim the file with equal evidence: " + ", ".join(names),
            candidates=names,
        )
    return best


def sniff_file(path: Path | str, plugins: Sequence[FormatPlugin]) -> FormatPlugin | None:
    """Read the head of a file and sniff it."""
    path = Path(path)
    with open(path, "rb") as fh:
        head = fh.read(HEAD_BYTES)
    return sniff(head, path.suffix.lower(), plugins)
