"""L2 acceptance: real corpus files must reproduce the recorded values.

Each ``PROVENANCE.json`` record that carries ``format`` and ``expect`` is a
contract: the named plugin reads the file and the key fields match the numbers
recorded when the sample was added. ``expect_error`` records document a real
file the reader deliberately (or currently) rejects.

The reader is called directly, not through :func:`spectra_io.read_dataset`.
Routing is a separate concern covered by ``test_corpus_routing.py``; when a real
file sniffs into the wrong plugin, that is a detector gap, not a reader failure,
and the two must be tracked apart.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from spectra_io import default_registry
from spectra_io.errors import FormatError, MissingDependencyError

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "tests" / "corpus" / "public"
EXTERNAL = ROOT / "tests" / "corpus" / "external"

TOLERANCE = 1e-9


def _records() -> list[dict]:
    data = json.loads((PUBLIC / "PROVENANCE.json").read_text(encoding="utf-8"))
    return [record for record in data["files"] if "expect" in record or "expect_error" in record]


def _read(record: dict):
    plugin = default_registry().get(record["format"])
    if plugin.reader is None:
        pytest.fail(f"{record['format']} has no reader")
    target = PUBLIC / record.get("dataset", record["path"])
    return plugin.reader(target)


def _close(actual: float, expected: float) -> bool:
    return math.isclose(float(actual), float(expected), rel_tol=TOLERANCE, abs_tol=TOLERANCE)


@pytest.mark.parametrize("record", _records(), ids=lambda record: record["path"])
def test_real_sample_matches_recorded_values(record: dict) -> None:
    if "expect_error" in record:
        pytest.skip("negative record; covered by test_real_sample_error_is_recorded")

    expected = record["expect"]
    try:
        dataset = _read(record)
    except MissingDependencyError as exc:
        pytest.skip(str(exc))

    assert len(dataset.signals) == expected["n_signals"], "signal count drifted"

    signal = dataset.signals[0]
    if "dims" in expected:
        assert list(signal.dims) == expected["dims"], "signal shape drifted"
    if "points" in expected:
        assert signal.n_points == expected["points"], "point count drifted"
    if "n_series" in expected:
        assert signal.n_series == expected["n_series"], "series count drifted"
    if "axis_unit" in expected:
        assert signal.x.unit == expected["axis_unit"], "axis unit drifted"
    if "axis_first" in expected:
        assert _close(signal.x.values[0], expected["axis_first"]), "axis start drifted"
    if "axis_last" in expected:
        assert _close(signal.x.values[-1], expected["axis_last"]), "axis end drifted"
    if "y_sum" in expected:
        assert _close(signal.values.sum(), expected["y_sum"]), "value sum drifted"
    if "roles" in expected:
        assert [item.role for item in dataset.signals] == expected["roles"], "roles drifted"
    for key, value in expected.get("metadata", {}).items():
        actual = dataset.metadata.get(key)
        if isinstance(value, (int, float)):
            assert _close(actual, value), f"metadata {key} drifted: {actual!r}"
        else:
            assert actual == value, f"metadata {key} drifted: {actual!r}"


@pytest.mark.parametrize("record", _records(), ids=lambda record: record["path"])
def test_real_sample_error_is_recorded(record: dict) -> None:
    expected = record.get("expect_error")
    if not expected:
        pytest.skip("positive record; covered by test_real_sample_matches_recorded_values")

    plugin = default_registry().get(record["format"])
    target = PUBLIC / record.get("dataset", record["path"])
    with pytest.raises(FormatError) as excinfo:
        plugin.reader(target)
    assert type(excinfo.value).__name__ == expected["type"]
    assert expected["contains"] in str(excinfo.value)


def test_external_manifest_entries_explain_the_blocker() -> None:
    data = json.loads((EXTERNAL / "manifest.json").read_text(encoding="utf-8"))
    for record in data["files"]:
        assert record.get("blocker"), f"{record['path']} needs a blocker reason"
        assert record.get("format"), f"{record['path']} needs a format key"
        default_registry().get(record["format"])
