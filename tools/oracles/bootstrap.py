"""Create or refresh the isolated environment used by the oracle probes.

Usage:
    uv run python tools/oracles/bootstrap.py

The environment lives in ``tools/oracles/.venv`` (gitignored) and contains
only the external readers that the probes need. It is independent from the
workspace environment, so the project lockfile is unaffected.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
REQUIREMENTS = HERE / "requirements.txt"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oracle-bootstrap")
    parser.add_argument(
        "--python",
        default="3.12",
        help="Python version for the oracle venv (default: 3.12)",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="delete and rebuild the venv",
    )
    args = parser.parse_args(argv)

    if args.recreate and VENV.exists():
        import shutil

        shutil.rmtree(VENV)
    if not VENV.exists():
        subprocess.run(["uv", "venv", str(VENV), "--python", args.python], check=True)
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(VENV / "bin" / "python"),
            "-r",
            str(REQUIREMENTS),
        ],
        check=True,
    )
    print(f"oracle environment ready: {VENV}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
