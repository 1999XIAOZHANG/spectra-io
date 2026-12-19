"""Tests for the SPECS SpecsLab 2 XML plugin."""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen.specs_xml import (
    EXCITATION_ENERGY,
    KINETIC_ENERGY,
    SCAN_DELTA,
    build_specs_xml,
    build_specs_xml_legacy,
    counts_per_point,
)
from spectra_io import FormatError
from spectra_io_specs_xml import parse_specs_xml, plugin, read_specs_xml

#: The fixture holds two regions of 16 points, two scans and two detectors.
POINTS = 16
SCANS = 2
CHANNELS = 2


def _dataset():
    return parse_specs_xml(build_specs_xml())


def test_plugin_is_registered_as_an_experimental_vendor_format():
    assert plugin.name == "specs-xml"
    assert plugin.vendor == "SPECS"
    assert plugin.extensions == (".xml",)
    assert plugin.experimental is True
    assert plugin.can_read and not plugin.can_write
    assert plugin.magic == ()


def test_every_region_becomes_one_signal(tmp_path):
    path = tmp_path / "measurement.xml"
    path.write_text(build_specs_xml(), encoding="utf-8")

    dataset = read_specs_xml(path)

    assert len(dataset.signals) == 2
    assert [signal.name for signal in dataset.signals] == ["1 Survey", "2 C 1s"]
    assert dataset.primary.name == "1 Survey"
    assert dataset.metadata["specs.region_count"] == 2
    assert dataset.metadata["specs.region_groups"] == ["PBTTT"]
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "specs-xml"


def test_counts_are_summed_over_scans_and_detector_channels():
    dataset = _dataset()
    expected = counts_per_point(region=0, points=POINTS, scans=SCANS, channels=CHANNELS)

    # The file stores the scan from high to low energy; the reader reverses it.
    assert list(dataset.y) == list(reversed(expected))
    assert dataset.y.dtype == np.float64


def test_the_binding_energy_axis_is_rebuilt_and_ascending():
    dataset = _dataset()
    start = EXCITATION_ENERGY - KINETIC_ENERGY + 1.0
    expected = np.linspace(start - SCAN_DELTA * (POINTS - 1), start, POINTS)

    assert dataset.x.unit == "eV"
    assert dataset.x.label == "binding_energy"
    assert dataset.x.is_increasing()
    assert np.allclose(dataset.x.values, expected)
    assert dataset.metadata["specs.axis_reversed"] is True
    assert dataset.metadata["specs.axis_kind"] == "binding_energy"


def test_region_metadata_carries_the_scan_parameters():
    record = _dataset().metadata["specs.regions"][0]

    assert record["scan_mode"] == "FixedAnalyzerTransmission"
    assert record["excitation_energy"] == pytest.approx(EXCITATION_ENERGY)
    assert record["kinetic_energy"] == pytest.approx(KINETIC_ENERGY)
    assert record["scan_delta"] == pytest.approx(SCAN_DELTA)
    assert record["scans_used"] == SCANS
    assert record["scans_skipped"] == 0
    assert record["detector_channels"] == CHANNELS
    assert record["mcd_head"] == 1
    assert record["mcd_tail"] == 1
    assert record["analysis_method"] == "XPS"
    assert record["analyzer"] == "PHOIBOS HSA3500 100 R6"
    assert record["transmission_points"] == POINTS


def test_the_serializer_and_software_versions_are_read():
    dataset = _dataset()

    assert dataset.metadata["specs.serializer_version"] == "1.6"
    assert dataset.metadata["specs.specslab_version"] == "2.81-r39274"
    assert dataset.provenance.spec_revision == "XMLSerializer2 1.6"


def test_reading_is_deterministic():
    first = _dataset()
    second = _dataset()

    assert np.array_equal(first.x.values, second.x.values)
    assert np.array_equal(first.y, second.y)


@pytest.mark.parametrize(
    "marker",
    [b"<?xml", b"XMLSerializer2", b"specs.de"],
    ids=["declaration", "serializer", "vendor-domain"],
)
def test_the_detector_needs_every_marker(marker):
    head = build_specs_xml().encode("utf-8")[:4096]

    assert plugin.detector(head, ".xml")
    assert not plugin.detector(head.replace(marker, b"removed"), ".xml")


def test_the_detector_ignores_the_extension():
    head = build_specs_xml().encode("utf-8")[:4096]

    assert plugin.detector(head, "")
    assert plugin.detector(head, ".xml")


def test_a_plain_xml_document_is_not_claimed():
    head = b'<?xml version="1.0"?><measurement><value>1</value></measurement>'

    assert not plugin.detector(head, ".xml")


def test_an_fgi_sidecar_is_not_claimed():
    head = b'<?xml version="1.0"?><FGIMeasurement><DataReference path="a.h5"/></FGIMeasurement>'

    assert not plugin.detector(head, ".xml")


def test_the_legacy_region_prefix_encoding_is_supported():
    dataset = parse_specs_xml(build_specs_xml_legacy(points=8))

    assert len(dataset.signals) == 1
    assert dataset.primary.name == "1 Survey"
    assert dataset.metadata["specs.region_groups"] == ["1"]
    assert dataset.x.is_increasing()
    # Counts at 5..12 are stored from high to low energy.
    assert list(dataset.y) == [12.0 - index for index in range(8)]


def test_regions_are_ordered_by_name_not_by_file_order():
    text = build_specs_xml(regions=2).replace("1 Survey", "9 Survey")

    dataset = parse_specs_xml(text)

    assert [signal.name for signal in dataset.signals] == ["2 C 1s", "9 Survey"]


def test_a_malformed_document_raises_format_error():
    with pytest.raises(FormatError, match="cannot parse"):
        parse_specs_xml(b"<?xml version='1.0'?><any><sequence>")


def test_a_document_without_regions_raises_format_error():
    text = (
        '<?xml version="1.0"?>\n'
        "<!-- CORBA XML document created by XMLSerializer2 1.6, IDL:specs.de/x:1.0 -->\n"
        '<any version="1.6"><sequence length="0" type_name="RegionGroupSeq"/></any>'
    )

    with pytest.raises(FormatError, match="no RegionGroup/RegionData"):
        parse_specs_xml(text)


def test_a_region_without_counts_raises_format_error():
    text = (
        '<?xml version="1.0"?>\n'
        "<!-- CORBA XML document created by XMLSerializer2 1.6, IDL:specs.de/x:1.0 -->\n"
        '<any version="1.6"><sequence length="1" type_name="RegionGroupSeq">'
        '<struct type_name="RegionGroup"><string name="name">group</string>'
        '<sequence name="regions" length="1">'
        '<struct type_name="RegionData"><string name="name">empty</string>'
        '<sequence name="cycles" length="0"/>'
        "</struct></sequence></struct></sequence></any>"
    )

    with pytest.raises(FormatError, match="holds no counts"):
        parse_specs_xml(text)


def test_compact_cycles_are_rejected_instead_of_half_read():
    text = (
        '<?xml version="1.0"?>\n'
        "<!-- CORBA XML document created by XMLSerializer2 1.6, IDL:specs.de/x:1.0 -->\n"
        '<any version="1.6"><sequence length="1" type_name="RegionGroupSeq">'
        '<struct type_name="RegionGroup"><string name="name">group</string>'
        '<sequence name="regions" length="1">'
        '<struct type_name="RegionData"><string name="name">packed</string>'
        '<sequence name="cycles" length="0"/>'
        '<sequence name="compact_cycles" length="1"><struct/></sequence>'
        "</struct></sequence></struct></sequence></any>"
    )

    with pytest.raises(FormatError, match="compact cycle"):
        parse_specs_xml(text)


def test_a_count_block_that_does_not_match_the_region_is_rejected():
    text = build_specs_xml().replace(
        '<ulong name="values_per_curve">16</ulong>',
        '<ulong name="values_per_curve">15</ulong>',
        1,
    )

    with pytest.raises(FormatError, match="does not match"):
        parse_specs_xml(text)
