#!/usr/bin/env python3
"""spectra-io 1.2.0 batch 1 acceptance runner (Agilent ChemStation).

Encodes the acceptance surfaces of ``specs/v1.2-agilent-spec.md`` as executable
checks, so the release gate is one command instead of a manual reading:

* A1  ``.d`` is not stolen from Bruker TopSpin; a plain ``.d`` stays unknown
* A2  ``.ch`` types 179 / 181 / 130 / 30 all route to ``agilent-chemstation``
* A3  ``.ch`` types 8 / 81 are rejected explicitly, before the body
* A4  ``.uv`` is a two-dimensional ``(x, series)`` signal
* A5  the ``0x127C`` scaling double is outside the 4096-byte probe window and
      must be validated by the reader
* A6  ``.D/`` directory detection, plus the ``supports_files=False``
      counterexample (a directory-only plugin never claims a regular file)
* G1-G3  regression gates (pytest + ruff), only with ``--regression``

The plugin is not integrated yet: a check whose plugin/generator dependency is
missing reports PENDING instead of failing, so the same runner is useful before
and after the batch merge. The final gate is ``--strict``: PENDING then counts
as not accepted (exit code 2).

The runner never writes into the repository: fixtures go to a temporary
directory that is removed at the end (``--keep`` keeps it).

Usage::

    uv run python tools/acceptance/check_1_2_0.py
    uv run python tools/acceptance/check_1_2_0.py --strict --regression
    uv run python tools/acceptance/check_1_2_0.py --list
    uv run python tools/acceptance/check_1_2_0.py --only A2,A3 --json /tmp/a120.json
"""

# ruff: noqa: E402  (the source-tree bootstrap below must run before the imports)
from __future__ import annotations

import argparse
import contextlib
import importlib
import inspect
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _bootstrap() -> None:
    """Put the workspace source roots and the conformance helpers on sys.path."""
    roots = [
        ROOT / "packages" / "core" / "src",
        ROOT / "packages" / "cli" / "src",
        ROOT / "tools" / "fixtures-gen" / "src",
        ROOT / "tests" / "conformance",
    ]
    roots.extend(sorted((ROOT / "packages" / "formats").glob("*/*/src")))
    roots.extend(sorted((ROOT / "packages" / "bundles").glob("*/src")))
    for root in reversed(roots):
        if root.is_dir() and str(root) not in sys.path:
            sys.path.insert(0, str(root))


_bootstrap()

from _agilent_chemstation_bytes import (  # noqa: E402
    PROBE_WINDOW,
    SCALING_OFFSET,
    build_ch_179,
    build_ch_segmented,
    mutate_scaling,
    mutate_type_no,
)
from spectra_io import (  # noqa: E402
    FormatError,
    Registry,
    UnknownFormatError,
    default_registry,
    read_dataset,
)

PASS = "PASS"
FAIL = "FAIL"
PENDING = "PENDING"
SKIP = "SKIP"

AGILENT = "agilent-chemstation"
BRUKER = "bruker-topspin"

#: Check groups in report order.
GROUP_ORDER = (
    "冲突与目录",
    ".ch 分流",
    "8/81 拒绝",
    ".uv 二维",
    "scaling 校验",
    ".D/ 目录",
    "回归",
)


class Pending(Exception):
    """A deliverable this check depends on has not been integrated yet."""


class Skipped(Exception):
    """The current environment cannot run this check."""


@dataclass(frozen=True)
class Check:
    check_id: str
    group: str
    title: str
    acceptance: str
    run: Callable[[Context], str]
    regression: bool = False


CHECKS: list[Check] = []


def check(
    check_id: str,
    group: str,
    title: str,
    acceptance: str = "",
    *,
    regression: bool = False,
) -> Callable[[Callable[[Context], str]], Callable[[Context], str]]:
    """Register one acceptance check."""

    def register(function: Callable[[Context], str]) -> Callable[[Context], str]:
        CHECKS.append(
            Check(
                check_id=check_id,
                group=group,
                title=title,
                acceptance=acceptance or check_id,
                run=function,
                regression=regression,
            )
        )
        return function

    return register


@dataclass
class Context:
    """Everything a check is allowed to use."""

    root: Path
    workdir: Path
    registry: Registry
    cache: dict[str, Any] = field(default_factory=dict)

    def scratch(self, label: str) -> Path:
        """A throw-away directory for one check."""
        directory = Path(tempfile.mkdtemp(dir=self.workdir, prefix=label + "-"))
        return directory

    def has_plugin(self, name: str) -> bool:
        return name in self.registry

    def plugin(self, name: str):
        if name not in self.registry:
            raise Pending(f"尚未集成：{name}")
        return self.registry.get(name)


def _build_topspin(folder: Path) -> Path:
    from fixtures_gen.bruker_topspin import build_topspin_dataset

    return build_topspin_dataset(folder)


def _uv_builder():
    """The plugin generator for ``.uv`` samples, tolerant to its exact name."""
    try:
        module = importlib.import_module("fixtures_gen.agilent_chemstation")
    except ImportError as exc:
        raise Pending("缺少 fixtures_gen.agilent_chemstation") from exc
    for name in ("generate_uv_131", "build_uv_131", "generate_uv", "build_uv"):
        builder = getattr(module, name, None)
        if callable(builder):
            return builder
    raise Pending("fixtures_gen.agilent_chemstation 缺少 .uv 生成器")


def _materialize(builder, path: Path) -> Path:
    """Call a fixtures-gen builder that either takes a path or returns bytes."""
    parameters = [
        parameter
        for parameter in inspect.signature(builder).parameters.values()
        if parameter.default is parameter.empty
        and parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
    ]
    result = builder(path) if parameters else builder()
    if isinstance(result, (bytes, bytearray)):
        path.write_bytes(bytes(result))
    elif isinstance(result, tuple) and result and isinstance(result[0], (bytes, bytearray)):
        path.write_bytes(bytes(result[0]))
    elif isinstance(result, (str, Path)):
        return Path(result)
    return path


@contextlib.contextmanager
def _expect_unknown(registry: Registry, path: Path) -> Iterator[None]:
    try:
        registry.detect(path)
    except UnknownFormatError:
        yield
        return
    raise AssertionError(f"{path.name} 不应被认领，但 detect 返回成功")


def _read_ch(ctx: Context, data: bytes, name: str) -> Any:
    path = ctx.scratch("ch") / name
    path.write_bytes(data)
    assert ctx.registry.detect(path).name == AGILENT, f"{name} 未被 Agilent 认领"
    dataset = read_dataset(path, registry=ctx.registry)
    assert dataset.provenance.format_name == AGILENT, f"{name} provenance 不是 Agilent"
    return dataset


# ---------------------------------------------------------------------------
# A1 - .d is not stolen
# ---------------------------------------------------------------------------


@check("A1", "冲突与目录", "`.d` 不被 Agilent 抢走", "§0.2 / §3.3")
def check_a1(ctx: Context) -> str:
    plain = ctx.scratch("plain-d") / "regular.d"
    plain.write_text("not a dataset directory", encoding="utf-8")
    with _expect_unknown(ctx.registry, plain):
        pass

    detail = ["普通 .d 文件未被认领"]
    if ctx.has_plugin(BRUKER):
        folder = _build_topspin(ctx.scratch("bruker") / "sample.d")
        assert ctx.registry.detect(folder).name == BRUKER, "Bruker .d/ 归属被抢"
        detail.append("Bruker .d/ 仍归 bruker-topspin")
    else:
        detail.append("bruker-topspin 缺失，跳过目录归属断言（PENDING 依赖 A2）")

    if ctx.has_plugin(AGILENT):
        plugin = ctx.plugin(AGILENT)
        assert ".d" not in {extension.lower() for extension in plugin.extensions}, (
            "agilent-chemstation 不能声明 .d 扩展名"
        )
        assert plugin.supports_directories is True
        detail.append("Agilent 未声明 .d，且已开启目录支持")
    else:
        detail.append("agilent-chemstation 未集成，扩展名断言待集成后复核")

    return "；".join(detail)


# ---------------------------------------------------------------------------
# A2 - .ch type routing
# ---------------------------------------------------------------------------


@check("A2", ".ch 分流", "`.ch` 179/181/130/30 均路由到 Agilent", "§2.2-2.3 / §2.5")
def check_a2(ctx: Context) -> str:
    ctx.plugin(AGILENT)

    dataset = _read_ch(ctx, build_ch_179([float(index) for index in range(16)]), "FID1A.ch")
    assert dataset.n_points == 16, f"179 点数 {dataset.n_points} != 16"
    signal = dataset.signals[0]
    assert signal.x.unit == "min" and signal.x.is_increasing()
    assert list(signal.values) == [float(index) for index in range(16)]
    assert "179" in str(dataset.provenance.spec_revision)

    dataset = _read_ch(
        ctx, mutate_type_no(build_ch_179([float(index) for index in range(8)]), "181"), "FID1A.ch"
    )
    assert "181" in str(dataset.provenance.spec_revision)

    dataset = _read_ch(ctx, build_ch_segmented([[100, 100, 100, 100]] * 3), "DAD1A.ch")
    assert dataset.n_points == 12, f"130 点数 {dataset.n_points} != 12"
    assert list(dataset.signals[0].values) == [100.0] * 12
    assert "130" in str(dataset.provenance.spec_revision)

    dataset = _read_ch(
        ctx, mutate_type_no(build_ch_segmented([[50, 50, 50]] * 2), "30"), "DAD1A.ch"
    )
    assert "30" in str(dataset.provenance.spec_revision)

    return "179/181/130/30 均 detect→agilent 且可读"


# ---------------------------------------------------------------------------
# A3 - type 8 / 81 rejected
# ---------------------------------------------------------------------------


@check("A3", "8/81 拒绝", "`.ch` 类型 8/81 明确拒绝（解析数据体之前）", "§2.5")
def check_a3(ctx: Context) -> str:
    ctx.plugin(AGILENT)
    for type_no in ("8", "81"):
        data = mutate_type_no(build_ch_179([1.0, 2.0, 3.0, 4.0]), type_no)
        path = ctx.scratch("unsupported") / f"type-{type_no}.ch"
        path.write_bytes(data)
        try:
            read_dataset(path, registry=ctx.registry)
        except FormatError as exc:
            message = str(exc)
            lowered = message.lower()
            assert type_no in message or "8/81" in message, (
                f"{type_no} 错误信息未带类型号：{message}"
            )
            assert "not supported" in lowered or "csv" in lowered or "jcamp" in lowered, message
        else:
            raise AssertionError(f"类型 {type_no} 未被拒绝")
    return "8/81 均抛 FormatError 且给出导出建议"


# ---------------------------------------------------------------------------
# A4 - .uv is two-dimensional
# ---------------------------------------------------------------------------


@check("A4", ".uv 二维", "`.uv` 读成 (x, series) 二维信号", "§2.4 / §4.2")
def check_a4(ctx: Context) -> str:
    ctx.plugin(AGILENT)
    builder = _uv_builder()
    path = ctx.scratch("uv") / "DAD1.uv"
    _materialize(builder, path)

    assert ctx.registry.detect(path).name == AGILENT, ".uv 未被 Agilent 认领"
    dataset = read_dataset(path, registry=ctx.registry)
    signal = dataset.signals[0]
    assert signal.dims == ("x", "series"), f"dims={signal.dims}"
    assert signal.values.ndim == 2, f"ndim={signal.values.ndim}"
    assert signal.coords["x"].unit == "nm", f"x unit={signal.coords['x'].unit}"
    assert signal.coords["x"].is_increasing()
    assert signal.coords["series"].size == signal.values.shape[1]
    return f"dims={signal.dims}, shape={signal.values.shape}, x unit=nm"


# ---------------------------------------------------------------------------
# A5 - scaling outside the probe window, validated by the reader
# ---------------------------------------------------------------------------


@check("A5", "scaling 校验", "0x127C scaling 在 4096 窗口外且由 reader 校验", "§1.1 / §4.1")
def check_a5(ctx: Context) -> str:
    ctx.plugin(AGILENT)
    assert SCALING_OFFSET >= PROBE_WINDOW, "scaling 偏移必须在探测器窗口之外"

    good = build_ch_179([1.0, 2.0, 3.0], scaling=2.0)
    good_path = ctx.scratch("scaling-good") / "FID1A.ch"
    good_path.write_bytes(good)
    dataset = read_dataset(good_path, registry=ctx.registry)
    assert list(dataset.signals[0].values) == [2.0, 4.0, 6.0], "scaling 未按 y=raw*scaling 应用"

    broken = mutate_scaling(good, float("nan"))
    assert broken[:PROBE_WINDOW] == good[:PROBE_WINDOW], "0x127C 不应落在探测器窗口内"

    broken_path = ctx.scratch("scaling-bad") / "BROKEN.ch"
    broken_path.write_bytes(broken)
    try:
        read_dataset(broken_path, registry=ctx.registry)
    except FormatError as exc:
        return f"前 {PROBE_WINDOW} 字节一致；NaN scaling 由 reader 拒绝：{exc}"
    raise AssertionError("非有限 scaling 未被 reader 拒绝")


# ---------------------------------------------------------------------------
# A6 - .D/ directory + supports_files=False counterexample
# ---------------------------------------------------------------------------


@check("A6", ".D/ 目录", "`.D/` 目录识别与 supports_files=False 反例", "§3.2 / §3.3")
def check_a6(ctx: Context) -> str:
    ctx.plugin(AGILENT)

    folder = ctx.scratch("dot-d") / "sample.D"
    folder.mkdir()
    (folder / "FID1A.ch").write_bytes(build_ch_179([1.0, 2.0, 3.0, 4.0]))
    (folder / "DAD1A.ch").write_bytes(build_ch_segmented([[10, 10, 10, 10]] * 2))
    assert ctx.registry.detect(folder).name == AGILENT, ".D/ 未被 Agilent 认领"
    dataset = read_dataset(folder, registry=ctx.registry)
    assert dataset.provenance.format_name == AGILENT
    assert len(dataset.signals) >= 2, f"期望多 Signal，实际 {len(dataset.signals)}"

    empty = ctx.scratch("empty-d") / "sample.D"
    empty.mkdir()
    with _expect_unknown(ctx.registry, empty):
        pass

    only_ms = ctx.scratch("ms-d") / "sample.D"
    only_ms.mkdir()
    (only_ms / "scan.ms").write_bytes(b"\x00" * 16)
    with _expect_unknown(ctx.registry, only_ms):
        pass

    detail = [f".D/ → {len(dataset.signals)} 条 Signal", "空 .D/ 与仅 .ms 均 Unknown"]

    if ctx.has_plugin(BRUKER):
        plugin = ctx.plugin(BRUKER)
        assert plugin.supports_files is False, "bruker-topspin 应为目录专用"
        plain = ctx.scratch("counterexample") / "regular.d"
        plain.write_text("a plain file, not a .d directory", encoding="utf-8")
        with _expect_unknown(Registry([plugin]), plain):
            pass
        detail.append("supports_files=False 反例：普通 .d 不被 bruker 认领")

    return "；".join(detail)


# ---------------------------------------------------------------------------
# G1-G3 - regression gates
# ---------------------------------------------------------------------------


def _run(command: list[str], ctx: Context) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ctx.root,
        capture_output=True,
        text=True,
        check=False,
    )


@check("G1", "回归", "default 测试零回归（uv run pytest）", regression=True)
def check_g1(ctx: Context) -> str:
    result = _run(["uv", "run", "pytest", "-q"], ctx)
    if result.returncode != 0:
        raise AssertionError((result.stdout + result.stderr)[-2000:])
    return result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "pytest ok"


@check("G2", "回归", "ruff check 通过", regression=True)
def check_g2(ctx: Context) -> str:
    result = _run(["uv", "run", "ruff", "check", "."], ctx)
    if result.returncode != 0:
        raise AssertionError((result.stdout + result.stderr)[-2000:])
    return "ruff check ok"


@check("G3", "回归", "ruff format --check 通过", regression=True)
def check_g3(ctx: Context) -> str:
    result = _run(["uv", "run", "ruff", "format", "--check", "."], ctx)
    if result.returncode != 0:
        raise AssertionError((result.stdout + result.stderr)[-2000:])
    return result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "format ok"


# ---------------------------------------------------------------------------
# runner
# ---------------------------------------------------------------------------


@dataclass
class Result:
    check: Check
    status: str
    detail: str = ""


def _execute(checks: list[Check], ctx: Context) -> list[Result]:
    results: list[Result] = []
    for item in checks:
        try:
            detail = item.run(ctx)
        except Pending as exc:
            results.append(Result(item, PENDING, str(exc)))
        except Skipped as exc:
            results.append(Result(item, SKIP, str(exc)))
        except AssertionError as exc:
            results.append(Result(item, FAIL, str(exc)))
        except Exception as exc:  # pragma: no cover - unexpected reader crash
            results.append(Result(item, FAIL, f"{type(exc).__name__}: {exc}"))
        else:
            results.append(Result(item, PASS, detail))
    return results


def _report(results: list[Result], verbose: bool) -> dict[str, int]:
    counts = {status: 0 for status in (PASS, FAIL, PENDING, SKIP)}
    for result in results:
        counts[result.status] += 1

    order = [group for group in GROUP_ORDER if any(r.check.group == group for r in results)]
    for group in order:
        print(f"\n[{group}]")
        for result in results:
            if result.check.group != group:
                continue
            shown = verbose or result.status in (FAIL, PENDING, SKIP)
            line = f"  {result.status:<7} {result.check.check_id}  {result.check.title}"
            if shown and result.detail:
                line += f"\n          {result.detail}"
            print(line)

    print(
        "\nsummary: "
        f"{counts[PASS]} passed, {counts[FAIL]} failed, "
        f"{counts[PENDING]} pending, {counts[SKIP]} skipped"
    )
    return counts


def _write_json(path: Path, results: list[Result], counts: dict[str, int], root: Path) -> None:
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "registry": {"plugins": len(default_registry().all())},
        "summary": counts,
        "checks": [
            {
                "id": result.check.check_id,
                "group": result.check.group,
                "title": result.check.title,
                "acceptance": result.check.acceptance,
                "status": result.status,
                "detail": result.detail,
            }
            for result in results
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_1_2_0.py",
        description="spectra-io 1.2.0 batch 1 (Agilent ChemStation) acceptance runner",
    )
    parser.add_argument("--list", action="store_true", help="list the checks and exit")
    parser.add_argument("--only", default="", help="comma separated check ids, e.g. A2,A3")
    parser.add_argument("--strict", action="store_true", help="treat PENDING as not accepted")
    parser.add_argument("--regression", action="store_true", help="also run pytest and ruff")
    parser.add_argument("--verbose", action="store_true", help="print every check detail")
    parser.add_argument("--json", dest="json_path", default="", help="write the result as JSON")
    parser.add_argument("--keep", action="store_true", help="keep the temporary work directory")
    args = parser.parse_args(argv)

    if args.list:
        for item in CHECKS:
            mark = " (regression)" if item.regression else ""
            print(f"{item.check_id:<4} {item.group:<12} {item.title}{mark}")
        return 0

    selected = [item for item in CHECKS if not item.regression or args.regression]
    if args.only:
        wanted = {part.strip().upper() for part in args.only.split(",") if part.strip()}
        selected = [item for item in selected if item.check_id in wanted]
        if not selected:
            print(f"没有匹配的检查：{args.only}", file=sys.stderr)
            return 1

    workdir = Path(tempfile.mkdtemp(prefix="check-1.2.0-"))
    ctx = Context(root=ROOT, workdir=workdir, registry=default_registry())
    print(f"\nspectra-io 1.2.0 acceptance\nrepository: {ROOT}\nworkdir: {workdir}")
    try:
        results = _execute(selected, ctx)
        counts = _report(results, args.verbose)
        if args.json_path:
            _write_json(Path(args.json_path), results, counts, ROOT)
    finally:
        if args.keep:
            print(f"kept workdir: {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)

    if counts[FAIL]:
        return 1
    if args.strict and counts[PENDING]:
        print("strict: PENDING 视为未通过，见上文", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
