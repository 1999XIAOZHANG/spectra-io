"""Format sniffing: magic bytes first, extension as a hint."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import FormatPlugin

#: How many bytes the sniffer reads. Content detectors need enough of the
#: head to see a whole header line, which can be longer than 64 bytes.
HEAD_BYTES = 4096

# Score weights: a content detector always wins, then a magic signature,
# then an extension match.
DETECTOR_SCORE = 5000
MAGIC_SCORE = 1000
EXTENSION_SCORE = 100


def _signature_offset(entry: bytes | tuple[int, bytes]) -> tuple[int, bytes]:
    """Normalise a magic entry into (offset, signature).

    A plain bytes value is matched at offset 0; a (offset, bytes) tuple lets a
    plugin describe a signature that does not start at the beginning of the file
    (the SPC format, for instance, keeps its version byte at offset 1).
    """
    if isinstance(entry, tuple):
        return int(entry[0]), bytes(entry[1])
    return 0, bytes(entry)


def score(plugin: FormatPlugin, head: bytes, suffix: str) -> int:
    """Return how strongly a plugin claims the given file head."""
    if plugin.detector is not None:
        try:
            if plugin.detector(head, suffix):
                return DETECTOR_SCORE
        except Exception:
            pass
    total = 0
    for entry in plugin.magic:
        offset, signature = _signature_offset(entry)
        if not signature:
            continue
        if head[offset : offset + len(signature)] == signature:
            total += MAGIC_SCORE + len(signature)
    if suffix and suffix.lower() in plugin.extensions:
        total += EXTENSION_SCORE
    return total


def sniff(
    head: bytes,
    suffix: str,
    plugins: Iterable[FormatPlugin],
) -> FormatPlugin | None:
    """Pick the best plugin for a file head and extension, or None."""
    ranked = sorted(
        ((score(p, head, suffix), p) for p in plugins),
        key=lambda item: (-item[0], item[1].priority, item[1].name),
    )
    if not ranked or ranked[0][0] <= 0:
        return None
    return ranked[0][1]


def sniff_file(path: Path | str, plugins: Sequence[FormatPlugin]) -> FormatPlugin | None:
    """Read the head of a file and sniff it."""
    path = Path(path)
    with open(path, "rb") as fh:
        head = fh.read(HEAD_BYTES)
    return sniff(head, path.suffix.lower(), plugins)
