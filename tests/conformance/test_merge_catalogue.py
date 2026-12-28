"""The catalogue merge tool must stay deterministic."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "integration" / "merge_catalogue.py"

#: Backlog slots of ``priority``. Shipped entries are ``done`` and closed or
#: archived ones are ``none``, so neither kind takes a slot; see the ``note``
#: in ``docs/formats/catalogue.json``.
BACKLOG_PRIORITIES = {"P0", "P1", "P2", "P3"}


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
    assert merged["counts"] == {
        "total": 2,
        "implemented": 1,
        "planned": 1,
        "closed": 0,
        "open": 1,
        "rejected": 0,
        "covered": 0,
        "research": 0,
        "archived": 0,
    }


def test_merge_rejects_duplicate_or_incomplete_entries() -> None:
    merge = _module().merge
    catalogue = {"entries": [], "counts": {}}

    with pytest.raises(ValueError, match="duplicate manifest key"):
        merge(catalogue, {"entries": [_entry("alpha"), _entry("alpha")]})

    with pytest.raises(ValueError, match="need our_package"):
        merge(catalogue, {"entries": [_entry("gamma", "implemented")]})


def test_shipped_catalogue_counts_match_statuses() -> None:
    catalogue = json.loads(
        (ROOT / "docs" / "formats" / "catalogue.json").read_text(encoding="utf-8")
    )
    statuses = Counter(entry["our_status"] for entry in catalogue["entries"])

    assert catalogue["counts"] == {
        "total": len(catalogue["entries"]),
        "implemented": statuses["implemented"],
        "planned": statuses["planned"],
        "closed": statuses["rejected"] + statuses["covered"],
        "open": (
            statuses["planned"]
            + statuses["partial"]
            + statuses["unsupported"]
            + statuses["research"]
            + statuses["archived"]
        ),
        "rejected": statuses["rejected"],
        "covered": statuses["covered"],
        "research": statuses["research"],
        "archived": statuses["archived"],
    }


def test_shipped_catalogue_priority_is_backlog_order_only() -> None:
    """``priority`` orders pending work; it does not grade the coverage.

    The catalogue mixes two questions (see its ``note``): ``our_status`` says
    what we have, ``priority`` says what is next. So ``P0``–``P3`` only belong
    to entries that are still pending (``planned`` / ``partial`` /
    ``unsupported`` / ``research``); a shipped format is ``done`` and a closed
    or archived entry (``rejected`` / ``covered`` / ``archived``) is ``none``
    and must not occupy a backlog slot.
    """
    catalogue = json.loads(
        (ROOT / "docs" / "formats" / "catalogue.json").read_text(encoding="utf-8")
    )

    for entry in catalogue["entries"]:
        status = entry["our_status"]
        priority = entry["priority"]
        if status == "implemented":
            assert priority == "done", f"{entry['key']} is implemented but not done"
        elif status in {"rejected", "covered", "archived"}:
            assert priority == "none", f"{entry['key']} is closed but holds {priority}"
        else:
            assert priority in BACKLOG_PRIORITIES, f"{entry['key']} is using {priority}"
