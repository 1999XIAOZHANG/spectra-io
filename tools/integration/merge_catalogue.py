"""Merge a catalogue manifest into the format catalogue.

A format batch may ship a `catalogue.manifest.json` next to its code. This tool
applies those entries deterministically and recomputes the counts, so the
support matrix never drifts from the catalogue.

Usage:

    python tools/integration/merge_catalogue.py path/to/catalogue.manifest.json
    python tools/integration/merge_catalogue.py --check path/to/catalogue.manifest.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOGUE = ROOT / "docs" / "formats" / "catalogue.json"

STATUSES = {
    "implemented",
    "planned",
    "partial",
    "unsupported",
    "rejected",
    "covered",
    "research",
    "archived",
}
CLOSED_STATUSES = {"rejected", "covered"}
OPEN_STATUSES = {"planned", "partial", "unsupported", "research", "archived"}
#: ``priority`` is backlog order, not coverage: ``P0``–``P3`` for pending
#: entries, ``done`` once implemented, ``none`` for closed or archived ones.
REQUIRED = ("key", "name", "vendor", "extensions", "our_status", "priority")


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"missing file: {path}") from None
    except json.JSONDecodeError as exc:
        raise SystemExit(f"invalid JSON in {path}: {exc}") from exc


def merge(catalogue: dict, manifest: dict) -> dict:
    """Merge manifest entries in place and refresh the catalogue counts."""
    entries = catalogue.setdefault("entries", [])
    if not isinstance(entries, list):
        raise ValueError("catalogue.entries must be a list")

    index: dict[str, dict] = {}
    for entry in entries:
        key = entry.get("key")
        if not key:
            raise ValueError("catalogue entry without a key")
        if key in index:
            raise ValueError(f"duplicate catalogue key: {key}")
        index[key] = entry

    incoming = manifest.get("entries")
    if not isinstance(incoming, list):
        raise ValueError("manifest.entries must be a list")

    seen: set[str] = set()
    for entry in incoming:
        if not isinstance(entry, dict):
            raise ValueError("manifest entry must be an object")
        for field in REQUIRED:
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"manifest entry missing {field}: {entry}")
        key = entry["key"]
        if key in seen:
            raise ValueError(f"duplicate manifest key: {key}")
        seen.add(key)
        if entry["our_status"] not in STATUSES:
            raise ValueError(f"{key}: unknown our_status {entry['our_status']}")
        if entry["our_status"] == "implemented" and not entry.get("our_package", "").strip():
            raise ValueError(f"{key}: implemented entries need our_package")

        if key in index:
            index[key].update(entry)
        else:
            entries.append(dict(entry))
            index[key] = entries[-1]

    implemented = sum(1 for entry in entries if entry.get("our_status") == "implemented")
    statuses = [entry.get("our_status") for entry in entries]
    catalogue["counts"] = {
        "total": len(entries),
        "implemented": implemented,
        "planned": statuses.count("planned"),
        "closed": sum(1 for status in statuses if status in CLOSED_STATUSES),
        "open": sum(1 for status in statuses if status in OPEN_STATUSES),
        "rejected": statuses.count("rejected"),
        "covered": statuses.count("covered"),
        "research": statuses.count("research"),
        "archived": statuses.count("archived"),
    }
    return catalogue


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--catalogue", type=Path, default=DEFAULT_CATALOGUE)
    parser.add_argument("--check", action="store_true", help="fail instead of writing")
    args = parser.parse_args()

    catalogue = load_json(args.catalogue)
    manifest = load_json(args.manifest)
    try:
        merged = merge(catalogue, manifest)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    text = json.dumps(merged, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if text != args.catalogue.read_text(encoding="utf-8"):
            raise SystemExit("catalogue would change")
        print("catalogue is up to date")
        return 0

    args.catalogue.write_text(text, encoding="utf-8", newline="\n")
    print(f"merged {len(manifest['entries'])} entries into {args.catalogue}")
    print(f"counts: {merged['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
