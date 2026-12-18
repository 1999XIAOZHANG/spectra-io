"""Deterministic Ocean Optics ``.ProcSpec`` fixture generator."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path

SPECTRUM_MEMBER = "ps_synthetic.xml"


def _numbers(values: list[float]) -> str:
    return " ".join(f"{value:.8f}" for value in values)


def build_xml(
    *,
    points: int = 12,
    processor: str = "TransmissionCoreProcessor",
    start: float = 178.65,
    step: float = 12.0,
    with_arrays: bool = True,
) -> str:
    """Build the ``ps_*.xml`` member."""
    wavelengths = [round(start + step * index, 6) for index in range(points)]
    white = [1200.0 + 10.0 * index for index in range(points)]
    dark = [40.0 for _ in range(points)]
    sample = [round(dark[index] + 0.4 * (white[index] - dark[index]), 6) for index in range(points)]
    processed = [
        round(100.0 * (sample[index] - dark[index]) / (white[index] - dark[index]), 6)
        for index in range(points)
    ]
    blocks = ""
    if with_arrays:
        blocks = (
            f"<channelWavelengths>{_numbers(wavelengths)}</channelWavelengths>"
            f"<sourceSpectra><pixelValues>{_numbers(sample)}</pixelValues></sourceSpectra>"
            f"<darkSpectrum><pixelValues>{_numbers(dark)}</pixelValues></darkSpectrum>"
            f"<referenceSpectrum><pixelValues>{_numbers(white)}</pixelValues>"
            "</referenceSpectrum>"
            f"<processedPixels>{_numbers(processed)}</processedPixels>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f"<OceanView><Spectrum>{blocks}"
        f"<acquisition><integrationTime>10</integrationTime>"
        f"<boxcarWidth>2</boxcarWidth><scansToAverage>3</scansToAverage>"
        f"<spectrometerSerialNumber>SYN0001</spectrometerSerialNumber>"
        f"<processor>{processor}</processor></acquisition>"
        "</Spectrum></OceanView>"
    )


def build_procspec(
    *,
    points: int = 12,
    processor: str = "TransmissionCoreProcessor",
    with_signature: bool = True,
    tamper_signature: bool = False,
    with_arrays: bool = True,
) -> bytes:
    """Build a deterministic ``.ProcSpec`` archive."""
    xml = build_xml(points=points, processor=processor, with_arrays=with_arrays)
    xml_bytes = xml.encode("utf-8")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("OOIVersion.txt", "OceanView 2.1.0\n")
        archive.writestr(SPECTRUM_MEMBER, xml_bytes)
        if with_signature:
            digest = hashlib.sha512(xml_bytes).hexdigest()
            if tamper_signature:
                digest = "0" * 128
            signature = (
                "<OOISignatures><Signature>"
                f"<fileName>{SPECTRUM_MEMBER}</fileName>"
                "<hashAlgorithm>SHA-512</hashAlgorithm>"
                f"<hashValue>{digest}</hashValue>"
                "</Signature></OOISignatures>"
            )
            archive.writestr("OOISignatures.xml", signature)
    return buffer.getvalue()


def generate_ocean_optics_procspec(path: Path | str) -> None:
    """Write a deterministic ``.ProcSpec`` fixture."""
    Path(path).write_bytes(build_procspec())
