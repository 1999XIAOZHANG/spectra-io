#!/usr/bin/env python3
"""Upload a release set to PyPI or TestPyPI, one distribution at a time.

Why this exists: `pypa/gh-action-pypi-publish` uploads files in filename
order, so the `spectra-io` metapackage goes up before the 73 format packages
it depends on, and PyPI rate-limits a burst of new project names with
HTTP 429. This script follows `tools/release/publish-set.json` order, uploads
one project per `twine` call with `--skip-existing`, pauses between projects,
and retries with exponential backoff when the index asks for it. The
metapackage therefore lands last, and a partially published release resumes
without republishing anything that already exists.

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

ROOT = Path(__file__).resolve().parents[2]
SET_FILE = ROOT / "tools" / "release" / "publish-set.json"

# PyPI answers 429 when it creates too many new projects in a short window.
# One first attempt plus three retries, with these waits in between.
BACKOFF = (60, 120, 300)
ARTIFACT_SUFFIXES = (".whl", ".tar.gz")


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
    parser.add_argument("--interval", type=int, default=30, help="seconds to wait between projects")
    parser.add_argument("--timeout", type=int, default=900, help="hard timeout per twine call")
    parser.add_argument("--report", type=Path, default=None, help="write a per-package report here")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, upload nothing")
    args = parser.parse_args()

    if not args.dist.is_dir():
        raise SystemExit(f"no artifact directory: {args.dist}")
    if not args.dry_run and not os.environ.get("TWINE_PASSWORD"):
        raise SystemExit("TWINE_PASSWORD is not set")

    packages = load_set(args.name)
    index = args.repository_url or "https://upload.pypi.org/legacy/"
    report: list[str] = [f"set: {args.name} ({len(packages)} packages)", f"index: {index}", ""]
    failures: list[str] = []
    skipped: list[str] = []
    retries = 0
    started = time.monotonic()

    for position, package in enumerate(packages, start=1):
        files = artifacts_for(args.dist, package)
        if not files:
            line = f"FAIL {package}: no artifact in {args.dist}"
            print(line, flush=True)
            report.append(line)
            failures.append(package)
            continue
        if args.dry_run:
            line = f"PLAN {position:02d}. {package}: {', '.join(path.name for path in files)}"
            print(line, flush=True)
            report.append(line)
            continue

        outcome = None
        for wait in (0, *BACKOFF):
            if wait:
                retries += 1
                print(f"  {package}: HTTP 429, retrying in {wait}s", flush=True)
                report.append(f"  {package}: HTTP 429, retry in {wait}s")
                time.sleep(wait)
            code, log = upload(files, args.repository_url, args.timeout)
            if code == 0:
                existed = "Skipping" in log or "already exists" in log
                outcome = "SKIP" if existed else "OK"
                break
            if code == 124:
                outcome = "FAIL"
                report.append(f"  {package}: {log.strip()}")
                break
            if "429" not in log:
                outcome = "FAIL"
                report.append(f"  {package}: twine exit {code}")
                for line in log.strip().splitlines()[-6:]:
                    report.append(f"    {line.strip()}")
                break
        else:
            outcome = "FAIL"
            report.append(f"  {package}: HTTP 429 after {len(BACKOFF)} retries")

        line = f"{outcome} {position:02d}/{len(packages)} {package}"
        print(line, flush=True)
        report.append(line)
        if outcome == "FAIL":
            failures.append(package)
        elif outcome == "SKIP":
            skipped.append(package)
        if position < len(packages) and args.interval:
            time.sleep(args.interval)

    elapsed = time.monotonic() - started
    if args.dry_run:
        missing = f" ({', '.join(failures)})" if failures else ""
        summary = [
            "",
            f"planned: {len(packages) - len(failures)}",
            f"missing artifacts: {len(failures)}{missing}",
            f"elapsed: {elapsed:.0f}s",
        ]
    else:
        summary = [
            "",
            f"uploaded: {len(packages) - len(failures) - len(skipped)}",
            f"skipped (already on the index): {len(skipped)}",
            f"failed: {len(failures)}" + (f" ({', '.join(failures)})" if failures else ""),
            f"429 retries: {retries}",
            f"elapsed: {elapsed:.0f}s",
        ]
    for line in summary:
        print(line, flush=True)
    report.extend(summary)

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text("\n".join(report) + "\n", encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
