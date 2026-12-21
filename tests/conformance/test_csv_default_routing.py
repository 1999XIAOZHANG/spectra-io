"""Default routing of plain ``.csv`` files.

``spectral-table`` and ``csv`` both claim ``.csv``. The axis-first detector wins
when the first column is an axis, and the delimited-table reader wins otherwise.
Both readers share the same lexer (:mod:`spectra_io.table`), so quoting,
thousands separators and column widths behave the same whichever one claims the
file. These cases pin the routing and the numbers, not just the parser.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io import FormatError, read_dataset

CASES = [
    pytest.param(
        'x,y\n1,"1,234.5"\n',
        "spectral-table",
        1,
        [1234.5],
        None,
        id="quoted-thousands-under-an-axis-header",
    ),
    pytest.param(
        "index,count,flag\n123,456,7\n",
        "csv",
        None,
        None,
        "ambiguous thousands separator",
        id="unquoted-thousands-with-a-third-column-are-rejected",
    ),
    pytest.param(
        "index,count\n1,234\n",
        "csv",
        2,
        [1.0, 234.0],
        None,
        id="two-column-integer-row-stays-two-columns",
    ),
]


@pytest.mark.parametrize(("text", "format_name", "n_series", "series", "error"), CASES)
def test_default_routing(
    tmp_path: Path,
    text: str,
    format_name: str,
    n_series: int | None,
    series: list[float] | None,
    error: str | None,
) -> None:
    path = tmp_path / "sample.csv"
    path.write_text(text, encoding="utf-8")

    if error is not None:
        with pytest.raises(FormatError, match=error):
            read_dataset(path)
        return

    dataset = read_dataset(path)

    assert dataset.provenance is not None
    assert dataset.provenance.format_name == format_name
    assert dataset.n_series == n_series
    assert dataset.n_points == 1
    if format_name == "csv":
        assert dataset.y.tolist()[0] == pytest.approx(series)
    else:
        assert dataset.y.tolist() == pytest.approx(series)
