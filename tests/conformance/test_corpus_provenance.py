"""Committed corpus must be traceable and safe to redistribute."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "tests" / "corpus" / "public"
EXTERNAL = ROOT / "tests" / "corpus" / "external"

#: Data licenses that allow redistribution with attribution. Software licenses
#: such as GPL/AGPL/EPL are intentionally absent: they do not grant sample rights.
ALLOWED_LICENSES = {
    "CC0-1.0",
    "CC-BY-3.0",
    "CC-BY-4.0",
    "MIT",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "Apache-2.0",
}

REQUIRED_FIELDS = ("path", "source", "license", "sha256", "attribution")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
METADATA = {"PROVENANCE.json", "manifest.json"}


def _load(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("schema_version") == 1, f"{path} must use schema_version 1"
    files = data.get("files")
    assert isinstance(files, list), f"{path} must contain a files list"
    return files


def _payload(directory: Path) -> set[str]:
    """Every committed file that is data rather than documentation/metadata."""
    return {
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() != ".md" and path.name not in METADATA
    }


def test_public_files_have_exactly_one_provenance_record() -> None:
    records = _load(PUBLIC / "PROVENANCE.json")
    recorded = [record["path"] for record in records]
    assert len(recorded) == len(set(recorded)), "duplicate provenance records"
    assert set(recorded) == _payload(PUBLIC), "every public file needs one provenance record"


def test_public_records_are_complete_and_match_the_bytes() -> None:
    for record in _load(PUBLIC / "PROVENANCE.json"):
        for field in REQUIRED_FIELDS:
            value = record.get(field)
            assert isinstance(value, str) and value.strip(), f"missing {field} in {record}"
        assert record["license"] in ALLOWED_LICENSES, record["license"]
        assert SHA256.match(record["sha256"]), record["sha256"]

        target = (PUBLIC / record["path"]).resolve()
        assert PUBLIC.resolve() in target.parents, f"{record['path']} escapes the corpus"
        assert target.is_file(), record["path"]
        assert hashlib.sha256(target.read_bytes()).hexdigest() == record["sha256"], record["path"]


def test_external_manifest_has_no_payload() -> None:
    records = _load(EXTERNAL / "manifest.json")
    assert _payload(EXTERNAL) == set(), "external corpus must not commit sample files"

    for record in records:
        for field in REQUIRED_FIELDS:
            value = record.get(field)
            assert isinstance(value, str) and value.strip(), f"missing {field} in {record}"
        target = (EXTERNAL / record["path"]).resolve()
        assert EXTERNAL.resolve() in target.parents, f"{record['path']} escapes the corpus"
        assert not target.exists(), f"{record['path']} must stay outside the repository"
