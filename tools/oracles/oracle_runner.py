"""Run external oracles in isolated subprocesses.

The test process must never import an oracle package. Every probe therefore
runs in its own interpreter, by default the venv under ``tools/oracles/.venv``
built by ``tools/oracles/bootstrap.py``. A probe reads one input file path and
prints a neutral JSON document on stdout; no library objects cross the process
boundary.

Set ``SPECTRA_IO_ORACLE_PYTHON`` to point at a different interpreter, for
example when the oracle environment already exists somewhere else.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ORACLE_DIR = ROOT / "tools" / "oracles"
PROBE_DIR = ORACLE_DIR / "probes"
DEFAULT_PYTHON = ORACLE_DIR / ".venv" / "bin" / "python"
PROBE_TIMEOUT = 180

#: Packages the probes may use. They are deliberately absent from the project's
#: runtime dependencies and are only installed into the oracle venv.
ORACLE_MODULES = ("scipy", "openpyxl", "pyASDReader", "rdata")


class OracleError(RuntimeError):
    """A probe could not be launched or did not return neutral JSON."""


def oracle_python() -> Path | None:
    """Return the isolated oracle interpreter, or None when it is missing."""
    override = os.environ.get("SPECTRA_IO_ORACLE_PYTHON")
    candidate = Path(override) if override else DEFAULT_PYTHON
    return candidate if candidate.is_file() else None


def _env() -> dict[str, str]:
    """A minimal environment so the repository cannot leak onto sys.path."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"}
    }
    env["PYTHONNOUSERSITE"] = "1"
    return env


def _run(argv: list[str], *, timeout: int = PROBE_TIMEOUT) -> subprocess.CompletedProcess[str]:
    # A scratch working directory: probes run with an absolute script path, and
    # tools such as pyASDReader write log files next to the current directory.
    try:
        with tempfile.TemporaryDirectory(prefix="spectra-oracle-") as workdir:
            return subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=workdir,
                env=_env(),
                check=False,
            )
    except FileNotFoundError as exc:
        raise OracleError(f"oracle executable not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise OracleError(f"oracle timed out after {timeout}s: {argv[0]}") from exc


def _decode(result: subprocess.CompletedProcess[str], *, label: str) -> dict[str, Any]:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise OracleError(f"{label} failed with exit code {result.returncode}: {detail}")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise OracleError(f"{label} did not print neutral JSON: {result.stdout!r}") from exc
    if not isinstance(payload, dict) or "ok" not in payload:
        raise OracleError(f"{label} returned an unexpected JSON document: {payload!r}")
    return payload


def module_version(python: Path, module: str) -> str | None:
    """Return the module version, or None when the module is not installed."""
    code = (
        "import importlib, sys\n"
        "try:\n"
        "    module = importlib.import_module(sys.argv[1])\n"
        "except Exception:\n"
        "    raise SystemExit(3)\n"
        "print(getattr(module, '__version__', 'unknown'))\n"
    )
    result = _run([str(python), "-I", "-c", code, module], timeout=60)
    if result.returncode != 0:
        return None
    return result.stdout.strip() or "unknown"


def run_python_probe(
    probe: str,
    input_path: Path | str,
    *,
    python: Path | None = None,
    arguments: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Run a probe script with the isolated interpreter and return its JSON."""
    interpreter = python or oracle_python()
    if interpreter is None:
        raise OracleError(
            "the oracle venv is missing; run `uv run python tools/oracles/bootstrap.py`"
        )
    argv = [
        str(interpreter),
        "-I",
        str(PROBE_DIR / probe),
        "--input",
        str(input_path),
        *arguments,
    ]
    return _decode(_run(argv), label=probe)


def run_script(argv: list[str], *, label: str) -> dict[str, Any]:
    """Run an external oracle script (for example Rscript) and decode JSON."""
    return _decode(_run(argv), label=label)


def find_tool(name: str) -> str | None:
    """Locate an external executable such as Rscript."""
    return shutil.which(name)


def describe() -> dict[str, Any]:
    """Summarise the oracle environment for the report and for debugging."""
    python = oracle_python()
    return {
        "python": str(python) if python else None,
        "versions": {
            module: module_version(python, module) if python else None for module in ORACLE_MODULES
        },
        "rscript": find_tool("Rscript"),
        "octave": find_tool("octave-cli") or find_tool("octave"),
    }
