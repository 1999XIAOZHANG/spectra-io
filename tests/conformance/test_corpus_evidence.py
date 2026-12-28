"""docs/formats/evidence.json is the single source of every format's level.

The support matrix, the corpus and this file must agree: the matrix is generated
from it, and the level of a format is derived from what is actually committed in
``tests/corpus/``. Nothing here reads plugin source to guess a level.
"""

from __future__ import annotations

import json
from pathlib import Path

from spectra_io import list_formats

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs" / "formats" / "evidence.json"
MATRIX = ROOT / "docs" / "formats" / "README.md"
PUBLIC = ROOT / "tests" / "corpus" / "public" / "PROVENANCE.json"
EXTERNAL = ROOT / "tests" / "corpus" / "external" / "manifest.json"

#: Levels documented in tests/corpus/README.md.
LEVELS = {"real-l2", "known-gap", "external", "synthetic", "none"}

#: Cell rendered for each level; duplicated on purpose so the test does not
#: import the generator and agree with it by construction.
CELLS = {
    "real-l2": "real samples (corpus)",
    "known-gap": "real file rejected (known gap)",
    "external": "external corpus (manifest)",
    "synthetic": "synthetic samples",
    "none": "not declared",
}


def _data() -> dict:
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def _levels() -> dict[str, str]:
    return _data()["formats"]


def _records() -> list[dict]:
    return json.loads(PUBLIC.read_text(encoding="utf-8"))["files"]


def _external() -> list[dict]:
    return json.loads(EXTERNAL.read_text(encoding="utf-8"))["files"]


def _cell(plugin: object, level: str) -> str:
    cell = CELLS[level]
    if level == "synthetic":
        cell += " (experimental)" if plugin.experimental else " (not declared)"
    return cell


def test_evidence_file_covers_every_plugin_exactly_once() -> None:
    names = [plugin.name for plugin in list_formats()]
    assert len(names) == len(set(names)), "duplicate plugin names in the registry"
    assert set(_levels()) == set(names), "evidence.json and the registry disagree"


def test_evidence_vocabulary_is_documented() -> None:
    data = _data()
    assert data["schema_version"] == 1
    assert set(data["levels"]) == LEVELS
    assert set(_levels().values()) <= LEVELS


def test_levels_match_the_committed_corpus() -> None:
    levels = _levels()
    records = _records()
    passing = {record["format"] for record in records if "expect" in record}
    gaps = {record["format"] for record in records if "expect_error" in record}

    assert {key for key, level in levels.items() if level == "real-l2"} == passing
    assert {key for key, level in levels.items() if level == "known-gap"} == gaps
    assert not passing & gaps, "one format cannot both pass and document a gap"

    for key in passing:
        kinds = {record["kind"] for record in records if record["format"] == key}
        assert kinds & {"standalone", "dataset-entry"}, f"{key} has no asserting record"


def test_external_levels_match_the_manifest() -> None:
    levels = _levels()
    manifest = {record["format"] for record in _external()}
    external = {key for key, level in levels.items() if level == "external"}
    committed = {key for key, level in levels.items() if level in {"known-gap", "real-l2"}}

    # A format may have both a committed corpus file and an external entry; the
    # committed file is the stronger evidence and wins over the manifest.
    assert external == manifest - committed
    assert manifest <= external | committed


def test_support_matrix_evidence_column_is_generated_from_this_file() -> None:
    levels = _levels()
    rows: dict[str, str] = {}
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 7 or cells[0] == "Format" or set(cells[0]) == {"-"}:
            continue
        rows[cells[0]] = cells[5]

    plugins = list_formats()
    assert set(rows) == {plugin.name for plugin in plugins}, "matrix and registry disagree"
    for plugin in plugins:
        assert rows[plugin.name] == _cell(plugin, levels[plugin.name]), plugin.name
