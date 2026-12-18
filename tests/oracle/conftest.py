"""Configuration for the opt-in oracle cross-checks.

Oracle tests are skipped unless the run selects the marker::

    uv run pytest -m oracle

They also skip when the external tool is unavailable, so a plain checkout
without ``tools/oracles/.venv`` stays green. The test process never imports
SciPy, openpyxl, pyASDReader or rdata; every probe runs in a subprocess.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
ORACLE_DIR = ROOT / "tools" / "oracles"
PROBE_DIR = ORACLE_DIR / "probes"
if str(ORACLE_DIR) not in sys.path:
    sys.path.insert(0, str(ORACLE_DIR))

import oracle_runner  # noqa: E402


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "oracle: opt-in cross-check against an external reader (uv run pytest -m oracle)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if "oracle" in (config.option.markexpr or ""):
        return
    skip = pytest.mark.skip(reason="oracle tests are opt-in: uv run pytest -m oracle")
    for item in items:
        if "oracle" in item.keywords:
            item.add_marker(skip)


class OracleEnvironment:
    """Lazily resolves the isolated interpreter and its tool versions."""

    def __init__(self) -> None:
        self.python = oracle_runner.oracle_python()
        self.probe_dir = PROBE_DIR
        self._versions: dict[str, str | None] = {}

    def version(self, module: str) -> str | None:
        if module not in self._versions:
            self._versions[module] = (
                oracle_runner.module_version(self.python, module) if self.python else None
            )
        return self._versions[module]

    def require(self, module: str) -> Path:
        if self.python is None:
            pytest.skip(
                "oracle venv missing: run `uv run python tools/oracles/bootstrap.py` "
                "or set SPECTRA_IO_ORACLE_PYTHON"
            )
        if self.version(module) is None:
            pytest.skip(f"oracle dependency {module!r} is not installed in {self.python}")
        return self.python

    def probe(self, module: str, probe: str, path: Path) -> dict[str, Any]:
        python = self.require(module)
        return oracle_runner.run_python_probe(probe, path, python=python)

    def tool(self, name: str) -> str | None:
        return oracle_runner.find_tool(name)

    def run_script(self, argv: list[str], *, label: str) -> dict[str, Any]:
        return oracle_runner.run_script(argv, label=label)


@pytest.fixture(scope="session")
def oracle() -> OracleEnvironment:
    return OracleEnvironment()
