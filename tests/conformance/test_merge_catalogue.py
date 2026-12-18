"""The catalogue merge tool must stay deterministic for wave integration."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "integration" / "merge_catalogue.py"


def _module():
    spec = importlib.util.spec_from_file_location("merge_catalogue", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _entry(key: str, status: str = "planned", package: str = "") -> dict:
    return {
        "key": key,
        "name": key.upper(),
        "vendor": "Vendor",
        "extensions": ".dat",
        "our_status": status,
        "our_package": package,
        "priority": "P1",
        "reference_doc": "docs/formats/example.md",
    }


def test_merge_updates_existing_entries_and_recounts() -> None:
    merge = _module().merge
    catalogue = {
        "entries": [_entry("alpha")],
        "counts": {"total": 1, "implemented": 0, "planned": 1},
    }
    manifest = {
        "entries": [
            _entry("alpha", "implemented", "spectra-io-alpha"),
            _entry("beta"),
        ]
    }

    merged = merge(catalogue, manifest)

    assert [entry["key"] for entry in merged["entries"]] == ["alpha", "beta"]
    assert merged["entries"][0]["our_status"] == "implemented"
    assert merged["counts"] == {"total": 2, "implemented": 1, "planned": 1}


def test_merge_rejects_duplicate_or_incomplete_entries() -> None:
    merge = _module().merge
    catalogue = {"entries": [], "counts": {}}

    with pytest.raises(ValueError, match="duplicate manifest key"):
        merge(catalogue, {"entries": [_entry("alpha"), _entry("alpha")]})

    with pytest.raises(ValueError, match="need our_package"):
        merge(catalogue, {"entries": [_entry("gamma", "implemented")]})
