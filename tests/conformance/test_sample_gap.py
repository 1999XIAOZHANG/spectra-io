"""The sample gap matrix must stay honest and complete.

Three things are checked here:

1. every installed plugin and every catalogue ``implemented`` entry has a row;
2. every row carries the fields the roadmap needs to prioritise work;
3. the evidence level does not outrun the corpus: an L2/L3 claim needs at least
   one committed real sample with recorded expectations for that plugin.

The matrix document itself is generated; the final test re-renders it and fails
when the committed markdown is stale.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from spectra_io import default_registry

ROOT = Path(__file__).resolve().parents[2]
ANNOTATIONS = ROOT / "tools" / "corpus" / "sample-gap.json"
CATALOGUE = ROOT / "docs" / "formats" / "catalogue.json"
PROVENANCE = ROOT / "tests" / "corpus" / "public" / "PROVENANCE.json"
MATRIX = ROOT / "docs" / "testing" / "sample-gap-matrix.md"
GENERATOR = ROOT / "tools" / "corpus" / "gap_matrix.py"

LEVELS = {"L0", "L1", "L1+", "L2", "L3"}
REQUIRED = (
    "plugin",
    "level",
    "real_sample",
    "channels",
    "license_risk",
    "risk_note",
    "next",
    "priority",
)


def _entries() -> dict:
    return json.loads(ANNOTATIONS.read_text(encoding="utf-8"))["entries"]


def _catalogue_implemented() -> set[str]:
    data = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    return {entry["key"] for entry in data["entries"] if entry.get("our_status") == "implemented"}


def _positive_corpus_formats() -> set[str]:
    data = json.loads(PROVENANCE.read_text(encoding="utf-8"))
    return {
        record["format"]
        for record in data["files"]
        if record.get("format") and "expect" in record
    }


def test_every_plugin_has_a_row() -> None:
    annotated = {entry["plugin"] for entry in _entries().values()}
    missing = sorted({plugin.name for plugin in default_registry().all()} - annotated)
    assert missing == [], f"plugins missing from sample-gap.json: {missing}"


def test_every_implemented_catalogue_entry_has_a_row() -> None:
    missing = sorted(_catalogue_implemented() - set(_entries()))
    assert missing == [], f"catalogue entries missing from sample-gap.json: {missing}"


@pytest.mark.parametrize("key", sorted(_entries()))
def test_rows_are_complete(key: str) -> None:
    entry = _entries()[key]
    for field in REQUIRED:
        assert entry.get(field) not in (None, "", []), f"{key} is missing {field}"
    assert entry["level"] in LEVELS, f"{key} has an unknown level {entry['level']}"
    assert entry["license_risk"] in {"low", "medium", "high"}, key
    assert entry["priority"] in {"P0", "P1", "P2"}, key
    default_registry().get(entry["plugin"])


@pytest.mark.parametrize("key", sorted(_entries()))
def test_level_matches_the_evidence(key: str) -> None:
    entry = _entries()[key]
    positive = _positive_corpus_formats()
    if entry["level"] in {"L2", "L3"}:
        assert entry["real_sample"] == "yes", f"{key} claims {entry['level']} without a real sample"
        assert entry["plugin"] in positive, (
            f"{key} claims {entry['level']} but no committed sample with recorded expectations"
        )
    else:
        assert entry["plugin"] not in positive or entry["level"] == "L1", (
            f"{key} has committed evidence but is still marked {entry['level']}"
        )


def test_matrix_document_is_current() -> None:
    spec = importlib.util.spec_from_file_location("gap_matrix", GENERATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    rendered = module.render(
        module.discover(),
        json.loads(ANNOTATIONS.read_text(encoding="utf-8")),
        module.corpus_index(),
    )
    assert MATRIX.read_text(encoding="utf-8") == rendered, (
        "docs/testing/sample-gap-matrix.md is stale; run python tools/corpus/gap_matrix.py"
    )
