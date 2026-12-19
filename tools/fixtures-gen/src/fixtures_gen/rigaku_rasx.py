"""Deterministic Rigaku ``.rasx`` fixture generator.

The synthetic archive mirrors the public description of the format rather than
a captured vendor file::

    sample.rasx
    ├── root.xml
    ├── Data0/MesurementConditions0.xml
    ├── Data0/Profile0.txt
    └── Data1/...

``ProfileN.txt`` is tab separated with three columns: scan angle, intensity
and attenuator factor. The intensity is generated independently from the
attenuator, so a test can prove the reader keeps the raw counts.

The ZIP is written with stored (uncompressed) members and a fixed timestamp, so
regenerating it produces identical bytes on every machine.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from .xrd_ascii import angles, counts

#: Fixed timestamp of every ZIP member, so the archive bytes are stable.
ZIP_DATE_TIME = (1980, 1, 1, 0, 0, 0)

#: Member permissions stored in the ZIP external attributes.
ZIP_EXTERNAL_ATTR = 0o644 << 16


def build_root_xml(scans: int = 2) -> str:
    """The ``root.xml`` manifest with one ``DataN`` child per measurement."""
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<RASX>"]
    for index in range(scans):
        lines += [
            f"  <Data{index}>",
            f"    <MeasurementNumber>{index}</MeasurementNumber>",
            "    <MeasurementType>Profile</MeasurementType>",
            f"  </Data{index}>",
        ]
    lines.append("</RASX>")
    return "\n".join(lines) + "\n"


def build_conditions_xml(
    index: int = 0,
    *,
    sample_name: str | None = None,
    target: str = "Cu",
    wavelength: float = 1.5406,
    start: float = 5.0,
    stop: float = 70.0,
    step: float = 0.1,
    speed: float = 10.0,
    divergence: float = 1.0,
    receiving: float = 0.3,
) -> str:
    """One plausible ``MesurementConditionsN.xml`` document."""
    sample = sample_name or f"Synthetic powder {index}"
    position = (start + stop) / 2.0
    return (
        "\n".join(
            [
                '<?xml version="1.0" encoding="utf-8"?>',
                "<MeasurementConditions>",
                "  <Sample>",
                f"    <Name>{escape(sample)}</Name>",
                "  </Sample>",
                "  <ScanInformation>",
                f"    <Start>{start:.3f}</Start>",
                f"    <Stop>{stop:.3f}</Stop>",
                f"    <Step>{step:.3f}</Step>",
                f"    <Speed>{speed:.3f}</Speed>",
                "  </ScanInformation>",
                "  <Axes>",
                f'    <Axis Name="2Theta/Theta" State="Scan" Position="{position:.3f}" '
                f'Unit="deg" Offset="0.000" Resolution="{step:.3f}" />',
                f'    <Axis Name="Theta" State="Fixed" Position="{position / 2.0:.3f}" '
                f'Unit="deg" Offset="0.000" Resolution="{step:.3f}" />',
                "  </Axes>",
                "  <XRay>",
                f"    <Target>{escape(target)}</Target>",
                f'    <Wavelength unit="angstrom">{wavelength:.6f}</Wavelength>',
                '    <Voltage unit="kV">45</Voltage>',
                '    <Current unit="mA">40</Current>',
                "  </XRay>",
                "  <Slits>",
                f'    <Divergence unit="deg">{divergence:.3f}</Divergence>',
                f'    <Receiving unit="mm">{receiving:.3f}</Receiving>',
                "  </Slits>",
                "</MeasurementConditions>",
            ]
        )
        + "\n"
    )


def build_profile(
    axis: list[float],
    values: list[float],
    attenuation: list[float] | None = None,
) -> str:
    """A tab-separated ``ProfileN.txt`` body."""
    factors = attenuation or [1.0] * len(axis)
    lines = [
        f"{angle:.4f}\t{value:.2f}\t{factor:g}"
        for angle, value, factor in zip(axis, values, factors, strict=True)
    ]
    return "\n".join(lines) + "\n"


def _attenuation_values(points: int, factors: tuple[float, ...]) -> list[float]:
    """Repeat the factors evenly across the scan, in order."""
    if not factors:
        factors = (1.0,)
    block = max(1, points // len(factors))
    values: list[float] = []
    for index in range(points):
        values.append(factors[min(index // block, len(factors) - 1)])
    return values


def build_rasx(
    *,
    scans: int = 2,
    points: int = 0,
    encoding: str = "utf-8",
    attenuation: tuple[tuple[float, ...], ...] | None = None,
) -> bytes:
    """A complete synthetic ``.rasx`` archive.

    ``encoding`` applies to ``ProfileN.txt`` only; the XML members stay UTF-8.
    ``attenuation`` gives one factor tuple per scan. By default the first scan
    is unattenuated and the second switches from 1 to 4 halfway through, which
    exercises the "keep the column, do not apply it" rule.
    """
    axis = angles()
    if points:
        axis = axis[:points]
    factors = attenuation or tuple((1.0,) if index == 0 else (1.0, 4.0) for index in range(scans))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        _write_member(archive, "root.xml", build_root_xml(scans).encode("utf-8"))
        for index in range(scans):
            conditions = build_conditions_xml(index)
            _write_member(
                archive,
                f"Data{index}/MesurementConditions{index}.xml",
                conditions.encode("utf-8"),
            )
            values = counts(axis, scale=1.0 + 0.2 * index)
            attenuation_values = _attenuation_values(
                len(axis), factors[index] if index < len(factors) else (1.0,)
            )
            profile = build_profile(axis, values, attenuation_values)
            _write_member(
                archive,
                f"Data{index}/Profile{index}.txt",
                profile.encode(encoding),
            )
    return buffer.getvalue()


def _write_member(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, date_time=ZIP_DATE_TIME)
    info.compress_type = zipfile.ZIP_STORED
    info.external_attr = ZIP_EXTERNAL_ATTR
    info.create_system = 3
    archive.writestr(info, data)


def generate_rigaku_rasx(path: Path | str) -> None:
    """Write the committed synthetic ``.rasx`` fixture."""
    Path(path).write_bytes(build_rasx())
