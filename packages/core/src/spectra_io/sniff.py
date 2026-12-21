"""Format detection: score the evidence and choose a plugin.

The detection pipeline is deliberately split in two:

1. :mod:`spectra_io.probe` collects factual evidence: the container, magic
   signatures, content detectors and the extension.
2. This module turns that evidence into a score and ranks the plugins.

The container alone is never enough to claim a format. OLE2, for example, is
shared by JASCO, Agilent and many other vendors, so a plugin that expects OLE2
must still match an extension or a format detector. The file name is weaker
still: a numeric suffix such as ``.0`` names a position in an acquisition
series, so it never counts as format evidence on its own.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .errors import AmbiguousFormatError
from .probe import ProbeResult, is_sequence_extension, matching_extension, probe

if TYPE_CHECKING:
    from .registry import FormatPlugin, FormatRejection

#: How many bytes the sniffer reads by default. A content detector must be able
#: to see a whole header, and some headers are long: the first ``specs.de`` of a
#: SpecsLab 2 document sits around offset 4 KiB in the reference file, and an
#: HDF5 object header may follow a long user block. 64 KiB covers those layouts
#: while keeping the read cheap (one buffered read, no whole-file scan).
DEFAULT_HEAD_BYTES = 64 * 1024

#: The default window, kept as a public constant for plugins and tests.
HEAD_BYTES = DEFAULT_HEAD_BYTES

#: Upper bound for the configurable window. Detection reads a prefix of every
#: candidate file, so an unbounded value would turn it into a full file scan.
MAX_HEAD_BYTES = 1024 * 1024

#: Environment variable that overrides the window, in bytes.
HEAD_BYTES_ENV = "SPECTRA_IO_HEAD_BYTES"


def head_bytes() -> int:
    """The number of bytes the sniffer reads.

    ``SPECTRA_IO_HEAD_BYTES`` overrides :data:`DEFAULT_HEAD_BYTES`. An
    unparsable or non-positive value falls back to the default instead of
    raising: detection is on the read path, so a typo in the environment must
    not make every read fail. Values above :data:`MAX_HEAD_BYTES` are capped.
    """
    override = os.environ.get(HEAD_BYTES_ENV)
    if override is None or not override.strip():
        return DEFAULT_HEAD_BYTES
    try:
        value = int(override.strip())
    except ValueError:
        return DEFAULT_HEAD_BYTES
    if value <= 0:
        return DEFAULT_HEAD_BYTES
    return min(value, MAX_HEAD_BYTES)


def read_head(fh) -> bytes:
    """Read the detection window from an open binary file object."""
    return fh.read(head_bytes())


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


def score(
    plugin: FormatPlugin | FormatRejection,
    head: bytes,
    suffix: str,
    name: str = "",
) -> int:
    """Return how strongly a plugin claims the given file head.

    The byte facts come from :func:`spectra_io.probe.probe`; this function only
    turns them into a comparable score. The container is a gate: a plugin that
    declares ``container="ole2"`` is ignored when the bytes are not an OLE2
    document. A matching container only adds a bonus after the plugin has
    matched something format-specific, so an OLE2 file is not claimed by every
    OLE2 plugin.
    """
    return score_facts(plugin, probe(plugin, head, suffix, name))


def score_facts(plugin: FormatPlugin | FormatRejection, facts: ProbeResult) -> int:
    """Turn already collected probe facts into a score."""
    if not facts.container_match:
        return 0
    if facts.detector_match:
        return DETECTOR_SCORE + (CONTAINER_SCORE if plugin.container else 0)

    total = facts.magic_hits * MAGIC_SCORE + facts.magic_bytes
    # A numeric suffix such as ``.0`` names a position in an acquisition
    # series, not a format. Any numbered dump is called ``data.0``, so that
    # suffix never proves anything on its own; only the content can.
    if facts.extension_match and not is_sequence_extension(facts.extension):
        total += EXTENSION_SCORE
    if total and plugin.container:
        total += CONTAINER_SCORE
    return total


def _rank_key(
    plugin: FormatPlugin | FormatRejection,
    head: bytes,
    suffix: str,
    name: str,
) -> tuple[int, int, int, int, str]:
    """Build the sort key for one plugin: strongest evidence first.

    When the extension is the only evidence, two extra rules apply, because a
    bare file name cannot distinguish "vendor export" from "generic table":

    - a generic fallback beats a non-fallback, so a vendor plugin whose content
      detector did not fire cannot report a format error for a plain CSV/TXT;
    - among equals the longest declared extension wins, so ``.asm.json`` is a
      stronger claim than ``.json``.
    """
    facts = probe(plugin, head, suffix, name)
    value = score_facts(plugin, facts)
    extension_only = facts.magic_hits == 0 and not facts.detector_match
    if extension_only:
        specificity = len(matching_extension(name or suffix, plugin.extensions))
        # A FormatRejection has no fallback field: it never stands in for the
        # generic text readers.
        is_fallback = bool(getattr(plugin, "fallback", False))
        return (
            -value,
            0 if is_fallback else 1,
            -specificity,
            plugin.priority,
            plugin.name,
        )
    return (-value, 0, 0, plugin.priority, plugin.name)


def sniff(
    head: bytes,
    suffix: str,
    plugins: Iterable[FormatPlugin | FormatRejection],
    name: str = "",
) -> FormatPlugin | FormatRejection | None:
    """Pick the best plugin for a file head and extension, or None.

    Raises :class:`AmbiguousFormatError` when two plugins have the same score
    and priority *and* that score includes content evidence. The plugin name is
    never used to break such a tie: an arbitrary alphabetical winner hides
    registration mistakes. Extension-only ties are weak evidence and fall back
    to the generic fallback flag, then to priority.

    ``name`` is the whole file name, used for extension matching only; content
    detectors keep receiving ``suffix``.
    """
    ranked = sorted((_rank_key(plugin, head, suffix, name), plugin) for plugin in plugins)
    if not ranked:
        return None

    best_key, best = ranked[0]
    best_score = -best_key[0]
    if best_score <= 0:
        return None

    tied = [
        plugin
        for key, plugin in ranked
        if -key[0] == best_score and plugin.priority == best.priority
    ]
    # An extension-only tie is weak evidence, so the fallback flag and priority
    # are enough to settle it. A tie with real content evidence means two
    # formats genuinely claim the same bytes, which must be reported instead of
    # guessed.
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
        head = read_head(fh)
    return sniff(head, path.suffix.lower(), plugins, path.name)
