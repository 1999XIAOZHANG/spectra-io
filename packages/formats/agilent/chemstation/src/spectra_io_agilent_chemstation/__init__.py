"""Agilent ChemStation / OpenLab ``.ch`` / ``.uv`` / ``.D`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, DirectoryFacts, FormatPlugin

from .constants import (
    DETECTOR_CH_OFFSETS,
    DETECTOR_MIN_BYTES,
    DETECTOR_UV_OFFSETS,
    EXTENSIONS,
    OFFSET_TYPE_NAME,
    OFFSET_TYPE_NUMBER,
    SUPPORTED_TYPES,
    TYPE_NAMES,
    UV_TYPES,
)
from .header import read_string
from .reader import read_agilent_chemstation


def detect_chemstation_file(head: bytes, suffix: str) -> bool:
    """Claim a file by content: type code, type name and one vendor field.

    ``head`` is at most the core probe window (``HEAD_BYTES``, 64 KiB since
    1.5.0). Only fixed offsets below ``0x1800`` take part; the header-size and
    scaling checks belong to the reader, which can stat the whole file. The
    type code plus type name identify the family, and the vendor string keeps
    random bytes from matching.
    """
    if len(head) < DETECTOR_MIN_BYTES:
        return False
    suffix = suffix.lower()
    type_no = read_string(head, OFFSET_TYPE_NUMBER)
    if type_no not in SUPPORTED_TYPES:
        return False
    if read_string(head, OFFSET_TYPE_NAME) not in TYPE_NAMES:
        return False
    if suffix == ".uv" and type_no not in UV_TYPES:
        return False
    if suffix == ".ch" and type_no in UV_TYPES:
        return False
    offsets = DETECTOR_UV_OFFSETS if suffix == ".uv" else DETECTOR_CH_OFFSETS
    return any(read_string(head, offset) for offset in offsets)


def detect_chemstation_directory(facts: DirectoryFacts) -> bool:
    """Claim a ``.D`` directory that contains at least one channel file.

    The suffix is required, so a renamed directory is not guessed. A Bruker
    TopSpin or Varian ``.d`` directory is always left to its own plugin, even
    when a stray ``.ch`` sits next to ``acqus`` / ``procpar``; the NMR layout
    wins over a chromatography channel.
    """
    if facts.suffix.lower() != ".d":
        return False
    names = {name.lower() for name in facts.names}
    if "acqus" in names or "procpar" in names:
        return False
    return any(name.endswith((".ch", ".uv")) for name in names)


plugin = FormatPlugin(
    name="agilent-chemstation",
    vendor="Agilent",
    extensions=EXTENSIONS,
    detector=detect_chemstation_file,
    reader=read_agilent_chemstation,
    writer=None,
    description=(
        "Agilent ChemStation/OpenLab .ch chromatograms, .uv DAD spectra and .D directories"
    ),
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
    supports_files=True,
    supports_directories=True,
    directory_detector=detect_chemstation_directory,
)

__all__ = [
    "detect_chemstation_directory",
    "detect_chemstation_file",
    "plugin",
    "read_agilent_chemstation",
]
