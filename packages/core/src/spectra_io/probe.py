"""Container and byte probes.

A probe answers factual questions about the bytes and the file name. It never
decides which format a file is; that belongs to :mod:`spectra_io.sniff`.

Two kinds of evidence live here:

- **container**: the physical envelope, for example OLE2. A compound document
  is shared by JASCO, Agilent and many other vendors, so it is not a format
  signature.
- **magic / detector / extension**: format-specific facts declared by a plugin.
  A plugin can require a container with ``FormatPlugin.container``; when the
  requirement does not hold the plugin is not considered at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .registry import FormatPlugin, FormatRejection

#: The OLE2 compound document signature (Microsoft Compound File).
OLE2_SIGNATURE = bytes.fromhex("d0cf11e0a1b11ae1")

#: The OLE2 container name plugins use in ``FormatPlugin.container``.
OLE2 = "ole2"

#: Every container we can identify, by signature at offset 0.
CONTAINER_SIGNATURES: dict[str, bytes] = {
    OLE2: OLE2_SIGNATURE,
}


@dataclass(frozen=True)
class ProbeResult:
    """What the bytes and the file name say about one plugin.

    This is evidence only. Turning evidence into a score and choosing a plugin
    is the job of :mod:`spectra_io.sniff`.
    """

    container: str | None
    container_match: bool
    magic_hits: int
    magic_bytes: int
    detector_match: bool
    extension_match: bool

    @property
    def has_format_evidence(self) -> bool:
        """True when the plugin found something more specific than a container."""
        return self.magic_hits > 0 or self.detector_match or self.extension_match


def identify_container(head: bytes) -> str | None:
    """Return the container name for the given file head, or None.

    Only signatures at offset 0 are considered: a container signature is a
    property of the envelope, so it has no vendor-specific offset.
    """
    for name, signature in CONTAINER_SIGNATURES.items():
        if head.startswith(signature):
            return name
    return None


def container_matches(container: str | None, head: bytes) -> bool:
    """True when the plugin's container requirement holds.

    A plugin without a container requirement matches any bytes.
    """
    if container is None:
        return True
    return identify_container(head) == container


def signature_offset(entry: bytes | tuple[int, bytes]) -> tuple[int, bytes]:
    """Normalise a magic entry into (offset, signature).

    A plain bytes value is matched at offset 0; a (offset, bytes) tuple lets a
    plugin describe a signature that does not start at the beginning of the file
    (the SPC format, for instance, keeps its version byte at offset 1).
    """
    if isinstance(entry, tuple):
        return int(entry[0]), bytes(entry[1])
    return 0, bytes(entry)


def probe(plugin: FormatPlugin | FormatRejection, head: bytes, suffix: str) -> ProbeResult:
    """Collect the evidence one plugin has for a file head and extension."""
    container = identify_container(head)
    container_ok = plugin.container is None or plugin.container == container

    magic_hits = 0
    magic_bytes = 0
    detector_match = False
    if container_ok:
        for entry in plugin.magic:
            offset, signature = signature_offset(entry)
            if signature and head[offset : offset + len(signature)] == signature:
                magic_hits += 1
                magic_bytes += len(signature)
        if plugin.detector is not None:
            try:
                detector_match = bool(plugin.detector(head, suffix))
            except Exception:
                detector_match = False

    return ProbeResult(
        container=container,
        container_match=container_ok,
        magic_hits=magic_hits,
        magic_bytes=magic_bytes,
        detector_match=detector_match,
        extension_match=bool(suffix) and suffix.lower() in plugin.extensions,
    )
