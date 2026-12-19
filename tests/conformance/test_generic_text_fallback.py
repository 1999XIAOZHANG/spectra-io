"""A plain CSV/TXT must fall back to the generic readers.

Most files a user drags in are ordinary text tables. Many vendor plugins declare
``.csv`` / ``.txt`` and identify their own export with a content detector, so
when none of those detectors fires the extension is the only evidence left. This
module pins the arbitration for that case (v1.5 audit P0-1):

- the file must be claimed by a generic reader, never by a vendor plugin that
  then reports a vendor format error;
- the file must be readable both with and without an explicit ``format=``;
- a real vendor export must still be claimed by its vendor detector, so the
  fallback cannot win by being simply listed first.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest
from fixtures_gen import generate
from spectra_io import default_registry, read_dataset

#: Readers that exist only to accept generic delimited text.
GENERIC_READERS = frozenset({"csv", "spectral-table", "spectral-matrix"})


@dataclass(frozen=True)
class Variant:
    """One common shape of an exported text table."""

    body: str
    #: Expected axis values, or None when the shape has no axis column and the
    #: readers fall back to a point index.
    expected_x: tuple[float, ...] | None
    #: Generic readers that must read this shape when named explicitly. The
    #: delimited reader does not skip ``#`` preambles, the axis-first table
    #: reader does not accept every delimiter, so the shapes differ a little.
    explicit_formats: tuple[str, ...]


VARIANTS: dict[str, Variant] = {
    "plain.csv": Variant(
        "Wavenumber,Absorbance\n4000,0.1\n4001,0.2\n4002,0.3\n",
        (4000.0, 4001.0, 4002.0),
        ("csv", "spectral-table"),
    ),
    "noheader.csv": Variant(
        "400,0.1\n401,0.2\n402,0.3\n",
        None,
        ("csv", "spectral-table"),
    ),
    "semicolon.csv": Variant(
        "Wavenumber;Absorbance\n4000;0.1\n4001;0.2\n4002;0.3\n",
        (4000.0, 4001.0, 4002.0),
        ("csv",),
    ),
    "preamble.csv": Variant(
        "# exported by the instrument\n# 2026-01-01\nWavenumber,Absorbance\n4000,0.1\n4001,0.2\n",
        (4000.0, 4001.0),
        ("spectral-table",),
    ),
    "onecol.csv": Variant(
        "0.1\n0.2\n0.3\n0.4\n",
        None,
        ("csv",),
    ),
    "quoted.csv": Variant(
        '"Wavenumber","Absorbance"\n"4000","0.1"\n"4001","0.2"\n',
        (4000.0, 4001.0),
        ("csv",),
    ),
    "plain.txt": Variant(
        "Wavenumber Absorbance\n4000 0.1\n4001 0.2\n4002 0.3\n",
        (4000.0, 4001.0, 4002.0),
        ("csv", "spectral-table"),
    ),
    "noheader.txt": Variant(
        "400 0.1\n401 0.2\n402 0.3\n",
        None,
        ("csv", "spectral-table"),
    ),
    "table.tsv": Variant(
        "Wavenumber\tAbsorbance\n4000\t0.1\n4001\t0.2\n4002\t0.3\n",
        (4000.0, 4001.0, 4002.0),
        ("csv", "spectral-table"),
    ),
    "report-blank-lines.csv": Variant(
        "\n\nWavenumber,Absorbance\r\n4000,0.1\r\n4001,0.2\r\n\r\n",
        (4000.0, 4001.0),
        ("csv", "spectral-table"),
    ),
}

#: Vendor plugins that share ``.csv`` / ``.txt`` and must keep winning their own
#: exports. Every one of them identifies its export by content.
VENDOR_TEXT_KEYS = (
    "avantes-ascii",
    "felix-f750",
    "foss-winisi-text",
    "horiba-labspec",
    "metrohm-vision",
    "mfr-sun-photometer",
    "microtops-sun-photometer",
    "ocean-optics-text",
    "raman-open-database",
    "scio",
    "shimadzu-uvprobe",
    "siware-api",
    "siware-neospectra",
    "unscrambler",
    "usgs-aref",
    "viavi-micronir-csv",
)


def _write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, newline="")
    return path


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_a_plain_text_table_is_claimed_by_a_generic_reader(tmp_path, name):
    path = _write(tmp_path, name, VARIANTS[name].body)

    plugin = default_registry().detect(path)

    assert plugin.name in GENERIC_READERS, (
        f"{name} was claimed by {plugin.name!r}; a vendor plugin wins only when its "
        "content detector fired"
    )


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_a_plain_text_table_is_readable_without_a_format_hint(tmp_path, name):
    variant = VARIANTS[name]
    path = _write(tmp_path, name, variant.body)

    dataset = read_dataset(path)

    assert dataset.n_points > 0
    assert np.all(np.isfinite(dataset.x.values))
    assert np.all(np.isfinite(dataset.y))
    assert dataset.provenance is not None
    assert dataset.provenance.format_name in GENERIC_READERS
    if variant.expected_x is not None:
        assert np.allclose(dataset.x.values, variant.expected_x)


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_a_plain_text_table_is_readable_with_an_explicit_format(tmp_path, name):
    variant = VARIANTS[name]
    path = _write(tmp_path, name, variant.body)

    for format_key in variant.explicit_formats:
        dataset = read_dataset(path, format=format_key)

        assert dataset.n_points > 0, f"{name} via {format_key}"
        if variant.expected_x is not None:
            assert np.allclose(dataset.x.values, variant.expected_x), f"{name} via {format_key}"


@pytest.mark.parametrize("format_key", VENDOR_TEXT_KEYS)
def test_a_vendor_text_export_is_still_claimed_by_its_vendor(tmp_path, format_key):
    registry = default_registry()
    plugin = registry.get(format_key)
    path = tmp_path / ("sample" + plugin.extensions[0])
    generate(format_key, path)

    assert registry.detect(path).name == format_key


def test_a_unit_labelled_header_is_still_attributed_to_a_generic_reader(tmp_path):
    """The header carries a space ("Wavelength (nm)"), which the delimited
    reader's delimiter sniffing still mis-splits. Detection is the part this
    suite pins: the file must reach a generic reader, not a vendor format.
    Parsing that shape is a reader-side follow-up, not an arbitration problem.
    """
    path = _write(tmp_path, "unit-header.csv", "Wavelength (nm),Intensity (a.u.)\n400,10\n401,20\n")

    plugin = default_registry().detect(path)

    assert plugin.name in GENERIC_READERS
