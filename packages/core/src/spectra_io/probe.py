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

import re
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
    extension: str = ""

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


def extension_matches(name: str, extensions: tuple[str, ...]) -> bool:
    """True when the file name ends with one of the declared extensions.

    The whole name is matched, never just the last suffix, so a compound
    extension such as ``.asm.json`` is reachable: ``Path("x.asm.json").suffix``
    is ``.json``, which would make that declaration dead. Matching the name is
    also what the writer side (:func:`spectra_io.api._plugin_for_output`) has
    always done, so detection and output selection agree.

    Extensions are compared case-insensitively on the name but not rewritten, so
    an uppercase declaration (``.ASD``) keeps its documented behaviour: it does
    not match a lowercase file name.
    """
    if not name:
        return False
    lowered = name.lower()
    return any(extension and lowered.endswith(extension) for extension in extensions)


def matching_extension(name: str, extensions: tuple[str, ...]) -> str:
    """Return the longest declared extension the file name ends with, or ``""``.

    The longest match describes the most specific claim: on ``x.asm.json`` the
    ``.asm.json`` declaration must beat a plain ``.json`` declaration, exactly
    like the writer side picks the longest extension.
    """
    if not name:
        return ""
    lowered = name.lower()
    matches = [extension for extension in extensions if extension and lowered.endswith(extension)]
    return max(matches, key=len, default="")


#: A suffix made only of digits, for example ``.0`` or ``.12``.
SEQUENCE_EXTENSION_PATTERN = re.compile(r"^\.[0-9]+$")


def is_sequence_extension(extension: str) -> bool:
    """True for a pure numeric suffix such as ``.0``.

    Bruker OPUS numbers its acquisition blocks ``.0`` ... ``.9``. That number
    says where a block sits in a series, not which format the file is: any
    numbered dump is called ``data.0``. Such a suffix is therefore not format
    evidence and must not let a plugin claim a file on its own.
    """
    return bool(extension) and SEQUENCE_EXTENSION_PATTERN.match(extension) is not None


def probe(
    plugin: FormatPlugin | FormatRejection,
    head: bytes,
    suffix: str,
    name: str = "",
) -> ProbeResult:
    """Collect the evidence one plugin has for a file head and extension.

    ``suffix`` is the last suffix (``Path.suffix``) and is what content
    detectors receive. ``name`` is the whole file name; when it is given, the
    extension claim is matched against the whole name so compound extensions
    work. Callers that only have a suffix keep the old single-suffix behaviour.
    """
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

    extension = matching_extension(name or suffix, plugin.extensions)
    return ProbeResult(
        container=container,
        container_match=container_ok,
        magic_hits=magic_hits,
        magic_bytes=magic_bytes,
        detector_match=detector_match,
        extension_match=bool(extension),
        extension=extension,
    )
