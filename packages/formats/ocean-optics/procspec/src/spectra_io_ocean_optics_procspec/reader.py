"""Read Ocean Optics / OceanView ``.ProcSpec`` archives.

The archive is a ZIP container with one ``ps_<name>.xml`` member holding the
spectral arrays (``channelWavelengths``, ``sourceSpectra``, ``darkSpectrum``,
``referenceSpectrum`` and ``processedPixels``), a ``OOIVersion.txt`` member and
an optional ``OOISignatures.xml`` member with a SHA-512 digest of the XML.
"""

from __future__ import annotations

import hashlib
import io
import re
import xml.etree.ElementTree as ElementTree
import zipfile
import zlib
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_BACKGROUND,
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    EXTENSIONS,
    METADATA_TAGS,
    PARENT_DARK,
    PARENT_REFERENCE,
    PARENT_SAMPLE,
    PROCESSED_HINTS,
    PROCESSED_UNITS,
    SIGNATURE_ALGORITHMS,
    SIGNATURE_MEMBER,
    SPECTRUM_MEMBER_PREFIX,
    SPECTRUM_MEMBER_SUFFIX,
    TAG_PIXEL_VALUES,
    TAG_PROCESSED,
    TAG_WAVELENGTHS,
    VERSION_MEMBER,
    ZIP_EMPTY_HEADER,
    ZIP_LOCAL_HEADER,
)

#: What a damaged ZIP container can raise while the archive is being read.
ZIP_ERRORS = (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError)


def read_procspec(path: Path | str) -> Dataset:
    """Read an OceanView ``.ProcSpec`` archive into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            member = _spectrum_member(names)
            xml_bytes = archive.read(member)
            signature_status = _signature_status(archive, names, member, xml_bytes)
            version = _version_text(archive, names)
    except ZIP_ERRORS as exc:
        raise FormatError(
            f"the .ProcSpec archive cannot be decompressed: {exc}",
            format_name="ocean-optics-procspec",
        ) from exc

    arrays, metadata = _parse_xml(xml_bytes)
    wavelengths = arrays.get("wavelengths")
    if wavelengths is None or wavelengths.size == 0:
        raise FormatError(
            "the .ProcSpec XML holds no channelWavelengths array",
            format_name="ocean-optics-procspec",
        )

    processed_name, processed_type = _processed_kind(xml_bytes)
    signals: list[Signal] = []
    primary_values = None
    primary_name = processed_name
    if arrays.get("processed") is not None:
        primary_values = arrays["processed"]
    elif arrays.get("sample") is not None:
        primary_values = arrays["sample"]
        primary_name = "sample"
    if primary_values is None:
        raise FormatError(
            "the .ProcSpec XML holds no spectral array",
            format_name="ocean-optics-procspec",
        )

    axis = wavelengths
    count = axis.size
    signals.append(
        Signal(
            values=_fit(primary_values, count, "processed"),
            dims=("x",),
            coords={"x": Axis(axis, unit="nm", label="wavelength")},
            role=ROLE_SAMPLE,
            name=primary_name,
        )
    )
    for key, name, role in (
        ("sample", "sample", ROLE_SAMPLE),
        ("white", "white_reference", ROLE_REFERENCE),
        ("dark", "dark_reference", ROLE_BACKGROUND),
    ):
        values = arrays.get(key)
        if values is None:
            continue
        signals.append(
            Signal(
                values=_fit(values, count, key),
                dims=("x",),
                coords={"x": Axis(axis, unit="nm", label="wavelength")},
                role=role,
                name=name,
            )
        )

    if axis.size > 1 and axis[0] > axis[-1]:
        axis = axis[::-1].copy()
        signals = [_flipped(signal, axis) for signal in signals]
        metadata["ocean_optics.x_reversed"] = True

    metadata["ocean_optics.signature_status"] = signature_status
    metadata["ocean_optics.processed_signal"] = processed_name
    metadata["ocean_optics.processed_type"] = processed_type or "unknown"
    metadata["ocean_optics.archive_member"] = member
    metadata["ocean_optics.zip_members"] = names
    if version:
        metadata["ocean_optics.version_text"] = version
    metadata["x.unit"] = "nm"
    unit = PROCESSED_UNITS.get(processed_type or "")
    if unit and processed_name == primary_name:
        metadata["y.unit"] = unit

    return Dataset.from_signals(
        signals,
        metadata=metadata,
        provenance=Provenance(
            format_name="ocean-optics-procspec",
            producer="Ocean Optics OceanView",
            source_path=str(path),
            notes=("OceanView .ProcSpec ZIP archive", f"signature:{signature_status}"),
        ),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is an OceanView ``.ProcSpec`` archive.

    The ZIP signature is a container fact, so it is combined with the member
    names OceanView writes instead of being declared as a format magic.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    if not (head.startswith(ZIP_LOCAL_HEADER) or head.startswith(ZIP_EMPTY_HEADER)):
        return False
    if VERSION_MEMBER.encode("ascii") in head:
        return True
    return SPECTRUM_MEMBER_PREFIX.encode("ascii") in head and b".xml" in head


def _spectrum_member(names: list[str]) -> str:
    """The ``ps_*.xml`` member that holds the spectral arrays."""
    for name in names:
        leaf = name.rsplit("/", 1)[-1]
        if leaf.startswith(SPECTRUM_MEMBER_PREFIX) and leaf.endswith(SPECTRUM_MEMBER_SUFFIX):
            return name
    raise FormatError(
        "the .ProcSpec archive holds no ps_*.xml member",
        format_name="ocean-optics-procspec",
    )


def _parse_xml(xml_bytes: bytes) -> tuple[dict[str, np.ndarray], Metadata]:
    """Collect the spectral arrays and a few acquisition fields."""
    try:
        root = ElementTree.fromstring(xml_bytes)
    except ElementTree.ParseError as exc:
        raise FormatError(
            f"the .ProcSpec XML cannot be parsed: {exc}",
            format_name="ocean-optics-procspec",
        ) from exc

    arrays: dict[str, np.ndarray] = {}
    metadata = Metadata()
    _walk(root, (), arrays, metadata)
    return arrays, metadata


def _walk(
    element: ElementTree.Element,
    ancestors: tuple[str, ...],
    arrays: dict[str, np.ndarray],
    metadata: Metadata,
) -> None:
    tag = _local(element.tag)
    if tag == TAG_WAVELENGTHS:
        arrays["wavelengths"] = _numbers(element.text)
    elif tag == TAG_PROCESSED:
        arrays["processed"] = _numbers(element.text)
    elif tag == TAG_PIXEL_VALUES:
        if PARENT_DARK in ancestors:
            arrays["dark"] = _numbers(element.text)
        elif PARENT_REFERENCE in ancestors:
            arrays["white"] = _numbers(element.text)
        elif PARENT_SAMPLE in ancestors:
            arrays["sample"] = _numbers(element.text)
    elif tag in METADATA_TAGS:
        text = (element.text or "").strip()
        if text:
            metadata[f"ocean_optics.{_snake(tag)}"] = text
    for child in element:
        _walk(child, (*ancestors, tag), arrays, metadata)


def _signature_status(
    archive: zipfile.ZipFile, names: list[str], member: str, xml_bytes: bytes
) -> str:
    """Verify the optional SHA-512 signature member."""
    if SIGNATURE_MEMBER not in names:
        return "missing"
    text = archive.read(SIGNATURE_MEMBER).decode("utf-8", errors="replace")
    file_name = _tag_text(text, "fileName")
    algorithm = _tag_text(text, "hashAlgorithm")
    value = _tag_text(text, "hashValue")
    if not value:
        return "missing_hash"
    if algorithm and algorithm.strip().lower() not in SIGNATURE_ALGORITHMS:
        return "unsupported_algorithm"
    if file_name and file_name.strip() != member.rsplit("/", 1)[-1]:
        return "file_mismatch"
    digest = hashlib.sha512(xml_bytes).hexdigest()
    return "valid" if digest == value.strip().lower() else "mismatch"


def _version_text(archive: zipfile.ZipFile, names: list[str]) -> str | None:
    if VERSION_MEMBER not in names:
        return None
    return archive.read(VERSION_MEMBER).decode("utf-8", errors="replace").strip()


def _processed_kind(xml_bytes: bytes) -> tuple[str, str | None]:
    """Name and type the processed array from the XML core processor hints."""
    lowered = xml_bytes.decode("utf-8", errors="replace").lower()
    for hint, name in PROCESSED_HINTS:
        if hint in lowered:
            return name, name
    return "processed", None


def _numbers(text: str | None) -> np.ndarray:
    """Parse a whitespace separated numeric array."""
    if not text:
        return np.zeros(0, dtype=np.float64)
    tokens = text.replace(",", " ").split()
    values = []
    for token in tokens:
        try:
            values.append(float(token))
        except ValueError:
            continue
    return np.asarray(values, dtype=np.float64)


def _fit(values: np.ndarray, count: int, label: str) -> np.ndarray:
    """Keep an array aligned with the wavelength axis."""
    if values.size == count:
        return values
    if values.size > count:
        return values[:count]
    raise FormatError(
        f"the {label} array holds {values.size} values but the axis holds {count}",
        format_name="ocean-optics-procspec",
    )


def _flipped(signal: Signal, axis: np.ndarray) -> Signal:
    return Signal(
        values=signal.values[::-1].copy(),
        dims=signal.dims,
        coords={"x": Axis(axis, unit=signal.x.unit, label=signal.x.label)},
        role=signal.role,
        name=signal.name,
        axis_dim=signal.axis_dim,
    )


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _snake(tag: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", tag).lower()


def _tag_text(text: str, tag: str) -> str | None:
    match = re.search(rf"<{tag}>\s*([^<]*?)\s*</{tag}>", text)
    return match.group(1) if match else None


__all__ = ["detect", "read_procspec"]
