"""Deterministic SpecsLab 2 XML fixture generator.

The document mimics what SpecsLab 2 writes through its CORBA XML serializer:
a leading comment that names ``XMLSerializer2`` and the SpecsLab version, a
``RegionGroup`` struct that holds one or more ``RegionData`` records, and the
counts of every scan stored as an interleaved per-detector block.
"""

from __future__ import annotations

from pathlib import Path

#: Number of points per region in the committed fixture.
DEFAULT_POINTS = 16

#: Serializer and software versions written into the fixture comment.
SERIALIZER_VERSION = "1.6"
SPECSLAB_VERSION = "2.81-r39274"

#: Region labels of the committed fixture, in document order.
REGION_NAMES = ("1 Survey", "2 C 1s")

#: Excitation energy of every region in the fixture, in eV.
EXCITATION_ENERGY = 1253.6

#: Start kinetic energy of the first region; every further region is 400 eV up.
KINETIC_ENERGY = 553.6

#: Energy step of every region, in eV.
SCAN_DELTA = 0.5

#: Padding values a detector block may carry in front of and behind its points.
MCD_HEAD = 1
MCD_TAIL = 1


def counts_per_point(*, region: int, points: int, scans: int, channels: int) -> list[int]:
    """The counts a reader must report after summing scans and channels.

    ``region`` is zero-based. Every scan contributes
    ``10 + region + scan + channel + point % 5`` counts on a point.
    """
    totals = []
    for point in range(points):
        total = 0
        for scan in range(scans):
            for channel in range(channels):
                total += 10 + region + scan + channel + point % 5
        totals.append(total)
    return totals


def raw_counts(
    *,
    region: int,
    points: int,
    scans: int,
    channels: int,
    head: int = MCD_HEAD,
    tail: int = MCD_TAIL,
) -> list[list[int]]:
    """The raw count stream of every scan, channel-interleaved, padding included.

    A multi-channel detector writes one value per channel for every sample, so
    the block of one channel is reached with a stride equal to the channel
    count; the head and tail padding samples are interleaved the same way.
    """
    streams = []
    for scan in range(scans):
        stream = []
        for sample in range(points + head + tail):
            for channel in range(channels):
                if head <= sample < head + points:
                    value = 10 + region + scan + channel + (sample - head) % 5
                else:
                    value = 0
                stream.append(value)
        streams.append(stream)
    return streams


def build_specs_xml(
    *,
    group: str = "PBTTT",
    points: int = DEFAULT_POINTS,
    regions: int = 2,
    scans: int = 2,
    channels: int = 2,
    head: int = MCD_HEAD,
    tail: int = MCD_TAIL,
) -> str:
    """Build a SpecsLab 2 XML document with the regular (typed) structure."""
    lines = [
        '<?xml version="1.0"?>',
        "<!-- CORBA XML document created by XMLSerializer2 "
        f"{SERIALIZER_VERSION} at 2026-01-01 00:00:00 UTC, from SL {SPECSLAB_VERSION} "
        "built 2026-01-01 00:00:00 UTC -->",
        "<!DOCTYPE any [",
        "<!ELEMENT any (any|sequence|struct|string|enum|boolean|ulong|double)?>",
        "<!ELEMENT sequence ((any|struct|string|double|ulong)+)?>",
        "<!ELEMENT struct (string|enum|boolean|ulong|double|any|sequence|struct)*>",
        "<!ELEMENT string (#PCDATA)>",
        "<!ELEMENT enum (#PCDATA)>",
        "<!ELEMENT boolean (#PCDATA)>",
        "<!ELEMENT ulong (#PCDATA)>",
        "<!ELEMENT double (#PCDATA)>",
        "]>",
        '<any version="1.6">',
        '  <sequence length="1" type_id="IDL:specs.de/Serializer/RegionGroupSeq:1.0" '
        'type_name="RegionGroupSeq">',
        '    <struct type_id="IDL:specs.de/Serializer/RegionGroup:1.0" type_name="RegionGroup">',
        f'      <string name="name">{group}</string>',
        f'      <sequence name="regions" length="{regions}" '
        'type_id="IDL:specs.de/Serializer/RegionDataSeq:1.0" type_name="RegionDataSeq">',
    ]
    for index in range(regions):
        lines.extend(
            _region_block(
                index=index,
                label=REGION_NAMES[index % len(REGION_NAMES)],
                points=points,
                scans=scans,
                channels=channels,
                head=head,
                tail=tail,
                typed=True,
            )
        )
    lines.extend(
        [
            "      </sequence>",
            "    </struct>",
            "  </sequence>",
            "</any>",
        ]
    )
    return "\n".join(lines) + "\n"


def build_specs_xml_legacy(*, points: int = 8, group: str = "RegionGroup_1") -> str:
    """Build a document that uses the older ``RegionGroup_*`` name encoding.

    Some SpecsLab variants do not write ``type_name`` on the group and region
    structs; the identity then lives in the ``name`` field as a prefix.
    """
    label = "1 Survey"
    lines = [
        '<?xml version="1.0"?>',
        "<!-- CORBA XML document created by XMLSerializer2 "
        f"{SERIALIZER_VERSION} at 2026-01-01 00:00:00 UTC, from SL {SPECSLAB_VERSION} "
        "built 2026-01-01 00:00:00 UTC -->",
        '<any version="1.0">',
        '  <sequence length="1" type_id="IDL:specs.de/Serializer/RegionGroupSeq:1.0">',
        "    <struct>",
        f'      <string name="name">{group}</string>',
        '      <sequence name="regions" length="1">',
        "        <struct>",
        f'          <string name="name">RegionData_{label}</string>',
        '          <struct name="region" type_id="IDL:specs.de/SurfaceAnalysis/RegionDef:1.0">',
        '            <ulong name="curves_per_scan">1</ulong>',
        f'            <ulong name="values_per_curve">{points}</ulong>',
        '            <double name="scan_delta">1</double>',
        f'            <double name="excitation_energy">{EXCITATION_ENERGY}</double>',
        f'            <double name="kinetic_energy">{KINETIC_ENERGY}</double>',
        "          </struct>",
        '          <sequence name="cycles" length="1">',
        "            <struct>",
        '              <sequence name="scans" length="1">',
        "                <struct>",
        f'                  <sequence name="counts" length="{points}">',
        "                    <double>"
        + " ".join(str(5 + point) for point in range(points))
        + "</double>",
        "                  </sequence>",
        "                </struct>",
        "              </sequence>",
        "            </struct>",
        "          </sequence>",
        "        </struct>",
        "      </sequence>",
        "    </struct>",
        "  </sequence>",
        "</any>",
    ]
    return "\n".join(lines) + "\n"


def _region_block(
    *,
    index: int,
    label: str,
    points: int,
    scans: int,
    channels: int,
    head: int,
    tail: int,
    typed: bool,
) -> list[str]:
    """One ``RegionData`` struct, indented for the document body."""
    kinetic = KINETIC_ENERGY + 400.0 * index
    attributes = (
        ' type_id="IDL:specs.de/Serializer/RegionData:1.0" type_name="RegionData"' if typed else ""
    )
    counts_length = channels * (points + head + tail)
    lines = [
        f"        <struct{attributes}>",
        f'          <string name="name">{label}</string>',
        '          <struct name="region" '
        'type_id="IDL:specs.de/SurfaceAnalysis/RegionDef:1.0" type_name="RegionDef">',
        '            <string name="analysis_method">XPS</string>',
        '            <string name="analyzer_lens">MediumMagnification:1.5kV</string>',
        '            <struct name="scan_mode" '
        'type_id="IDL:specs.de/SurfaceAnalysis/ScanMode:1.0" type_name="ScanMode">',
        '              <string name="name">FixedAnalyzerTransmission</string>',
        '              <ulong name="flags" '
        'type_id="IDL:specs.de/SurfaceAnalysis/ScanModeFlags:1.0" '
        'type_name="ScanModeFlags">2</ulong>',
        "            </struct>",
        f'            <ulong name="num_scans">{scans}</ulong>',
        '            <ulong name="curves_per_scan">1</ulong>',
        f'            <ulong name="values_per_curve">{points}</ulong>',
        '            <double name="dwell_time">0.1</double>',
        f'            <double name="scan_delta">{SCAN_DELTA}</double>',
        f'            <double name="excitation_energy">{EXCITATION_ENERGY}</double>',
        f'            <double name="kinetic_energy">{kinetic}</double>',
        '            <double name="kinetic_energy_base">0</double>',
        '            <double name="pass_energy">50</double>',
        '            <double name="effective_workfunction">4.37</double>',
        '            <boolean name="intensity_scaling">0</boolean>',
        "          </struct>",
        f'          <ulong name="mcd_head">{head}</ulong>',
        f'          <ulong name="mcd_tail">{tail}</ulong>',
        '          <struct name="analyzer_info" '
        'type_id="IDL:specs.de/SurfaceAnalysis/AnalyzerInfo:1.0" type_name="AnalyzerInfo">',
        '            <string name="name">PHOIBOS HSA3500 100 R6</string>',
        f'            <sequence name="detectors" length="{channels}" '
        'type_id="IDL:specs.de/SurfaceAnalysis/DetectorSeq:1.0" type_name="DetectorSeq">',
    ]
    for channel in range(channels):
        position = -8.0 + 8.0 * channel
        lines.extend(
            [
                "              <struct "
                'type_id="IDL:specs.de/SurfaceAnalysis/Detector:1.0" '
                'type_name="Detector">',
                f'                <double name="position">{position}</double>',
                f'                <double name="shift">{0.01 * channel}</double>',
                '                <double name="gain">1</double>',
                "              </struct>",
            ]
        )
    lines.extend(
        [
            "            </sequence>",
            "          </struct>",
            '          <struct name="source_info" '
            'type_id="IDL:specs.de/SurfaceAnalysis/SourceInfo:1.0" type_name="SourceInfo">',
            '            <string name="name">XRayDummy</string>',
            '            <sequence name="excitations" length="1" '
            'type_id="IDL:specs.de/SurfaceAnalysis/ExcitationSeq:1.0" '
            'type_name="ExcitationSeq">',
            "              <struct "
            'type_id="IDL:specs.de/SurfaceAnalysis/Excitation:1.0" '
            'type_name="Excitation">',
            f'                <double name="energy">{EXCITATION_ENERGY}</double>',
            '                <double name="lorentz_width">0.7</double>',
            "              </struct>",
            "            </sequence>",
            "          </struct>",
            '          <sequence name="cycles" length="1" '
            'type_id="IDL:specs.de/Serializer/CycleSeq:1.0" type_name="CycleSeq">',
            '            <struct type_id="IDL:specs.de/Serializer/Cycle:1.0" type_name="Cycle">',
            '              <ulong name="time">1700000000</ulong>',
            f'              <sequence name="scans" length="{scans}" '
            'type_id="IDL:specs.de/Serializer/ScanSeq:1.0" type_name="ScanSeq">',
        ]
    )
    streams = raw_counts(
        region=index,
        points=points,
        scans=scans,
        channels=channels,
        head=head,
        tail=tail,
    )
    for stream in streams:
        lines.extend(
            [
                "                <struct "
                'type_id="IDL:specs.de/Serializer/ScanData:1.0" '
                'type_name="ScanData">',
                f'                  <sequence name="counts" length="{counts_length}" '
                'type_id="IDL:specs.de/SurfaceAnalysis/CountsSeq:1.0" '
                'type_name="CountsSeq">',
            ]
        )
        for value in stream:
            lines.append(
                "                    <ulong "
                'type_id="IDL:specs.de/SurfaceAnalysis/Counts:1.0" '
                f'type_name="Counts">{value}</ulong>'
            )
        lines.extend(
            [
                "                  </sequence>",
                "                </struct>",
            ]
        )
    lines.extend(
        [
            "              </sequence>",
            "            </struct>",
            "          </sequence>",
            f'          <sequence name="transmission" length="{points}" '
            'type_id="IDL:specs.de/SurfaceAnalysis/DoubleSeq:1.0" type_name="DoubleSeq">',
            "            <double>"
            + " ".join(f"{1.0 + 0.01 * point:.2f}" for point in range(points))
            + "</double>",
            "          </sequence>",
            "        </struct>",
        ]
    )
    return lines


def generate_specs_xml(path: Path | str) -> None:
    """Write a deterministic SpecsLab 2 XML fixture."""
    Path(path).write_text(build_specs_xml(), encoding="utf-8", newline="\n")
