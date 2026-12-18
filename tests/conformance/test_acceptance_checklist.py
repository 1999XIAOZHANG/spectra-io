"""The 1.1.0 acceptance runner must stay complete and runnable.

The runner itself is the release gate, so these tests fail when a check is
dropped, duplicated, or when the script stops starting on this tree.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools" / "acceptance" / "check_1_1_0.py"

#: Acceptance item -> check id. Every hard item of v1.1/base/acceptance.md.
REQUIRED = (
    {f"D{index}" for index in range(1, 8)}
    | {f"N{index}" for index in range(1, 7)}
    | {f"E{index}" for index in range(1, 10)}
    | {"X1", "X2", "X3"}
    | {f"V{index}" for index in range(1, 8)}
    | {"C1", "C2"}
    | {"G1", "G2", "G3"}
)


def _load():
    spec = importlib.util.spec_from_file_location("acceptance_1_1_0", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_runner_covers_every_acceptance_item():
    module = _load()
    found = {item.check_id for item in module.CHECKS}
    assert REQUIRED <= found, f"缺少检查项：{sorted(REQUIRED - found)}"
    assert len(found) == len(module.CHECKS), "检查项 id 重复"


def test_list_mode_prints_every_check(capsys):
    module = _load()
    assert module.main(["--list"]) == 0
    printed = capsys.readouterr().out
    for item in module.CHECKS:
        assert item.check_id in printed


def test_a_light_check_runs_against_this_tree():
    """The runner must start without pytest and without a venv-only import path."""
    module = _load()
    assert module.main(["--only", "D2"]) == 0
