"""Copy the distributions of one release wave out of a build directory.

Usage:

    python tools/release/select-dist.py --dist dist --out dist/wave-1
    python tools/release/select-dist.py --dist dist --out dist/wave-1 --wave wave-1

``uv build --all-packages`` writes every sdist and wheel into one directory. Only
the packages listed in ``tools/release/publish-set.json`` may be uploaded, so
this script copies exactly those files into a dedicated directory, in the order
they should appear on the index. ``--wave rehearsal`` selects the five-package
TestPyPI rehearsal set; ``--wave wave-1`` (the default) selects the first real
release wave. ``--wave meta`` selects the final metapackage, and ``--wave full``
selects all 78 distributable packages for a one-shot token upload. A set that is
missing a wheel or an sdist fails the run instead of silently publishing an
incomplete set, and the ``full`` set fails if ``spectra-io`` is not last: the
metapackage depends on every format package, so it must upload after them.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLISH_SET = ROOT / "tools" / "release" / "publish-set.json"


def normalize(name: str) -> str:
    """PEP 503 normalization, plus the underscore form used in file names."""
    return name.lower().replace("-", "_").replace(".", "_")


def load_wave(wave: str | None) -> tuple[str, list[str]]:
    data = json.loads(PUBLISH_SET.read_text(encoding="utf-8"))
    waves = data["waves"]
    sets: dict[str, dict[str, object]] = {item["id"]: item for item in waves}
    for extra in ("rehearsal", "full"):
        if extra in data:
            sets[extra] = {"id": extra, **data[extra]}
    chosen = waves[0] if wave is None else sets.get(wave)
    if chosen is None:
        available = ", ".join(sets)
        raise SystemExit(f"unknown wave {wave!r}; available: {available}")
    wave_id = chosen.get("id", "rehearsal")
    packages = list(chosen["packages"])
    if wave_id == "full" and packages[-1] != "spectra-io":
        raise SystemExit(
            "the full set must upload the spectra-io metapackage last: it depends on all 73 "
            f"format packages, but {packages[-1]!r} is last in publish-set.json"
        )
    return wave_id, packages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="select-dist")
    parser.add_argument("--dist", default="dist", help="directory holding the build output")
    parser.add_argument("--out", default=None, help="directory to copy the selected files into")
    parser.add_argument(
        "--wave", default=None, help="wave or rehearsal id from publish-set.json (default: first)"
    )
    args = parser.parse_args(argv)

    wave_id, packages = load_wave(args.wave)
    dist = Path(args.dist)
    out = Path(args.out or dist / wave_id)
    out.mkdir(parents=True, exist_ok=True)

    missing: list[str] = []
    selected: list[Path] = []
    print(f"{wave_id}: {len(packages)} packages")
    for index, package in enumerate(packages, start=1):
        stem = normalize(package)
        artifacts = sorted(
            path
            for path in dist.iterdir()
            if path.name.startswith(stem + "-") and path.suffix in {".whl", ".gz"}
        )
        wheel = [path for path in artifacts if path.suffix == ".whl"]
        sdist = [path for path in artifacts if path.name.endswith(".tar.gz")]
        if len(wheel) != 1 or len(sdist) != 1:
            missing.append(f"{package}: {len(wheel)} wheel(s), {len(sdist)} sdist(s)")
            continue
        for artifact in (sdist[0], wheel[0]):
            shutil.copy2(artifact, out / artifact.name)
            selected.append(out / artifact.name)
        print(f"  {index:2}. {package}")

    if missing:
        for problem in missing:
            print(problem, file=sys.stderr)
        print(f"{len(missing)} package(s) missing from {dist}", file=sys.stderr)
        return 1

    print(f"copied {len(selected)} files to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
