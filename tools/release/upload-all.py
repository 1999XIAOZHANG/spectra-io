#!/usr/bin/env python3
"""Upload a release set to PyPI or TestPyPI, one distribution at a time.

Why this exists: `pypa/gh-action-pypi-publish` uploads files in filename
order, so the `spectra-io` metapackage goes up before the 73 format packages
it depends on, and PyPI rate-limits a burst of new project names with
HTTP 429. This script follows `tools/release/publish-set.json` order, uploads
one project per `twine` call with `--skip-existing`, and pauses between
projects.

A 429 means PyPI's new-project quota is exhausted, not that the artifact is
bad. Retrying makes the penalty window longer, so the default is to stop the
whole batch on the first 429, keep the report written so far, and exit 75.
Resume later with the same command: `--skip-existing` republishes nothing.

Every result line is appended to `--report` as soon as it happens, so a
cancelled or timed-out job still leaves a usable record.

Usage:
    TWINE_USERNAME=__token__ TWINE_PASSWORD=... \
        python tools/release/upload-all.py --dist dist --set full

    # rehearsal against TestPyPI
    python tools/release/upload-all.py --dist dist/release-set --set rehearsal \
        --repository-url https://test.pypi.org/legacy/

    # print the plan without uploading
    python tools/release/upload-all.py --dist dist/release-set --set full --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[2]
SET_FILE = ROOT / "tools" / "release" / "publish-set.json"

# Only used with --no-stop-on-429, where the batch keeps going after a 429.
BACKOFF = (60, 120, 300)
ARTIFACT_SUFFIXES = (".whl", ".tar.gz")

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_RATE_LIMITED = 75


def load_set(name: str) -> list[str]:
    """Return the package list for a set name, in upload order."""
    data = json.loads(SET_FILE.read_text(encoding="utf-8"))
    if name == "full":
        return list(data["full"]["packages"])
    if name == "rehearsal":
        return list(data["rehearsal"]["packages"])
    for wave in data["waves"]:
        if wave["id"] == name:
            return list(wave["packages"])
    known = ", ".join(["full", "rehearsal", *(w["id"] for w in data["waves"])])
    raise SystemExit(f"unknown set {name!r}; known sets: {known}")


def artifacts_for(dist: Path, package: str) -> list[Path]:
    """Files of one distribution; wheels and sdists share the name prefix."""
    prefix = package.replace("-", "_")
    found = [
        path
        for path in sorted(dist.glob(f"{prefix}-*"))
        if path.suffix in ARTIFACT_SUFFIXES or path.name.endswith(".tar.gz")
    ]
    return found


def last_message(log: str, limit: int = 300) -> str:
    """Last non-empty line of twine output, squeezed onto one line."""
    for line in reversed(log.strip().splitlines()):
        text = " ".join(line.split())
        if text:
            return text[:limit]
    return "(no output)"


def upload(files: list[Path], repository_url: str | None, timeout: int) -> tuple[int, str]:
    command = [
        sys.executable,
        "-m",
        "twine",
        "upload",
        "--skip-existing",
        "--non-interactive",
        "--disable-progress-bar",
        *[str(path) for path in files],
    ]
    if repository_url:
        command.extend(["--repository-url", repository_url])
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        # twine sets no request timeout, so a stalled connection hangs forever.
        # Treat it as a failed package and move on instead of blocking the run.
        return 124, f"twine did not finish within {timeout}s"
    return completed.returncode, completed.stdout + completed.stderr


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", required=True, type=Path, help="artifacts directory")
    parser.add_argument("--set", required=True, dest="name", help="set name from publish-set.json")
    parser.add_argument("--repository-url", default=None, help="TestPyPI URL; omit for PyPI")
    parser.add_argument(
        "--interval",
        type=int,
        default=180,
        help="seconds to wait between projects (default 180, low-rate by design)",
    )
    parser.add_argument("--timeout", type=int, default=900, help="hard timeout per twine call")
    parser.add_argument(
        "--report", type=Path, default=None, help="append a per-package report here"
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan, upload nothing")
    parser.add_argument(
        "--stop-on-429",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="stop the batch on the first HTTP 429 and exit 75 (default: on)",
    )
    args = parser.parse_args()

    if not args.dist.is_dir():
        raise SystemExit(f"no artifact directory: {args.dist}")
    if not args.dry_run and not os.environ.get("TWINE_PASSWORD"):
        raise SystemExit("TWINE_PASSWORD is not set")

    packages = load_set(args.name)
    index = args.repository_url or "https://upload.pypi.org/legacy/"

    report: TextIO | None = None
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        report = args.report.open("w", encoding="utf-8")

    def emit(line: str) -> None:
        """Print a line and flush it to the report right away."""
        print(line, flush=True)
        if report is not None:
            report.write(line + "\n")
            report.flush()

    emit(f"set: {args.name} ({len(packages)} packages)")
    emit(f"index: {index}")
    emit("")

    uploaded: list[str] = []
    failures: list[str] = []
    skipped: list[str] = []
    timed_out: list[str] = []
    retries = 0
    rate_limited = False
    started = time.monotonic()

    for position, package in enumerate(packages, start=1):
        files = artifacts_for(args.dist, package)
        if not files:
            emit(f"FAIL {position:02d}/{len(packages)} {package}: no artifact in {args.dist}")
            failures.append(package)
            continue
        if args.dry_run:
            emit(f"PLAN {position:02d}. {package}: {', '.join(path.name for path in files)}")
            continue

        outcome = None
        for wait in (0, *(() if args.stop_on_429 else BACKOFF)):
            if wait:
                retries += 1
                emit(f"  {package}: HTTP 429, retrying in {wait}s")
                time.sleep(wait)
            code, log = upload(files, args.repository_url, args.timeout)
            if code == 0:
                existed = "Skipping" in log or "already exists" in log
                outcome = "SKIP" if existed else "OK"
                break
            if code == 124:
                outcome = "TIMEOUT"
                emit(f"  {package}: {log.strip()}")
                break
            if "429" in log:
                emit(f"  {package}: HTTP 429: {last_message(log)}")
                if args.stop_on_429:
                    rate_limited = True
                    emit(f"  {package}: stopping the batch (PyPI new-project quota)")
                    break
                continue
            outcome = "FAIL"
            emit(f"  {package}: twine exit {code}")
            for line in log.strip().splitlines()[-6:]:
                emit(f"    {line.strip()}")
            break

        if rate_limited:
            emit(f"STOP {position:02d}/{len(packages)} {package}: HTTP 429, batch stopped")
            break

        line = f"{outcome} {position:02d}/{len(packages)} {package}"
        emit(line)
        if outcome == "SKIP":
            skipped.append(package)
        elif outcome == "OK":
            uploaded.append(package)
        elif outcome in {"FAIL", "TIMEOUT"}:
            failures.append(package)
            if outcome == "TIMEOUT":
                timed_out.append(package)
        if position < len(packages) and args.interval:
            time.sleep(args.interval)

    elapsed = time.monotonic() - started
    emit("")
    if args.dry_run:
        emit(f"planned: {len(packages) - len(failures)}")
        missing = f" ({', '.join(failures)})" if failures else ""
        emit(f"missing artifacts: {len(failures)}{missing}")
    else:
        emit(f"uploaded: {len(uploaded)}")
        emit(f"skipped (already on the index): {len(skipped)}")
        emit(f"failed: {len(failures)}" + (f" ({', '.join(failures)})" if failures else ""))
        if timed_out:
            emit(f"timed out: {len(timed_out)} ({', '.join(timed_out)})")
        emit(f"429 retries: {retries}")
        if rate_limited:
            emit("stopped on 429: yes (rerun the same set later to resume)")
    emit(f"elapsed: {elapsed:.0f}s")

    if report is not None:
        report.close()

    if rate_limited:
        return EXIT_RATE_LIMITED
    return EXIT_FAILED if failures else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
