"""Smoke tests for the benchmark script and the detection-window cost.

The benchmark itself is not a test: absolute timings differ per machine. What
is pinned here is that the script still runs, produces a comparable report, and
that detection stays a prefix read instead of a whole-file scan.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tracemalloc
from pathlib import Path

import pytest
from spectra_io import Registry, UnknownFormatError
from spectra_io.sniff import DEFAULT_HEAD_BYTES

ROOT = Path(__file__).resolve().parents[2]
BENCH_PATH = ROOT / "tools" / "bench" / "bench_core.py"


def _load_bench():
    spec = importlib.util.spec_from_file_location("bench_core", BENCH_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolve annotations through sys.modules, so register first.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def bench():
    return _load_bench()


def test_the_report_covers_the_requested_operations(bench, tmp_path):
    report = bench.run(repeat=1, only=("table-small",), root=tmp_path)

    assert report["environment"]["default_window_bytes"] == DEFAULT_HEAD_BYTES
    assert report["repeat"] == 1
    [row] = report["scenarios"]
    assert row["name"] == "table-small"
    assert row["detected_format"] == "spectral-table"
    assert row["input_bytes"] > 0
    assert row["detect"]["median_ms"] > 0
    assert row["read"]["median_ms"] > 0
    assert row["detect"]["peak_kib"] > 0
    assert row["read"]["peak_kib"] > 0
    # The lazy path is measured too; a plugin without a lazy reader reports it.
    assert row["read_lazy"]["is_lazy"] is False
    assert row["read_lazy"]["peak_kib"] > 0
    # Window numbers need the large cube, which this selection excludes.
    assert report["window"] == []


def test_a_missing_optional_extra_is_reported_not_raised(bench, tmp_path, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "h5py", None)

    report = bench.run(repeat=1, only=("nexus-1d",), root=tmp_path)

    [row] = report["scenarios"]
    assert "error" in row


def test_the_cli_writes_json(bench, tmp_path, capsys):
    target = tmp_path / "report.json"

    assert bench.main(["--repeat", "1", "--only", "table-small", "--json", str(target)]) == 0

    report = json.loads(target.read_text(encoding="utf-8"))
    assert report["scenarios"][0]["name"] == "table-small"
    assert "| table-small |" in capsys.readouterr().out


def test_detection_reads_only_the_window(tmp_path):
    path = tmp_path / "unknown.bin"
    path.write_bytes(b"\x00" * (8 * 1024 * 1024))

    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        with pytest.raises(UnknownFormatError):
            Registry().detect(path)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert peak < 512 * 1024, f"detection allocated {peak} bytes on an 8 MiB file"
