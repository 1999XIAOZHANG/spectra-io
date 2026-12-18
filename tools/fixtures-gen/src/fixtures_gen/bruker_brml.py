"""Deterministic Bruker BRML fixture generators.

Three sub-forms are produced, mirroring the public Profex/GSAS-II description:

* ``build_brml_zip`` - ZIP with ``Experiment0/RawData*.xml`` members;
* ``build_xml_scan`` - a single XML document with ``Datum`` text rows;
* ``build_xml_binary`` - a single XML document with a base64 binary container.
"""

from __future__ import annotations

import base64
import io
import struct
import zipfile
from pathlib import Path

XML_HEADER = '<?xml version="1.0" encoding="UTF-8"?>\n'
RAWDATA_OPEN = (
    '<RawData TimeStampStarted="2026-01-01T00:00:00" '
    'TimeStampFinished="2026-01-01T00:10:00">\n'
    "  <Identifier><Company>Bruker AXS</Company></Identifier>\n"
    "  <DataRoutes>\n"
)
RAWDATA_CLOSE = "  </DataRoutes>\n</RawData>\n"


def scan_counts(n_points: int = 64) -> list[int]:
    """A deterministic, integer count pattern."""
    return [(index * 37 + 11) % 200 + 10 for index in range(n_points)]


def scan_axis(*, n_points: int = 64, start: float = 10.0, step: float = 0.02) -> list[float]:
    """The 2-theta values that match :func:`scan_counts`."""
    return [start + step * index for index in range(n_points)]


def _datum_rows(
    *,
    n_points: int,
    start: float,
    step: float,
) -> str:
    rows = []
    for x, counts in zip(
        scan_axis(n_points=n_points, start=start, step=step),
        scan_counts(n_points),
        strict=False,
    ):
        # time, temperature, 2-theta, raw counts, normalised counts.
        rows.append(f"      <Datum>1.0,25.0,{x:.6f},{counts},{counts}</Datum>\n")
    return "".join(rows)


def build_xml_scan(
    *,
    n_points: int = 64,
    start: float = 10.0,
    step: float = 0.02,
    routes: int = 1,
) -> str:
    """Build a single XML document with one or more scanning DataRoute blocks."""
    blocks = []
    for route in range(routes):
        route_start = start + route
        route_rows = _datum_rows(n_points=n_points, start=route_start, step=step)
        stop = route_start + step * (n_points - 1)
        blocks.append(
            "    <DataRoute>\n"
            f'      <ScanInformation VisibleName="{route + 1}Theta/Theta" '
            f'MeasurementPoints="{n_points}" TimePerStepEffective="1.0">\n'
            "        <ScaleAxes>\n"
            f'          <ScaleAxisInfo Start="{route_start:.6f}" Stop="{stop:.6f}" '
            f'Increment="{step:.6f}"/>\n'
            "        </ScaleAxes>\n"
            "      </ScanInformation>\n"
            f"{route_rows}"
            "    </DataRoute>\n"
        )
    return XML_HEADER + RAWDATA_OPEN + "".join(blocks) + RAWDATA_CLOSE


def build_xml_noscan(
    *,
    n_points: int = 64,
    start: float = 10.0,
    step: float = 0.02,
) -> str:
    """Build the stationary-detector form: ScaleAxisInfo plus one Datum row."""
    stop = start + step * (n_points - 1)
    counts = ",".join(str(value) for value in scan_counts(n_points))
    datum = f"25.0,0.0,10.0,{counts}"
    route = (
        "    <DataRoute>\n"
        '      <ScanInformation VisibleName="Locked Coupled">\n'
        "        <ScaleAxes>\n"
        f'          <ScaleAxisInfo Start="{start:.6f}" Stop="{stop:.6f}" '
        f'Increment="{step:.6f}"/>\n'
        "        </ScaleAxes>\n"
        "      </ScanInformation>\n"
        f"      <Datum>{datum}</Datum>\n"
        "    </DataRoute>\n"
    )
    return XML_HEADER + RAWDATA_OPEN + route + RAWDATA_CLOSE


def build_xml_binary(
    *,
    n_points: int = 64,
    start: float = 10.0,
    step: float = 0.02,
) -> str:
    """Build a single XML document with a base64 float64 (x, y) container."""
    pairs: list[float] = []
    for x, counts in zip(
        scan_axis(n_points=n_points, start=start, step=step),
        scan_counts(n_points),
        strict=False,
    ):
        pairs.extend((x, float(counts)))
    payload = struct.pack(f"<{len(pairs)}d", *pairs)
    encoded = base64.b64encode(payload).decode("ascii")
    route = (
        "    <DataRoute>\n"
        '      <ScanInformation VisibleName="Binary scan"/>\n'
        f'      <BinaryData encoding="base64" dtype="float64" endian="little" '
        f'columns="2theta,counts">{encoded}</BinaryData>\n'
        "    </DataRoute>\n"
    )
    return XML_HEADER + RAWDATA_OPEN + route + RAWDATA_CLOSE


def build_brml_zip(*, n_scans: int = 2, n_points: int = 64) -> bytes:
    """Build a deterministic BRML ZIP archive."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for scan in range(n_scans):
            info = zipfile.ZipInfo(
                filename=f"Experiment0/RawData{scan}.xml",
                date_time=(1980, 1, 1, 0, 0, 0),
            )
            info.compress_type = zipfile.ZIP_STORED
            xml = build_xml_scan(n_points=n_points, start=10.0 + scan, step=0.02)
            archive.writestr(info, xml.encode("utf-8"))
    return buffer.getvalue()


def generate_bruker_brml(path: Path | str) -> None:
    """Write a deterministic BRML ZIP with two scans."""
    Path(path).write_bytes(build_brml_zip())
