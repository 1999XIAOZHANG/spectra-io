#!/usr/bin/env python3
"""spectra-io 1.1.0 acceptance runner.

Encodes the hard acceptance items of ``v1.1/base/acceptance.md`` as executable
checks, so the release gate is a command instead of a manual reading:

* D1-D7  directory input contract (plugin API v2)
* N1-N6  NMR time-domain ``fid`` role
* E1-E9  ENVI cube + ERDAS LAN
* X1-X3  XRD content detection (``xrd-ascii``, ``xrdml``)
* V1-V7  VIAVI MicroNIR ``.sam`` (L1 + experimental)
* C1-C2  catalogue closure and the regenerated support matrix
* G1-G3  regression gates (pytest + ruff), only with ``--regression``

A check whose deliverable is not integrated yet reports PENDING instead of
failing, so the same script is useful before and after the batch merge. The
final gate is ``--strict``: PENDING then counts as not accepted (exit code 2).

The runner never writes into the repository: fixtures and rewritten cubes go to
a temporary directory.

Usage::

    uv run python tools/acceptance/check_1_1_0.py
    uv run python tools/acceptance/check_1_1_0.py --strict --regression
    uv run python tools/acceptance/check_1_1_0.py --list
    uv run python tools/acceptance/check_1_1_0.py --only E1,E2 --json /tmp/acceptance.json
"""

# ruff: noqa: E402  (the source-tree bootstrap below must run before the imports)
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import inspect
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def _bootstrap() -> None:
    """Put the workspace source roots on sys.path when the venv is not active."""
    roots = [
        ROOT / "packages" / "core" / "src",
        ROOT / "packages" / "cli" / "src",
        ROOT / "tools" / "fixtures-gen" / "src",
    ]
    roots.extend(sorted((ROOT / "packages" / "formats").glob("*/*/src")))
    roots.extend(sorted((ROOT / "packages" / "bundles").glob("*/src")))
    for root in reversed(roots):
        if root.is_dir() and str(root) not in sys.path:
            sys.path.insert(0, str(root))


_bootstrap()

import numpy as np
from spectra_io import (
    PRIORITY_VENDOR_DETECTOR,
    AmbiguousFormatError,
    Dataset,
    FormatError,
    FormatPlugin,
    FormatRejection,
    KnownButRejectedError,
    MissingDependencyError,
    PluginError,
    Registry,
    UnknownFormatError,
    default_registry,
    read_dataset,
)

try:  # fixtures-gen is a workspace member; a bare checkout still gets messages
    from fixtures_gen import GENERATORS as FIXTURE_GENERATORS
except Exception:  # pragma: no cover - only on a broken checkout
    FIXTURE_GENERATORS = {}

PASS = "PASS"
FAIL = "FAIL"
PENDING = "PENDING"
SKIP = "SKIP"

#: Check groups in report order.
GROUP_ORDER = (
    "目录契约",
    "NMR fid role",
    "ENVI 立方体",
    "XRD 内容探测",
    "VIAVI .sam",
    "catalogue / 矩阵",
    "回归",
)

#: The NMR plugins that consume the directory contract.
NMR_KEYS = ("bruker-topspin", "agilent-varian-nmr")

#: The catalogue keys 1.1.0 promises to close as implemented.
CATALOGUE_KEYS = (
    "envi-cube",
    "erdas-lan",
    "xrd-ascii",
    "xrdml",
    "vamas-xps",
    "bruker-topspin",
    "agilent-varian-nmr",
    "viavi-micronir-sam",
)


class Pending(Exception):
    """A deliverable this check depends on has not been integrated yet."""


class Skipped(Exception):
    """The current environment cannot run this check (usually a missing extra)."""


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
    generators: dict[str, Callable[..., Any]]
    cache: dict[str, Any] = field(default_factory=dict)

    def scratch(self, label: str) -> Path:
        """A throw-away directory for one check."""
        return Path(tempfile.mkdtemp(dir=self.workdir, prefix=_slug(label) + "-"))

    def has_plugin(self, *names: str) -> bool:
        return any(name in self.registry for name in names)

    def plugin(self, *names: str) -> FormatPlugin:
        for name in names:
            if name in self.registry:
                return self.registry.get(name)
        raise Pending("尚未集成：" + " / ".join(names))

    def generate(self, key: str, path: Path) -> Path:
        """Write the synthetic fixture of ``key`` and return its path."""
        generator = self.generators.get(key)
        if generator is None:
            raise Pending(f"缺少 fixtures 生成器：{key}")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            generator(path)
        except MissingDependencyError as exc:
            raise Skipped(str(exc)) from exc
        return path


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "case"


def _probe_dataset() -> Dataset:
    """A tiny in-memory dataset for API probes."""
    return Dataset.from_arrays([0.0, 1.0], [1.0, 2.0])


def _find_metadata(dataset: Dataset, name: str) -> Any:
    """Find a metadata value by leaf name, at any nesting level."""
    sentinel = object()

    def walk(node: dict[str, Any]) -> Any:
        for key, value in node.items():
            label = str(key)
            if label == name or label.endswith("." + name):
                return value
            if isinstance(value, dict):
                found = walk(value)
                if found is not sentinel:
                    return found
        return sentinel

    found = walk(dataset.metadata)
    return None if found is sentinel else found


# ---------------------------------------------------------------------------
# ENVI / ERDAS helpers
# ---------------------------------------------------------------------------

#: ENVI ``data type`` -> numpy scalar code.
ENVI_DTYPES = {1: "u1", 2: "i2", 3: "i4", 4: "f4", 5: "f8", 12: "u2"}

_ENVI_ENTRY = re.compile(r"^\s*([A-Za-z][\w ]*?)\s*=\s*(.*)$")


def _parse_envi_header(text: str) -> dict[str, str]:
    """Parse the flat key/value ENVI header into a lower-case mapping."""
    entries: dict[str, str] = {}
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = _ENVI_ENTRY.match(lines[index])
        index += 1
        if match is None:
            continue
        key = match.group(1).strip().lower()
        value = match.group(2).strip()
        if value.startswith("{") and "}" not in value:
            parts = [value]
            while index < len(lines):
                parts.append(lines[index].strip())
                closed = "}" in lines[index]
                index += 1
                if closed:
                    break
            value = " ".join(parts)
        entries[key] = value
    return entries


def _header_scalar(header: dict[str, str], key: str, default: str | None = None) -> str:
    value = header.get(key, default)
    if value is None:
        raise AssertionError(f"ENVI 头缺少 {key!r}")
    return value.strip().strip("{}").strip()


def _set_header_scalar(text: str, key: str, value: str) -> str:
    """Rewrite one single-line header entry."""
    pattern = re.compile(r"(?im)^\s*" + re.escape(key) + r"\s*=\s*.*$")
    updated, replacements = pattern.subn(f"{key} = {value}", text)
    assert replacements == 1, f"无法改写 ENVI 头的 {key!r} 行"
    return updated


def _header_path(path: Path) -> Path:
    return path.with_suffix(".hdr")


def _encode_cube(
    values: np.ndarray,
    dtype_code: int,
    interleave: str,
    byte_order: int,
) -> bytes:
    """Encode a (row, col, band) cube in one ENVI interleave."""
    code = ENVI_DTYPES.get(dtype_code)
    assert code is not None, f"不支持的 ENVI data type：{dtype_code}"
    dtype = np.dtype(code).newbyteorder("<" if byte_order == 0 else ">")
    if interleave == "bsq":
        ordered = np.transpose(values, (2, 0, 1))
    elif interleave == "bil":
        ordered = np.transpose(values, (0, 2, 1))
    elif interleave == "bip":
        ordered = values
    else:  # pragma: no cover - guarded by the callers
        raise AssertionError(f"未知交错：{interleave}")
    return np.ascontiguousarray(ordered.astype(dtype)).tobytes()


def _write_envi_cube(
    directory: Path,
    stem: str,
    values: np.ndarray,
    *,
    dtype_code: int = 4,
    interleave: str = "bsq",
    byte_order: int = 0,
    wavelength: Iterable[float] | None = None,
    suffix: str = ".dat",
) -> Path:
    """Write a minimal, spec-shaped ENVI cube plus its ``.hdr``."""
    rows, cols, bands = values.shape
    header = [
        "ENVI\n",
        "description = {synthetic acceptance cube}\n",
        f"samples = {cols}\n",
        f"lines = {rows}\n",
        f"bands = {bands}\n",
        "header offset = 0\n",
        "file type = ENVI Standard\n",
        f"data type = {dtype_code}\n",
        f"interleave = {{ {interleave} }}\n",
        f"byte order = {byte_order}\n",
    ]
    if wavelength is not None:
        listed = ", ".join(f"{float(value):.6g}" for value in wavelength)
        header.append("wavelength = {\n  " + listed + "}\n")
        header.append("wavelength units = Nanometers\n")
    path = directory / (stem + suffix)
    _header_path(path).write_text("".join(header), encoding="utf-8", newline="\n")
    path.write_bytes(_encode_cube(values, dtype_code, interleave, byte_order))
    return path


def _clone_cube_with_interleave(
    source: Path,
    directory: Path,
    interleave: str,
    values: np.ndarray,
    dtype_code: int,
    byte_order: int,
) -> Path:
    """Keep the original header, but re-encode the payload interleave."""
    text = _header_path(source).read_text(encoding="utf-8", errors="replace")
    header = _set_header_scalar(text, "interleave", f"{{ {interleave} }}")
    target = directory / (f"cube-{interleave}{source.suffix}")
    _header_path(target).write_text(header, encoding="utf-8", newline="\n")
    target.write_bytes(_encode_cube(values, dtype_code, interleave, byte_order))
    return target


def _write_lan(path: Path, values: np.ndarray) -> None:
    """Write an ERDAS LAN cube: ``HEAD74`` + 128 byte header, uint16 BIL.

    The layout follows the acceptance sheet: band count at offset 8, rows at 16
    and columns at 20 as little-endian u32, payload in band-interleaved-by-line
    order.
    """
    rows, cols, bands = values.shape
    header = bytearray(128)
    header[0:6] = b"HEAD74"
    struct.pack_into("<I", header, 8, bands)
    struct.pack_into("<I", header, 16, rows)
    struct.pack_into("<I", header, 20, cols)
    payload = np.transpose(values, (0, 2, 1)).astype("<u2")
    path.write_bytes(bytes(header) + payload.tobytes())


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


def _nmr_dataset(ctx: Context) -> tuple[FormatPlugin, Dataset]:
    if "nmr" in ctx.cache:
        return ctx.cache["nmr"]
    plugin = ctx.plugin(*NMR_KEYS)
    suffix = plugin.extensions[0] if plugin.extensions else ""
    path = ctx.generate(plugin.name, ctx.scratch("nmr") / ("sample" + suffix))
    dataset = read_dataset(path, registry=ctx.registry)
    ctx.cache["nmr"] = (plugin, dataset)
    return plugin, dataset


def _envi_cube(ctx: Context) -> tuple[FormatPlugin, Path]:
    if "envi-cube" in ctx.cache:
        return ctx.cache["envi-cube"]
    plugin = ctx.plugin("envi-cube")
    suffix = plugin.extensions[0] if plugin.extensions else ".dat"
    path = ctx.generate(plugin.name, ctx.scratch("envi") / ("cube" + suffix))
    ctx.cache["envi-cube"] = (plugin, path)
    return plugin, path


def _envi_dataset(ctx: Context) -> tuple[FormatPlugin, Path, Dataset]:
    if "envi-dataset" in ctx.cache:
        return ctx.cache["envi-dataset"]
    plugin, path = _envi_cube(ctx)
    dataset = read_dataset(path, registry=ctx.registry)
    ctx.cache["envi-dataset"] = (plugin, path, dataset)
    return plugin, path, dataset


def _sam_dataset(ctx: Context) -> tuple[FormatPlugin, Path, Dataset]:
    if "sam" in ctx.cache:
        return ctx.cache["sam"]
    plugin = ctx.plugin("viavi-micronir-sam")
    suffix = plugin.extensions[0] if plugin.extensions else ".sam"
    path = ctx.generate(plugin.name, ctx.scratch("sam") / ("sample" + suffix))
    dataset = read_dataset(path, registry=ctx.registry)
    ctx.cache["sam"] = (plugin, path, dataset)
    return plugin, path, dataset


# ---------------------------------------------------------------------------
# D. Directory input contract
# ---------------------------------------------------------------------------


@check("D1", "目录契约", "v1 插件行为不变：自有 fixture 仍由自己识别并读出", "D1")
def check_d1(ctx: Context) -> str:
    candidates = [
        plugin
        for plugin in ctx.registry.all()
        if plugin.name in ctx.generators
        and (plugin.magic or plugin.detector or plugin.container or plugin.supports_directories)
    ]
    if not candidates:
        raise Pending("没有可用的 fixture 生成器")
    verified: list[str] = []
    skipped: list[str] = []
    for plugin in candidates:
        suffix = plugin.extensions[0] if plugin.extensions else ".bin"
        path = ctx.scratch("d1-" + plugin.name) / ("sample" + suffix)
        try:
            ctx.generate(plugin.name, path)
        except Skipped:
            skipped.append(plugin.name)
            continue
        detected = ctx.registry.detect(path)
        assert detected.name == plugin.name, f"{plugin.name}: fixture 被 {detected.name} 认领"
        if plugin.supports_directories:
            continue
        try:
            dataset = read_dataset(path, registry=ctx.registry)
        except MissingDependencyError:
            skipped.append(plugin.name)
            continue
        assert dataset.provenance is not None, f"{plugin.name}: 缺少 provenance"
        assert dataset.provenance.format_name == plugin.name, (
            f"{plugin.name}: provenance 写成 {dataset.provenance.format_name}"
        )
        verified.append(plugin.name)
    return f"{len(verified)} 个插件回读通过，{len(skipped)} 个跳过"


@check("D2", "目录契约", "v1 插件声明目录字段会被拒绝", "D2")
def check_d2(ctx: Context) -> str:
    plugin = FormatPlugin(
        name="acceptance-v1-directory",
        vendor="Acceptance",
        extensions=(".d",),
        reader=lambda path: _probe_dataset(),
        api_version=1,
        supports_directories=True,
        directory_entries=("acqus",),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    try:
        Registry([plugin])
    except PluginError as exc:
        assert "api_version=2" in str(exc), str(exc)
        return str(exc)
    raise AssertionError("API v1 插件声明 supports_directories 后仍被注册")


@check("D3", "目录契约", "未 opt-in 的插件永不参与目录判定", "D3")
def check_d3(ctx: Context) -> str:
    plugin = FormatPlugin(
        name="acceptance-file-only",
        vendor="Acceptance",
        extensions=(".d",),
        reader=lambda path: _probe_dataset(),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    folder = ctx.scratch("d3") / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("##TITLE= demo\n", encoding="utf-8")
    try:
        Registry([plugin]).detect(folder)
    except UnknownFormatError:
        return "文件插件未认领目录"
    raise AssertionError("未声明 supports_directories 的插件认领了目录")


@check("D4", "目录契约", "supports_files=False 的目录插件不抢同名普通文件", "D4")
def check_d4(ctx: Context) -> str:
    plugin = FormatPlugin(
        name="acceptance-directory-only",
        vendor="Acceptance",
        extensions=(".d",),
        reader=lambda path: _probe_dataset(),
        supports_directories=True,
        supports_files=False,
        directory_entries=("acqus",),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    path = ctx.scratch("d4") / "sample.d"
    path.write_text("acqus", encoding="utf-8")
    try:
        Registry([plugin]).detect(path)
    except UnknownFormatError:
        return "普通文件未被目录插件认领"
    raise AssertionError("supports_files=False 的插件认领了普通文件")


@check("D5", "目录契约", "布局声明可表达必需 / 择一 / 嵌套", "D5")
def check_d5(ctx: Context) -> str:
    base = ctx.scratch("d5")

    required_dir = base / "required.d"
    required_dir.mkdir()
    (required_dir / "acqus").write_text("x", encoding="utf-8")
    (required_dir / "fid").write_bytes(b"\x00")
    required = FormatPlugin(
        name="acceptance-required",
        vendor="Acceptance",
        extensions=(".d",),
        reader=lambda path: _probe_dataset(),
        supports_directories=True,
        supports_files=False,
        directory_entries=("acqus", "fid"),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    assert Registry([required]).detect(required_dir).name == required.name

    alternative_dir = base / "alternative.d"
    alternative_dir.mkdir()
    (alternative_dir / "acqus").write_text("x", encoding="utf-8")
    (alternative_dir / "ser").write_bytes(b"\x00")
    alternative = FormatPlugin(
        name="acceptance-alternative",
        vendor="Acceptance",
        extensions=(".d",),
        reader=lambda path: _probe_dataset(),
        supports_directories=True,
        supports_files=False,
        directory_entries=("acqus", ("fid", "ser")),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    assert Registry([alternative]).detect(alternative_dir).name == alternative.name

    nested_dir = base / "nested.raw"
    (nested_dir / "pdata" / "1").mkdir(parents=True)
    (nested_dir / "pdata" / "1" / "1r").write_bytes(b"\x00")
    nested = FormatPlugin(
        name="acceptance-nested",
        vendor="Acceptance",
        extensions=(".raw",),
        reader=lambda path: _probe_dataset(),
        supports_directories=True,
        supports_files=False,
        directory_detector=lambda facts: (facts.path / "pdata" / "1" / "1r").exists(),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    assert Registry([nested]).detect(nested_dir).name == nested.name

    empty_dir = base / "empty"
    empty_dir.mkdir()
    try:
        Registry([required]).detect(empty_dir)
    except UnknownFormatError:
        return "必需 / 择一 / 嵌套三种布局均可用"
    raise AssertionError("缺少必需条目时仍认领目录")


@check("D6", "目录契约", "目录路径同样报歧义与拒绝", "D6")
def check_d6(ctx: Context) -> str:
    folder = ctx.scratch("d6") / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("x", encoding="utf-8")

    def build(name: str) -> FormatPlugin:
        return FormatPlugin(
            name=name,
            vendor="Acceptance",
            extensions=(".d",),
            reader=lambda path: _probe_dataset(),
            supports_directories=True,
            supports_files=False,
            directory_entries=("acqus",),
            priority=PRIORITY_VENDOR_DETECTOR,
        )

    try:
        Registry([build("acceptance-one"), build("acceptance-two")]).detect(folder)
    except AmbiguousFormatError as exc:
        assert set(exc.candidates) == {"acceptance-one", "acceptance-two"}, exc.candidates
    else:
        raise AssertionError("同分目录没有抛 AmbiguousFormatError")

    rejected = ctx.scratch("d6-rejection") / "sample.raw"
    rejected.mkdir()
    (rejected / "payload.bin").write_bytes(b"\x00")
    rejection = FormatRejection(
        name="acceptance-vendor-raw",
        vendor="Acceptance",
        reason="厂商目录格式未公开。",
        suggestion="在仪器软件里导出 CSV。",
        supports_directories=True,
        directory_entries=("payload.bin",),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    try:
        Registry(rejections=[rejection]).detect(rejected)
    except KnownButRejectedError as exc:
        assert exc.format_name == "acceptance-vendor-raw"
        assert "CSV" in exc.suggestion
        return "歧义与拒绝在目录路径均生效"
    raise AssertionError("目录拒绝未抛 KnownButRejectedError")


@check("D7", "目录契约", "read_dataset 与 CLI 五个子命令都接受目录", "D7")
def check_d7(ctx: Context) -> str:
    received: list[Path] = []

    def reader(path: Path) -> Dataset:
        received.append(path)
        return _probe_dataset()

    plugin = FormatPlugin(
        name="acceptance-api",
        vendor="Acceptance",
        extensions=(".d",),
        reader=reader,
        supports_directories=True,
        supports_files=False,
        directory_entries=("acqus",),
        priority=PRIORITY_VENDOR_DETECTOR,
    )
    folder = ctx.scratch("d7") / "sample.d"
    folder.mkdir()
    (folder / "acqus").write_text("x", encoding="utf-8")

    registry = Registry([plugin])
    dataset = read_dataset(folder, registry=registry)
    assert received and isinstance(received[0], Path), "reader 必须收到 pathlib.Path"
    assert dataset.provenance is not None
    assert dataset.provenance.source_path == str(folder)

    parameters = list(inspect.signature(read_dataset).parameters)
    assert parameters[:3] == ["path", "format", "registry"], parameters

    from spectra_io_cli.main import main as cli

    # The CLI resolves through the process-wide registry, so lend it the probe
    # plugin for the duration of the subcommand checks.
    shared = default_registry()
    lent = "acceptance-api" not in shared
    if lent:
        shared.register(plugin)
    try:
        out = folder.parent / "export.csv"
        invocations = [
            ["info", str(folder)],
            ["inspect", str(folder)],
            ["read", str(folder)],
            ["export", str(folder), "--to", "csv", "--out", str(out)],
            ["convert", str(folder), str(folder.parent / "converted.csv")],
        ]
        for argv in invocations:
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = cli(argv)
            assert code == 0, f"CLI {argv[0]} 返回 {code}: {stderr.getvalue().strip()}"
            assert "Traceback" not in stderr.getvalue(), f"CLI {argv[0]} 打印了 traceback"
    finally:
        if lent:
            shared.unregister(plugin.name)
    return f"5 个子命令通过；reader 收到 {type(received[0]).__name__}"


# ---------------------------------------------------------------------------
# N. NMR time-domain role
# ---------------------------------------------------------------------------


@check("N1", "NMR fid role", "ROLE_FID / ROLE_TIME_DOMAIN 常量已导出", "N1")
def check_n1(ctx: Context) -> str:
    import spectra_io as core

    role_fid = getattr(core, "ROLE_FID", None)
    role_time = getattr(core, "ROLE_TIME_DOMAIN", None)
    if role_fid is None or role_time is None:
        if ctx.has_plugin(*NMR_KEYS):
            raise AssertionError("NMR 插件已集成，但 ROLE_FID / ROLE_TIME_DOMAIN 未导出")
        raise Pending("ROLE_FID / ROLE_TIME_DOMAIN 尚未加入核心")
    assert role_fid == "fid", role_fid
    assert role_time == "time_domain", role_time
    assert "ROLE_FID" in core.__all__, "ROLE_FID 未进 __all__"
    assert "ROLE_TIME_DOMAIN" in core.__all__, "ROLE_TIME_DOMAIN 未进 __all__"
    return f"{role_fid!r} / {role_time!r}"


@check("N2", "NMR fid role", "时域信号 role=fid、轴单位 s、轴升序", "N2")
def check_n2(ctx: Context) -> str:
    role_fid = getattr(__import__("spectra_io"), "ROLE_FID", None)
    if role_fid is None:
        raise Pending("ROLE_FID 尚未加入核心")
    plugin, dataset = _nmr_dataset(ctx)
    try:
        fid = dataset.get_signal(role=role_fid)
    except KeyError as exc:
        raise AssertionError(
            f"{plugin.name}: 没有 role={role_fid!r} 的信号；roles={dataset.roles}"
        ) from exc
    assert fid.x.unit == "s", f"FID 轴单位是 {fid.x.unit!r}，应为 's'"
    assert fid.x.is_increasing(), "FID 轴不是升序"
    assert fid.role == role_fid
    return f"{plugin.name}: role={fid.role} unit={fid.x.unit} points={fid.n_points}"


@check("N3", "NMR fid role", "处理后谱保持 role=sample、单位 ppm / Hz", "N3")
def check_n3(ctx: Context) -> str:
    plugin, dataset = _nmr_dataset(ctx)
    processed = [signal for signal in dataset.signals if signal.role == "sample"]
    assert processed, f"{plugin.name}: 没有 role='sample' 的处理后谱；roles={dataset.roles}"
    units = {signal.x.unit for signal in processed}
    assert units & {"ppm", "Hz"}, f"{plugin.name}: 处理后谱单位是 {units}，应为 ppm 或 Hz"
    return f"{plugin.name}: units={sorted(unit for unit in units if unit)}"


@check("N4", "NMR fid role", "不得用 unknown + 单位推断 FID", "N4")
def check_n4(ctx: Context) -> str:
    plugin, dataset = _nmr_dataset(ctx)
    disguised = [
        signal
        for signal in dataset.signals
        if signal.role == "unknown" and (signal.x.unit or "").lower() == "s"
    ]
    assert not disguised, f"{plugin.name}: FID 被塞进 role='unknown'（单位 {disguised[0].x.unit}）"
    return "没有 role=unknown 的时域信号"


@check("N5", "NMR fid role", "role 选择器与 to_table 的 role 列可用", "N5")
def check_n5(ctx: Context) -> str:
    role_fid = getattr(__import__("spectra_io"), "ROLE_FID", None)
    if role_fid is None:
        raise Pending("ROLE_FID 尚未加入核心")
    plugin, dataset = _nmr_dataset(ctx)
    assert dataset.get_signal(role=role_fid).role == role_fid
    selected = dataset.select(0, signal=role_fid)
    assert selected.primary.role == role_fid, selected.primary.role
    table = dataset.to_table()
    assert "role" in table, f"N5 要求 to_table() 带 role 列；现有列 {sorted(table)}"
    return f"{plugin.name}: get_signal / select / to_table 均可用"


@check("N6", "NMR fid role", "data-model 文档与 model.py 列出新 role", "N6")
def check_n6(ctx: Context) -> str:
    import spectra_io as core

    if getattr(core, "ROLE_FID", None) is None and not ctx.has_plugin(*NMR_KEYS):
        raise Pending("NMR role 尚未集成")
    targets = [
        ctx.root / "docs" / "architecture" / "data-model.md",
        ctx.root / "packages" / "core" / "src" / "spectra_io" / "model.py",
    ]
    for path in targets:
        assert path.exists(), f"缺少 {path}"
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "fid" in text.lower(), f"{path.name} 未列出 fid role"
        assert "time_domain" in text, f"{path.name} 未列出 time_domain"
    return "两处文档均已同步"


# ---------------------------------------------------------------------------
# E. ENVI cube + ERDAS LAN
# ---------------------------------------------------------------------------


@check("E1", "ENVI 立方体", "BSQ / BIL / BIP 三种交错读出相同的 values", "E1")
def check_e1(ctx: Context) -> str:
    plugin, path, dataset = _envi_dataset(ctx)
    canonical = np.asarray(dataset.primary.values)
    assert canonical.ndim == 3, f"{plugin.name}: 立方体不是 3 维（{canonical.shape}）"
    header = _parse_envi_header(_header_path(path).read_text(encoding="utf-8", errors="replace"))
    dtype_code = int(_header_scalar(header, "data type", "4"))
    byte_order = int(_header_scalar(header, "byte order", "0"))
    for interleave in ("bsq", "bil", "bip"):
        target = _clone_cube_with_interleave(
            path,
            ctx.scratch("e1-" + interleave),
            interleave,
            canonical,
            dtype_code,
            byte_order,
        )
        other = read_dataset(target, registry=ctx.registry)
        np.testing.assert_array_equal(
            other.primary.values,
            canonical,
            err_msg=f"{interleave} 与 {plugin.name} 原始交错不一致",
        )
    return f"bsq/bil/bip 一致，shape={canonical.shape}"


@check("E2", "ENVI 立方体", "data type 1/2/3/4/5/12 与大小端均可读", "E2")
def check_e2(ctx: Context) -> str:
    ctx.plugin("envi-cube")
    values = np.arange(24, dtype=np.float64).reshape(3, 2, 4)
    checked: list[str] = []
    for dtype_code in (1, 2, 3, 4, 5, 12):
        for byte_order in (0, 1):
            path = _write_envi_cube(
                ctx.scratch(f"e2-{dtype_code}-{byte_order}"),
                "cube",
                values,
                dtype_code=dtype_code,
                interleave="bip",
                byte_order=byte_order,
                wavelength=[400.0 + 10.0 * index for index in range(4)],
            )
            dataset = read_dataset(path, registry=ctx.registry)
            np.testing.assert_array_equal(
                dataset.primary.values,
                values,
                err_msg=f"data type={dtype_code} byte order={byte_order}",
            )
            checked.append(f"{dtype_code}/{byte_order}")
    return "通过 " + ", ".join(checked)


@check("E3", "ENVI 立方体", "立方体是单条 3 维 Signal，coords 齐全", "E3")
def check_e3(ctx: Context) -> str:
    plugin, path, dataset = _envi_dataset(ctx)
    signal = dataset.primary
    assert signal.ndim == 3, f"{plugin.name}: ndim={signal.ndim}"
    assert len(signal.dims) == 3, signal.dims
    assert set(signal.coords) == set(signal.dims), "coords 与 dims 不一致"
    assert signal.axis_dim == signal.dims[-1], f"轴维 {signal.axis_dim!r} 不在末尾：{signal.dims}"
    assert dataset.x is signal.coords[signal.axis_dim], "dataset.x 不是轴的坐标"
    return f"dims={signal.dims} shape={signal.shape}"


@check("E4", "ENVI 立方体", "不把立方体拉成逐像元 record", "E4")
def check_e4(ctx: Context) -> str:
    plugin, path, dataset = _envi_dataset(ctx)
    assert len(dataset.signals) == 1, f"{plugin.name}: signals={len(dataset.signals)}"
    return f"signals=1 shape={dataset.primary.shape}"


@check("E5", "ENVI 立方体", "缺 .hdr 抛 FormatError 并提示头文件", "E5")
def check_e5(ctx: Context) -> str:
    plugin, path, dataset = _envi_dataset(ctx)
    dat = ctx.scratch("e5") / ("cube" + path.suffix)
    shutil.copyfile(path, dat)
    assert not _header_path(dat).exists()
    try:
        read_dataset(dat, registry=ctx.registry)
    except FormatError as exc:
        text = str(exc).lower()
        assert "hdr" in text or "header" in text, f"{plugin.name}: 报错未提示缺少头文件：{exc}"
        return str(exc)
    except UnknownFormatError as exc:
        raise AssertionError(
            f"{plugin.name}: 缺 .hdr 时抛 UnknownFormatError，验收要求 FormatError：{exc}"
        ) from exc
    raise AssertionError(f"{plugin.name}: 缺 .hdr 仍读取成功")


@check("E6", "ENVI 立方体", "无 wavelength 时降级为波段索引", "E6")
def check_e6(ctx: Context) -> str:
    ctx.plugin("envi-cube")
    values = np.arange(12, dtype=np.float64).reshape(2, 3, 2)
    path = _write_envi_cube(
        ctx.scratch("e6"),
        "cube",
        values,
        dtype_code=4,
        interleave="bsq",
        byte_order=0,
        wavelength=None,
    )
    dataset = read_dataset(path, registry=ctx.registry)
    np.testing.assert_array_equal(dataset.x.values, np.arange(2, dtype=np.float64))
    source = _find_metadata(dataset, "wavelength_source")
    assert source == "band_index", f"metadata wavelength_source={source!r}"
    return "x=0..n-1，wavelength_source=band_index"


@check("E7", "ENVI 立方体", "ERDAS LAN：145x145x220 uint16 BIL 读成单条 3D", "E7")
def check_e7(ctx: Context) -> str:
    plugin = next((entry for entry in ctx.registry.all() if ".lan" in entry.extensions), None)
    if plugin is None:
        raise Pending("没有插件声明 .lan")
    rows = cols = 145
    bands = 220
    flat = (np.arange(rows * cols * bands, dtype=np.int64) % 60000).astype(np.uint16)
    values = flat.reshape(rows, cols, bands).astype(np.float64)
    path = ctx.scratch("e7") / "indian-pines.lan"
    _write_lan(path, values)
    dataset = read_dataset(path, registry=ctx.registry)
    assert len(dataset.signals) == 1, f"{plugin.name}: LAN 被拆成 {len(dataset.signals)} 条 signal"
    signal = dataset.primary
    assert signal.ndim == 3, f"{plugin.name}: LAN 不是 3 维（{signal.shape}）"
    if signal.shape != (rows, cols, bands):
        hint = "（band 在前的顺序）" if signal.shape == (bands, rows, cols) else ""
        raise AssertionError(
            f"{plugin.name}: LAN 形状 {signal.shape}，应为 {(rows, cols, bands)}{hint}"
        )
    np.testing.assert_array_equal(signal.values, values, err_msg="LAN 数值与写入的 BIL 不一致")
    return f"{plugin.name}: shape={signal.shape}"


@check("E8", "ENVI 立方体", ".dat/.img 不与 envi-sli、通用表格歧义", "E8")
def check_e8(ctx: Context) -> str:
    plugin, path, dataset = _envi_dataset(ctx)
    case = ctx.scratch("e8")
    img = case / "cube.img"
    shutil.copyfile(path, img)
    shutil.copyfile(_header_path(path), _header_path(img))
    assert ctx.registry.detect(img).name == plugin.name, ".img 没有回到 envi-cube"
    sli = ctx.generate("envi-sli", case / "library.sli")
    assert ctx.registry.detect(sli).name == "envi-sli", ".sli 被立方体插件抢走"
    plain = case / "table.csv"
    plain.write_text("wavelength,intensity\n400,1\n410,2\n", encoding="utf-8")
    assert ctx.registry.detect(plain).name != plugin.name, "立方体插件抢走了通用 CSV"
    return f"{plugin.name} / envi-sli / spectral-table 互不歧义"


@check("E9", "ENVI 立方体", "文档写明 .spc/.GIS 不在范围内", "E9")
def check_e9(ctx: Context) -> str:
    if not ctx.has_plugin("envi-cube"):
        raise Pending("envi-cube 尚未集成")
    docs = sorted((ctx.root / "docs" / "formats").rglob("*envi*.md"))
    docs += sorted((ctx.root / "docs" / "formats").rglob("*erdas*.md"))
    assert docs, "缺少 docs/formats/<vendor>/envi-cube.md"
    text = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in docs).lower()
    assert ".lan" in text, "文档未写 .lan（ERDAS LAN）变体"
    assert "gis" in text or ".spc" in text, "文档未写 .spc/.GIS 不在范围内"
    return ", ".join(str(path.relative_to(ctx.root)) for path in docs)


# ---------------------------------------------------------------------------
# X. XRD content detection
# ---------------------------------------------------------------------------


@check("X1", "XRD 内容探测", "xrd-ascii 按内容认领 .xy/.xye/.ras/.uxd", "批次 1 xrd-ascii")
def check_x1(ctx: Context) -> str:
    plugin = ctx.plugin("xrd-ascii")
    case = ctx.scratch("x1")
    suffix = plugin.extensions[0] if plugin.extensions else ".xy"
    source = ctx.generate(plugin.name, case / ("pattern" + suffix))
    payload = source.read_bytes()
    verified: list[str] = []
    for candidate in (".xy", ".xye", ".ras", ".uxd"):
        path = case / ("pattern" + candidate)
        path.write_bytes(payload)
        detected = ctx.registry.detect(path)
        assert detected.name == plugin.name, f"{candidate} 被 {detected.name} 认领"
        dataset = read_dataset(path, registry=ctx.registry)
        assert dataset.n_points > 0, f"{candidate}: 没有数据点"
        assert dataset.x.is_increasing(), f"{candidate}: 2θ 轴不是升序"
        verified.append(candidate)
    return "内容探测通过：" + " ".join(verified)


@check("X2", "XRD 内容探测", "通用 CSV 不被 xrd-ascii 抢走", "批次 1 xrd-ascii")
def check_x2(ctx: Context) -> str:
    ctx.plugin("xrd-ascii")
    case = ctx.scratch("x2")
    table = ctx.generate("spectral-table", case / "table.csv")
    detected = ctx.registry.detect(table)
    assert detected.name != "xrd-ascii", "xrd-ascii 抢走了通用表格 fixture"
    plain = case / "plain.csv"
    plain.write_text("wavelength,intensity\n400,1\n410,2\n", encoding="utf-8")
    try:
        detected = ctx.registry.detect(plain)
    except (UnknownFormatError, AmbiguousFormatError) as exc:
        candidates = getattr(exc, "candidates", ())
        assert "xrd-ascii" not in candidates, f"普通 CSV 与 xrd-ascii 同分：{exc}"
        return "普通 CSV 未被 xrd-ascii 认领（拒绝/未知）"
    assert detected.name != "xrd-ascii", "普通 CSV 被 xrd-ascii 认领"
    return f"通用表格仍由 {detected.name} 认领"


@check("X3", "XRD 内容探测", "xrdml 读多扫描并保持 XML 命名空间", "批次 1 xrdml")
def check_x3(ctx: Context) -> str:
    plugin = ctx.plugin("xrdml")
    suffix = plugin.extensions[0] if plugin.extensions else ".xrdml"
    path = ctx.generate(plugin.name, ctx.scratch("x3") / ("scan" + suffix))
    detected = ctx.registry.detect(path)
    assert detected.name == plugin.name, f"xrdml fixture 被 {detected.name} 认领"
    dataset = read_dataset(path, registry=ctx.registry)
    scans = max(dataset.n_series, len(dataset.signals))
    assert scans >= 2, f"多扫描未读出：signals={len(dataset.signals)} n_series={dataset.n_series}"
    return f"signals={len(dataset.signals)} n_series={dataset.n_series}"


# ---------------------------------------------------------------------------
# V. VIAVI MicroNIR .sam
# ---------------------------------------------------------------------------


@check("V1", "VIAVI .sam", "experimental=True 且矩阵标注合成样本", "V1")
def check_v1(ctx: Context) -> str:
    plugin = ctx.plugin("viavi-micronir-sam")
    assert plugin.experimental is True, f"{plugin.name}: experimental={plugin.experimental}"
    assert ".sam" in plugin.extensions, plugin.extensions
    matrix = (ctx.root / "docs" / "formats" / "README.md").read_text(
        encoding="utf-8", errors="replace"
    )
    row = next((line for line in matrix.splitlines() if plugin.name in line), None)
    assert row is not None, f"支持矩阵没有 {plugin.name} 行"
    annotated = "experimental" in row.lower() or "合成样本" in row or "反向工程" in row
    assert annotated, f"支持矩阵未标注 experimental/合成样本：{row}"
    return row.strip()


@check("V2", "VIAVI .sam", "README / CHANGELOG / 矩阵不宣称已验证", "V2")
def check_v2(ctx: Context) -> str:
    targets = (
        "README.md",
        "README.zh-CN.md",
        "CHANGELOG.md",
        "docs/formats/README.md",
    )
    offenders: list[str] = []
    for relative in targets:
        path = ctx.root / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            lowered = line.lower()
            if "已验证" in line or "verified with real" in lowered:
                offenders.append(f"{relative}: {line.strip()}")
    assert not offenders, "文档出现「已验证 / verified with real」：" + " | ".join(offenders)
    return "README / CHANGELOG / 支持矩阵均无已验证宣称"


@check("V3", "VIAVI .sam", ".sam 不再被 SPC 或通用表格抢走", "V3")
def check_v3(ctx: Context) -> str:
    plugin, path, dataset = _sam_dataset(ctx)
    assert ctx.registry.detect(path).name == plugin.name, ".sam 被别的插件认领"
    if "thermo-grams" in ctx.registry:
        grams = ctx.registry.get("thermo-grams")
        assert ".sam" not in grams.extensions, "GRAMS SPC 仍声明 .sam"
    return f"{plugin.name} 认领 .sam"


@check("V4", "VIAVI .sam", "absorbance 125 点 + raw_single_beam 128 点", "V4")
def check_v4(ctx: Context) -> str:
    plugin, path, dataset = _sam_dataset(ctx)
    by_name = {signal.name: signal for signal in dataset.signals}
    absorbance = by_name.get("absorbance")
    raw = by_name.get("raw_single_beam")
    assert absorbance is not None, f"缺少 absorbance 信号；现有 {sorted(by_name)}"
    assert raw is not None, f"缺少 raw_single_beam 信号；现有 {sorted(by_name)}"
    assert absorbance.role == "sample", absorbance.role
    assert absorbance.n_points == 125, f"absorbance 有 {absorbance.n_points} 点"
    assert raw.n_points == 128, f"raw_single_beam 有 {raw.n_points} 点"
    assert raw.role in {"raw", "unknown"}, raw.role
    if raw.role == "unknown":
        blob = json.dumps(dict(dataset.metadata), ensure_ascii=False, default=str).lower()
        assert "raw" in blob, "raw 信号用 unknown 时必须在 metadata 说明"
    return f"absorbance={absorbance.n_points} raw={raw.n_points} role={raw.role}"


@check("V5", "VIAVI .sam", "轴为首末波长线性插值并标注来源", "V5")
def check_v5(ctx: Context) -> str:
    plugin, path, dataset = _sam_dataset(ctx)
    absorbance = next((signal for signal in dataset.signals if signal.name == "absorbance"), None)
    assert absorbance is not None, "缺少 absorbance 信号"
    x = absorbance.x.values
    assert x.size >= 2, "absorbance 轴太短"
    steps = np.diff(x)
    assert np.allclose(steps, steps[0]), "通道轴不是线性插值"
    source = _find_metadata(dataset, "wavelength_source")
    assert source == "interpolated_from_endpoints", f"wavelength_source={source!r}"
    return f"{x[0]:.3f} .. {x[-1]:.3f} nm，线性插值"


@check("V6", "VIAVI .sam", "容器不匹配抛 FormatError 并建议导出 CSV", "V6")
def check_v6(ctx: Context) -> str:
    ctx.plugin("viavi-micronir-sam")
    path = ctx.scratch("v6") / "broken.sam"
    path.write_bytes(b"not a MicroNIR container")
    try:
        read_dataset(path, registry=ctx.registry)
    except FormatError as exc:
        text = str(exc).lower()
        assert "micronir" in text or "csv" in text, f"报错没有导出建议：{exc}"
        return str(exc)
    except KnownButRejectedError as exc:
        hint = f"{exc.reason} {exc.suggestion}".lower()
        assert "micronir" in hint or "csv" in hint, f"拒绝没有导出建议：{exc}"
        return f"rejection: {exc.format_name}"
    except UnknownFormatError as exc:
        raise AssertionError(
            f"无法识别的 .sam 抛 UnknownFormatError，验收要求 FormatError + 导出建议：{exc}"
        ) from exc
    raise AssertionError("损坏的 .sam 仍被读成 Dataset")


@check("V7", "VIAVI .sam", "与 viavi-micronir-csv 无扩展名/探测冲突", "V7")
def check_v7(ctx: Context) -> str:
    plugin, path, dataset = _sam_dataset(ctx)
    assert "viavi-micronir-csv" in ctx.registry, "缺少 viavi-micronir-csv 插件"
    csv_plugin = ctx.registry.get("viavi-micronir-csv")
    csv = ctx.generate("viavi-micronir-csv", ctx.scratch("v7") / "sample.csv")
    assert ctx.registry.detect(csv).name == csv_plugin.name, "CSV 被 .sam 插件抢走"
    assert not (set(plugin.extensions) & set(csv_plugin.extensions)), "两个 key 扩展名重叠"
    return f"{plugin.name} / {csv_plugin.name} 互不冲突"


# ---------------------------------------------------------------------------
# C. Catalogue and support matrix
# ---------------------------------------------------------------------------


@check("C1", "catalogue / 矩阵", "1.1.0 的 catalogue 条目均为 implemented", "批次 1/2 门禁")
def check_c1(ctx: Context) -> str:
    path = ctx.root / "docs" / "formats" / "catalogue.json"
    catalogue = json.loads(path.read_text(encoding="utf-8"))
    entries = {entry.get("key"): entry for entry in catalogue["entries"]}
    missing = [key for key in CATALOGUE_KEYS if key not in entries]
    if missing:
        raise Pending("catalogue 尚未补齐：" + ", ".join(missing))
    wrong = [
        f"{key}={entries[key].get('our_status')}"
        for key in CATALOGUE_KEYS
        if entries[key].get("our_status") != "implemented"
    ]
    assert not wrong, "catalogue 状态不是 implemented：" + ", ".join(wrong)
    no_package = [key for key in CATALOGUE_KEYS if not entries[key].get("our_package")]
    assert not no_package, "catalogue 缺 our_package：" + ", ".join(no_package)
    return f"{len(CATALOGUE_KEYS)} 个 key 均为 implemented"


@check("C2", "catalogue / 矩阵", "支持矩阵已按插件重新生成", "DoD 6")
def check_c2(ctx: Context) -> str:
    module = _support_matrix_module(ctx.root)
    discovered = {plugin.name for plugin in module.discover()}
    registered = {plugin.name for plugin in ctx.registry.all()}
    only_source = sorted(discovered - registered)
    only_registry = sorted(registered - discovered)
    assert not only_source and not only_registry, (
        f"矩阵与注册表不一致：source-only={only_source} registry-only={only_registry}"
    )
    rendered = module.render(module.discover())
    current = (ctx.root / "docs" / "formats" / "README.md").read_text(encoding="utf-8")
    assert current == rendered, "docs/formats/README.md 未重新生成"
    return f"{len(discovered)} 个格式，矩阵已同步"


def _support_matrix_module(root: Path):
    path = root / "tools" / "support-matrix" / "generate.py"
    spec = importlib.util.spec_from_file_location("acceptance_support_matrix", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# G. Regression gates
# ---------------------------------------------------------------------------


def _run(command: list[str], ctx: Context) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=ctx.root,
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )


@check("G1", "回归", "default 测试零回归（uv run pytest）", "DoD 6", regression=True)
def check_g1(ctx: Context) -> str:
    result = _run(["uv", "run", "pytest", "-q"], ctx)
    tail = (result.stdout.strip().splitlines() or [""])[-1]
    assert result.returncode == 0, f"pytest 失败：{tail}"
    return tail


@check("G2", "回归", "ruff check 通过", "DoD 6", regression=True)
def check_g2(ctx: Context) -> str:
    result = _run(["uv", "run", "ruff", "check", "."], ctx)
    assert result.returncode == 0, result.stdout.strip() or result.stderr.strip()
    return "All checks passed"


@check("G3", "回归", "ruff format --check 通过", "DoD 6", regression=True)
def check_g3(ctx: Context) -> str:
    result = _run(["uv", "run", "ruff", "format", "--check", "."], ctx)
    tail = (result.stdout.strip().splitlines() or [""])[-1]
    assert result.returncode == 0, tail
    return tail


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


@dataclass
class Result:
    check: Check
    status: str
    detail: str = ""


def run_checks(
    ctx: Context,
    selected: set[str],
    include_regression: bool,
) -> list[Result]:
    results: list[Result] = []
    for item in CHECKS:
        if item.regression and not include_regression:
            continue
        if selected and item.check_id.lower() not in selected:
            continue
        try:
            detail = item.run(ctx) or ""
            status = PASS
        except Pending as exc:
            status, detail = PENDING, str(exc)
        except Skipped as exc:
            status, detail = SKIP, str(exc)
        except AssertionError as exc:
            status, detail = FAIL, str(exc) or "assertion failed"
        except Exception as exc:  # noqa: BLE001 - one broken check must not stop the gate
            status, detail = FAIL, f"{type(exc).__name__}: {exc}"
        results.append(Result(item, status, detail))
    return results


def report_text(results: list[Result], *, verbose: bool) -> None:
    print()
    print("spectra-io 1.1.0 acceptance")
    print(f"repository: {ROOT}")
    print()
    order = [group for group in GROUP_ORDER if any(r.check.group == group for r in results)]
    order.extend(sorted({r.check.group for r in results} - set(order)))
    for group in order:
        print(f"[{group}]")
        for result in results:
            if result.check.group != group:
                continue
            print(f"  {result.status:<7} {result.check.check_id:<3} {result.check.title}")
            shown = verbose or result.status in (FAIL, PENDING, SKIP)
            if shown and result.detail:
                for line in str(result.detail).splitlines():
                    print(f"          {line}")
        print()
    counts = {
        status: sum(1 for r in results if r.status == status)
        for status in (PASS, FAIL, PENDING, SKIP)
    }
    print(
        "summary: {pass} passed, {fail} failed, {pending} pending, {skip} skipped".format(
            **{
                "pass": counts[PASS],
                "fail": counts[FAIL],
                "pending": counts[PENDING],
                "skip": counts[SKIP],
            }
        )
    )


def _selected(selection: str) -> set[str]:
    return {part.strip().lower() for part in selection.split(",") if part.strip()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_1_1_0",
        description="Run the spectra-io 1.1.0 acceptance checklist.",
    )
    parser.add_argument("--list", action="store_true", help="list the checks and exit")
    parser.add_argument("--only", default="", help="comma separated check ids, e.g. D1,E2")
    parser.add_argument("--strict", action="store_true", help="treat PENDING as not accepted")
    parser.add_argument("--regression", action="store_true", help="also run pytest and ruff")
    parser.add_argument("--verbose", action="store_true", help="print every check detail")
    parser.add_argument("--json", dest="json_path", default="", help="write the result as JSON")
    parser.add_argument("--keep", action="store_true", help="keep the temporary work directory")
    args = parser.parse_args(argv)

    if args.list:
        for item in CHECKS:
            suffix = " (regression)" if item.regression else ""
            print(f"{item.check_id:<3} {item.group:<12} {item.title}{suffix}")
        return 0

    registry = default_registry()
    workdir = Path(tempfile.mkdtemp(prefix="spectra-acceptance-"))
    try:
        ctx = Context(
            root=ROOT,
            workdir=workdir,
            registry=registry,
            generators=FIXTURE_GENERATORS,
        )
        results = run_checks(ctx, _selected(args.only), args.regression)
        report_text(results, verbose=args.verbose)
        counts = {
            status: sum(1 for r in results if r.status == status)
            for status in (PASS, FAIL, PENDING, SKIP)
        }
        if args.json_path:
            payload = {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "root": str(ROOT),
                "registry": {
                    "plugins": len(registry.all()),
                    "rejections": len(registry.rejections()),
                },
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
                "summary": counts,
            }
            Path(args.json_path).write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        if counts[FAIL]:
            return 1
        if args.strict and counts[PENDING]:
            print("strict: PENDING 视为未通过，见上文", file=sys.stderr)
            return 2
        return 0
    finally:
        if args.keep:
            print(f"workdir kept at {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
