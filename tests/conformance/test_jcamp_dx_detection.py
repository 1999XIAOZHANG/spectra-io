"""Content detection for JCAMP-DX, and the arbitration it wins.

A JCAMP-DX file says what it is in its first records, so the detector must claim
it by content even when the extension is missing and even when the file is long
enough for the generic table readers to like it.
"""

from __future__ import annotations

import pytest
from fixtures_gen.jcamp_dx import generate_jcamp_dx
from spectra_io import PRIORITY_FORMAT_MAGIC, Registry
from spectra_io_jcamp_dx import detect, plugin


@pytest.mark.parametrize(
    "head",
    [
        b"##TITLE=scan\n##JCAMPDX=4.24\n##XYDATA=XY\n",
        b"##JCAMP-DX= 6.0         $$ Bruker NMR JCAMP-DX V2.0\n##DATA CLASS= NTUPLES\n",
        b"\r\n  ##title= lower case\r\n##DATA TYPE= NMR SPECTRUM\r\n",
        b"##TITLE = blanks before the equals sign\n##DATATYPE=INFRARED SPECTRUM\n",
    ],
    ids=["title", "jcamp-dx", "lower-case", "blank-before-equals"],
)
def test_a_jcamp_header_is_recognised_by_content(head):
    assert detect(head)


@pytest.mark.parametrize(
    "head",
    [
        b"x,y\n1,2\n",
        b"index\tcount\n1\t2\n",
        b"## XPS export\n## TITLE = not a record\n",
        b"wavelength;absorbance\n400;0.1\n",
        b"",
    ],
    ids=["csv", "tsv", "markdown-heading", "semicolon", "empty"],
)
def test_plain_tables_are_not_claimed(head):
    assert not detect(head)


def test_a_jcamp_file_without_the_extension_is_claimed(tmp_path):
    path = tmp_path / "renamed.bin"
    generate_jcamp_dx(path)

    registry = Registry([plugin])

    assert registry.detect(path).name == "jcamp-dx"


def test_the_long_table_with_a_jcamp_head_is_not_stolen_by_a_table_reader(tmp_path):
    """Both detectors fire; the format magic priority settles the tie."""
    from spectra_io_spectral_matrix import plugin as matrix_plugin

    row = ",".join(str(400 + index) for index in range(20))
    path = tmp_path / "sample.dx"
    path.write_text(
        "##TITLE=synthetic wide table\n##JCAMPDX=4.24\n" + row + "\n",
        encoding="utf-8",
    )
    head = path.read_bytes()[:65536]

    assert plugin.detector(head, ".dx")
    assert matrix_plugin.detector(head, ".dx")
    assert plugin.priority == PRIORITY_FORMAT_MAGIC
    assert matrix_plugin.priority > plugin.priority
    assert Registry([matrix_plugin, plugin]).detect(path).name == "jcamp-dx"
