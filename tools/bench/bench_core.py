"""Repeatable detect/read benchmark for the core pipeline.

The benchmark is deliberately a plain script, not a pytest plugin: it must be
runnable on a developer machine and in CI without extra dependencies, and its
output must be comparable across runs. Every scenario builds a deterministic
fixture from ``tools/fixtures-gen``, so the only variable is the code under
test.

What is measured per scenario:

- ``detect``: ``Registry.detect`` (window read + probe + score + ranking).
- ``read``: ``read_dataset`` (detect + the plugin reader).
- peak memory: ``tracemalloc`` high-water mark of one call. NumPy allocations
  are tracked, so a 32 MiB payload shows up as tens of MiB.

A separate window table re-runs detection on the same large payload with
``SPECTRA_IO_HEAD_BYTES`` set to 4 KiB / 64 KiB / 1 MiB, which is how the cost
of the 1.5.0 window change is quantified.

Usage::

    uv run python tools/bench/bench_core.py --repeat 5 --json tools/bench/baseline.json

The JSON file is the baseline: it records the environment next to the numbers,
because absolute times are machine-specific and must not be compared across
machines without that context.
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from spectra_io import Registry, read_dataset
from spectra_io.sniff import DEFAULT_HEAD_BYTES, HEAD_BYTES_ENV, MAX_HEAD_BYTES


@dataclass(frozen=True)
class Scenario:
    """One benchmark input plus the plugins needed to read it."""

    name: str
    note: str
    build: Callable[[Path], Path]
    plugins: tuple[str, ...]


def _load_plugin(module_name: str):
    return importlib.import_module(module_name).plugin


def _build_table(root: Path) -> Path:
    from fixtures_gen.spectral_table import build_table

    path = root / "table.csv"
    path.write_text(build_table(n_points=64), encoding="utf-8")
    return path


def _build_jcamp(root: Path) -> Path:
    from fixtures_gen import generate

    return generate("jcamp-dx", root / "spectrum.dx")


def _envi_builder(*, samples: int, lines: int, bands: int) -> Callable[[Path], Path]:
    def build(root: Path) -> Path:
        from fixtures_gen.envi_cube import build_cube

        payload, header = build_cube(
            samples=samples, lines=lines, bands=bands, data_type=4, interleave="bsq"
        )
        path = root / f"cube_{samples}x{lines}x{bands}.dat"
        path.write_bytes(payload)
        path.with_suffix(".hdr").write_text(header, encoding="utf-8", newline="\n")
        return path

    return build


def _build_nexus(root: Path) -> Path:
    from fixtures_gen.nexus import build_nexus

    return build_nexus(root / "scan.nxs", points=512)


def _build_hdf5(root: Path) -> Path:
    from fixtures_gen.hdf5 import build_hdf5

    return build_hdf5(root / "frames.h5", points=1024, series=64)


def _build_topspin(root: Path) -> Path:
    from fixtures_gen.bruker_topspin import build_topspin_dataset

    return build_topspin_dataset(root / "1.d", n_complex=8192, si=8192)


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        name="table-small",
        note="axis-first CSV, ~4 KiB",
        build=_build_table,
        plugins=("spectra_io_spectral_table",),
    ),
    Scenario(
        name="jcamp-1d",
        note="JCAMP-DX 1D, ~12 KiB",
        build=_build_jcamp,
        plugins=("spectra_io_jcamp_dx",),
    ),
    Scenario(
        name="envi-cube-small",
        note="ENVI cube 64x64x32 float32 (512 KiB payload)",
        build=_envi_builder(samples=64, lines=64, bands=32),
        plugins=("spectra_io_envi_cube",),
    ),
    Scenario(
        name="envi-cube-large",
        note="ENVI cube 256x256x128 float32 (32 MiB payload)",
        build=_envi_builder(samples=256, lines=256, bands=128),
        plugins=("spectra_io_envi_cube",),
    ),
    Scenario(
        name="nexus-1d",
        note="NeXus NXxas, 512 points (needs h5py)",
        build=_build_nexus,
        plugins=("spectra_io_hdf5", "spectra_io_nexus"),
    ),
    Scenario(
        name="hdf5-2d",
        note="generic HDF5 1024x64 float64 (needs h5py)",
        build=_build_hdf5,
        plugins=("spectra_io_hdf5",),
    ),
    Scenario(
        name="topspin-dir",
        note="Bruker TopSpin directory (acqus/fid/pdata)",
        build=_build_topspin,
        plugins=("spectra_io_bruker_topspin",),
    ),
)

#: Windows compared by the window experiment.
WINDOW_SIZES = (4096, DEFAULT_HEAD_BYTES, MAX_HEAD_BYTES)


def _input_size(path: Path) -> int:
    if path.is_dir():
        return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
    return path.stat().st_size


def _time_call(fn: Callable[[], Any], repeat: int) -> dict[str, float]:
    """Median/min/max wall time in milliseconds, after one warm-up call."""
    fn()
    samples = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000.0)
    return {
        "median_ms": round(statistics.median(samples), 3),
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
    }


def _peak_kib(fn: Callable[[], Any]) -> float:
    """Peak traced allocation of one call, in KiB."""
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        result = fn()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    del result
    return round(peak / 1024.0, 1)


def _measure(path: Path, registry: Registry, repeat: int) -> dict[str, Any]:
    entry: dict[str, Any] = {"detect": _time_call(lambda: registry.detect(path), repeat)}
    entry["detect"]["peak_kib"] = _peak_kib(lambda: registry.detect(path))
    entry["read"] = _time_call(lambda: read_dataset(path, registry=registry), repeat)
    entry["read"]["peak_kib"] = _peak_kib(lambda: read_dataset(path, registry=registry))
    entry["read_lazy"] = _time_call(
        lambda: read_dataset(path, registry=registry, lazy=True), repeat
    )
    entry["read_lazy"]["peak_kib"] = _peak_kib(
        lambda: read_dataset(path, registry=registry, lazy=True)
    )

    lazy_dataset = read_dataset(path, registry=registry, lazy=True)
    signal = lazy_dataset.primary
    entry["read_lazy"]["is_lazy"] = bool(lazy_dataset.is_lazy)
    if signal.is_lazy and signal.ndim == 3:
        index = signal.shape[signal.axis_index] // 2
        band_bytes = (
            math.prod(size for axis, size in enumerate(signal.shape) if axis != signal.axis_index)
            * 8
        )
        entry["band"] = {
            "index": index,
            "bytes": band_bytes,
            "median_ms": _time_call(lambda: signal.band(index), repeat)["median_ms"],
            "peak_kib": _peak_kib(lambda: signal.band(index)),
        }
    return entry


def _scenario_record(scenario: Scenario, root: Path, repeat: int) -> dict[str, Any]:
    directory = root / scenario.name
    directory.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {"name": scenario.name, "note": scenario.note}
    try:
        path = scenario.build(directory)
        registry = Registry([_load_plugin(name) for name in scenario.plugins])
        plugin = registry.detect(path)
        record.update(
            {
                "input": "directory" if path.is_dir() else "file",
                "input_bytes": _input_size(path),
                "detected_format": plugin.name,
            }
        )
        record.update(_measure(path, registry, repeat))
    except Exception as exc:  # a missing optional extra must not fail the run
        record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def _window_record(path: Path, registry: Registry, repeat: int) -> list[dict[str, Any]]:
    """Detection cost as a function of the probe window, on one large file."""
    results: list[dict[str, Any]] = []
    previous = os.environ.get(HEAD_BYTES_ENV)
    try:
        for size in WINDOW_SIZES:
            os.environ[HEAD_BYTES_ENV] = str(size)
            timing = _time_call(lambda: registry.detect(path), repeat)
            timing["peak_kib"] = _peak_kib(lambda: registry.detect(path))
            timing["window_bytes"] = size
            results.append(timing)
    finally:
        if previous is None:
            os.environ.pop(HEAD_BYTES_ENV, None)
        else:
            os.environ[HEAD_BYTES_ENV] = previous
    return results


def _environment() -> dict[str, Any]:
    import numpy

    try:
        import h5py
    except ImportError:
        h5py_version = None
    else:
        h5py_version = h5py.__version__
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "numpy": numpy.__version__,
        "h5py": h5py_version,
        "default_window_bytes": DEFAULT_HEAD_BYTES,
    }


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "| scenario | input | format | detect ms | detect peak KiB | read ms | read peak KiB "
        "| lazy | lazy ms | lazy peak KiB | band peak KiB |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for row in report["scenarios"]:
        if "error" in row:
            lines.append(f"| {row['name']} | - | {row['error']} | - | - | - | - | - | - | - | - |")
            continue
        lazy = row.get("read_lazy", {})
        band = row.get("band", {})
        lines.append(
            "| {name} | {size} B | {fmt} | {d} | {dm} | {r} | {rm} | {lazy} | {lm} | {lp} "
            "| {bp} |".format(
                name=row["name"],
                size=row["input_bytes"],
                fmt=row["detected_format"],
                d=row["detect"]["median_ms"],
                dm=row["detect"]["peak_kib"],
                r=row["read"]["median_ms"],
                rm=row["read"]["peak_kib"],
                lazy="yes" if lazy.get("is_lazy") else "no",
                lm=lazy.get("median_ms", "-"),
                lp=lazy.get("peak_kib", "-"),
                bp=band.get("peak_kib", "-"),
            )
        )
    lines.append("")
    lines.append("| window | detect ms | detect peak KiB |")
    lines.append("| ---: | ---: | ---: |")
    for row in report["window"]:
        lines.append(f"| {row['window_bytes']} B | {row['median_ms']} | {row['peak_kib']} |")
    return "\n".join(lines)


def run(
    *,
    repeat: int = 5,
    only: tuple[str, ...] = (),
    root: Path | None = None,
) -> dict[str, Any]:
    """Run every selected scenario and return the report as a dict."""
    selected = [item for item in SCENARIOS if not only or item.name in only]
    if not selected:
        raise SystemExit(f"no scenario matches {only!r}")
    with tempfile.TemporaryDirectory(prefix="spectra-io-bench-") as temporary:
        workspace = Path(root) if root is not None else Path(temporary)
        report: dict[str, Any] = {
            "environment": _environment(),
            "repeat": repeat,
            "scenarios": [_scenario_record(item, workspace, repeat) for item in selected],
        }
        window_source = next(
            (item for item in SCENARIOS if item.name == "envi-cube-large"),
            None,
        )
        if window_source is not None and (not only or window_source.name in only):
            directory = workspace / "window"
            directory.mkdir(parents=True, exist_ok=True)
            path = window_source.build(directory)
            registry = Registry([_load_plugin(name) for name in window_source.plugins])
            report["window"] = _window_record(path, registry, repeat)
        else:
            report["window"] = []
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="detect/read benchmark for spectra-io core")
    parser.add_argument("--repeat", type=int, default=5, help="timed repetitions per operation")
    parser.add_argument(
        "--only", action="append", default=[], help="run only the named scenario (repeatable)"
    )
    parser.add_argument("--json", type=Path, help="write the full report as JSON")
    parser.add_argument("--root", type=Path, help="keep fixtures here instead of a temp directory")
    parser.add_argument("--quiet", action="store_true", help="do not print the markdown table")
    args = parser.parse_args(argv)

    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    report = run(repeat=args.repeat, only=tuple(args.only), root=args.root)
    if not args.quiet:
        print(_markdown(report))
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
