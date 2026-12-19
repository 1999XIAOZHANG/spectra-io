"""Install the built wheels into a throw-away virtualenv and exercise them.

Usage:

    python tools/release/smoke-test.py --dist dist --expect-plugins 72
    python tools/release/smoke-test.py --dist dist/wave-1 --expect-plugins 10

The wheels are installed with ``--no-deps`` so that every internal dependency is
resolved to the wheel that was just built rather than to an older release on an
index; ``pip check`` then proves the declared metadata is complete. Finally the
plugin entry points are discovered and one sample file is read, converted and
read back.

Only the wheels in ``--dist`` are installed, so pass a directory that contains
exactly the packages you want to test.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

CHECK = """
import pathlib
import sys
from importlib.metadata import entry_points

import spectra_io
from spectra_io import convert, list_formats, read_dataset

root = pathlib.Path(sys.argv[1])
expected = int(sys.argv[2])
formats = list_formats()
declared = list(entry_points(group="spectra_io.formats"))
print(
    f"spectra_io {spectra_io.__version__} discovered {len(formats)} plugins "
    f"from {len(declared)} declared entry points"
)
if expected and len(formats) != expected:
    raise SystemExit(f"expected {expected} plugins, found {len(formats)}")
if len(declared) != len(formats):
    raise SystemExit(
        f"{len(declared)} entry points are declared but only {len(formats)} plugins registered"
    )

known = {format.name for format in formats}
if "csv" not in known or "jcamp-dx" not in known:
    raise SystemExit(f"csv or jcamp-dx missing from {sorted(known)}")

sample = root / "smoke.csv"
sample.write_text("wavenumber,intensity\\n4000,0.10\\n3996,0.12\\n3992,0.14\\n", encoding="utf-8")
dataset = read_dataset(sample)
if not dataset.signals:
    raise SystemExit("the csv reader returned no signals")

target = root / "smoke.jdx"
convert(sample, target)
if not target.is_file() or target.stat().st_size == 0:
    raise SystemExit("convert() did not write a jcamp-dx file")

again = read_dataset(target)
if not again.signals or len(again.signals[0].values) != len(dataset.signals[0].values):
    raise SystemExit("the jcamp-dx round trip changed the data")

print("csv -> jcamp-dx round trip ok")
"""


def run(command: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    shown = " ".join(command)
    if len(shown) > 160:
        shown = shown[:157] + "..."
    print("$ " + shown)
    return subprocess.run(
        command,
        text=True,
        capture_output=capture,
        check=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="smoke-test")
    parser.add_argument("--dist", default="dist", help="directory with the wheels to install")
    parser.add_argument(
        "--expect-plugins",
        type=int,
        default=0,
        help="number of plugins the registry must discover (0: skip the check)",
    )
    parser.add_argument(
        "--python", default=sys.executable, help="interpreter used to create the venv"
    )
    parser.add_argument("--keep", action="store_true", help="keep the temporary directory")
    args = parser.parse_args(argv)

    wheels = sorted(Path(args.dist).glob("*.whl"))
    if not wheels:
        print(f"no wheels in {Path(args.dist).resolve()}", file=sys.stderr)
        return 1

    workspace = Path(tempfile.mkdtemp(prefix="spectra-io-smoke-"))
    environment = workspace / "venv"
    print(f"dist: {len(wheels)} wheels\nvenv: {environment}")
    venv.EnvBuilder(with_pip=True, clear=True).create(environment)
    python = str(environment / "bin" / "python")

    install = run([python, "-m", "pip", "install", "--no-deps", "--quiet", *map(str, wheels)])
    if install.returncode != 0:
        print("installing the wheels failed", file=sys.stderr)
        return 1

    numpy = run([python, "-m", "pip", "install", "--quiet", "numpy>=1.24"])
    if numpy.returncode != 0:
        print("installing numpy failed", file=sys.stderr)
        return 1

    failures: list[str] = []
    if run([python, "-m", "pip", "check"]).returncode != 0:
        failures.append("pip check reported unsatisfied metadata")

    script = workspace / "check.py"
    script.write_text(CHECK, encoding="utf-8")
    expected = args.expect_plugins or 0
    if run([python, str(script), str(workspace), str(expected)]).returncode != 0:
        failures.append("the installed package failed the read/convert/read check")

    console = environment / "bin" / "spectra-io"
    if console.is_file():
        cli = run([str(console), "formats", "--json"], capture=True)
        if cli.returncode != 0:
            failures.append("the spectra-io console script failed")
        elif expected:
            discovered = len(json.loads(cli.stdout))
            print(f"spectra-io formats: {discovered} plugins")
            if discovered != expected:
                failures.append(f"the CLI listed {discovered} plugins, expected {expected}")
    else:
        print("spectra-io console script not installed (cli not in --dist)")

    if failures:
        print("\nFAILED:")
        for failure in failures:
            print(f" - {failure}")
        print(f"temporary files kept in {workspace}")
        return 1

    print("\nsmoke test passed")
    if not args.keep:
        shutil.rmtree(workspace, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
