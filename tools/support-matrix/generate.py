"""Regenerate the support matrix and the README summary blocks.

Usage:

    python tools/support-matrix/generate.py

The matrix goes to ``docs/formats/README.md``. The summary table goes into the
``support-summary`` markers of ``README.md`` and ``README.zh-CN.md``; every
number in it is read from the registry, the catalogue, the package metadata or
the real-sample corpus, never typed by hand.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import sys
from pathlib import Path

import spectra_io

ROOT = Path(__file__).resolve().parents[2]
FORMATS_DIR = ROOT / "packages" / "formats"
CATALOGUE = ROOT / "docs" / "formats" / "catalogue.json"
OUTPUT = ROOT / "docs" / "formats" / "README.md"
CORE_PYPROJECT = ROOT / "packages" / "core" / "pyproject.toml"
CORPUS_PROVENANCE = ROOT / "tests" / "corpus" / "public" / "PROVENANCE.json"

CLOSED_STATUSES = {"rejected", "covered", "archived"}

#: Cell rendered for a plugin declared ``experimental=True``.
EXPERIMENTAL_EVIDENCE = "synthetic samples (experimental)"

HEADER = "# Format support matrix"

SUMMARY_START = "<!-- support-summary:start -->"
SUMMARY_END = "<!-- support-summary:end -->"
SUMMARY_TARGETS = (("README.md", "en"), ("README.zh-CN.md", "zh"))

#: Row labels for the generated summary, one set per README language.
SUMMARY_LABELS = {
    "en": {
        "head": "Project",
        "value": "Value",
        "version": "Version",
        "python": "Python",
        "license": "License",
        "ci": "CI",
        "formats": "Implemented formats",
        "packages": "Format packages",
        "l2": "Real-sample L2",
        "l2_value": "{} formats",
    },
    "zh": {
        "head": "项目",
        "value": "值",
        "version": "版本",
        "python": "Python",
        "license": "许可证",
        "ci": "CI",
        "formats": "已实现格式",
        "packages": "格式发行包",
        "l2": "真实样本 L2",
        "l2_value": "{} 个格式",
    },
}

CI_STATUSES = {"passing", "failing", "unknown"}


def discover() -> list[object]:
    """Import every plugin package and collect its FormatPlugin."""
    found: list[object] = []
    if not FORMATS_DIR.exists():
        return found
    for vendor_dir in sorted(FORMATS_DIR.iterdir()):
        if not vendor_dir.is_dir():
            continue
        for format_dir in sorted(vendor_dir.iterdir()):
            if not format_dir.is_dir():
                continue
            src = format_dir / "src"
            if not src.exists():
                continue
            for module_dir in sorted(src.iterdir()):
                if not module_dir.is_dir():
                    continue
                sys.path.insert(0, str(src))
                try:
                    module = importlib.import_module(module_dir.name)
                finally:
                    sys.path.pop(0)
                plugin = getattr(module, "plugin", None)
                if plugin is None:
                    continue
                found.append(plugin)
    return found


def render(entries: list[object]) -> str:
    """Render the matrix: every installed plugin and the formats it reads or writes."""
    lines = [HEADER, "", "## 已实现", ""]
    lines.append("| Format | Vendor | Extensions | Read | Write | Evidence | Package |")
    lines.append("|---|---|---|---|---|---|---|")
    for plugin in entries:
        lines.append(
            "| {} | {} | {} | {} | {} | {} | `spectra-io-{}` |".format(
                plugin.name,
                plugin.vendor,
                " ".join(plugin.extensions),
                "yes" if plugin.can_read else "no",
                "yes" if plugin.can_write else "no",
                EXPERIMENTAL_EVIDENCE if plugin.experimental else "-",
                plugin.name.replace("-", "-"),
            )
        )
    lines.append("")
    if any(plugin.experimental for plugin in entries):
        lines.append(
            "`Evidence` 只在插件声明 `experimental=True` 时标注：这些格式目前只有合成样本覆盖；"
            "空白表示未声明 experimental，**不代表**已用真实样本验证。"
        )
        lines.append("")

    catalogue = load_catalogue()
    if catalogue:
        entries = catalogue["entries"]
        closed = [
            e
            for e in entries
            if e.get("our_status") in CLOSED_STATUSES and e.get("our_status") != "archived"
        ]
        closed.sort(key=lambda e: (e.get("priority", "P9"), e.get("name", "")))

        if closed:
            lines.append("## 不读取的格式")
            lines.append("")
            lines.append(
                "已覆盖的格式由上面的插件承担；标记为拒绝的格式抛出 `KnownButRejectedError`，"
                "并在错误信息里给出导出建议。"
            )
            lines.append("")
            lines.append("| 状态 | 格式 | 厂商 | 扩展名 | 说明 |")
            lines.append("|---|---|---|---|---|")
            labels = {"rejected": "已拒绝", "covered": "已覆盖"}
            for entry in closed:
                status = entry.get("our_status", "")
                lines.append(
                    "| {} | {} | {} | {} | {} |".format(
                        labels.get(status, status),
                        entry.get("name", ""),
                        entry.get("vendor", ""),
                        entry.get("extensions", ""),
                        entry.get("notes", "-"),
                    )
                )
            lines.append("")

    return "\n".join(lines)


def load_catalogue() -> dict:
    """The format catalogue: one entry per known format and its status."""
    if not CATALOGUE.exists():
        return {}
    try:
        return json.loads(CATALOGUE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def core_metadata() -> tuple[str, str]:
    """The license and the declared Python range of the core package."""
    text = CORE_PYPROJECT.read_text(encoding="utf-8")
    license_match = re.search(r'^license = "([^"]+)"', text, re.MULTILINE)
    if license_match is None:
        raise SystemExit(f"{CORE_PYPROJECT} declares no license")
    declared = re.findall(r"Programming Language :: Python :: (\d+\.\d+)", text)
    if not declared:
        raise SystemExit(f"{CORE_PYPROJECT} lists no Python classifiers")
    ordered = sorted({tuple(int(part) for part in value.split(".")) for value in declared})
    low, high = ordered[0], ordered[-1]
    return license_match.group(1), f"{low[0]}.{low[1]} – {high[0]}.{high[1]}"


def real_sample_formats() -> int:
    """Formats with a positive real-sample L2 record in the public corpus."""
    records = json.loads(CORPUS_PROVENANCE.read_text(encoding="utf-8"))["files"]
    return len(
        {
            record["format"]
            for record in records
            if "format" in record and "expect" in record and "expect_error" not in record
        }
    )


def summary_counts() -> dict[str, str]:
    """Every number the README summary shows, read from code and data."""
    license_name, python_range = core_metadata()
    catalogue = load_catalogue()
    return {
        "version": spectra_io.__version__,
        "python": python_range,
        "license": license_name,
        "formats": str(catalogue["counts"]["implemented"]),
        "packages": str(len(list(FORMATS_DIR.glob("*/*/pyproject.toml")))),
        "l2": str(real_sample_formats()),
    }


def summary_markers(path: Path) -> str:
    """The current content between the summary markers of one README."""
    text = path.read_text(encoding="utf-8")
    if SUMMARY_START not in text or SUMMARY_END not in text:
        raise SystemExit(f"{path} is missing the support-summary markers")
    return text.split(SUMMARY_START, 1)[1].split(SUMMARY_END, 1)[0]


def ci_status(previous: str) -> str:
    """CI state as text: taken from the environment, otherwise left unchanged."""
    status = os.environ.get("SPECTRA_IO_CI_STATUS", "").strip().lower()
    if status in CI_STATUSES:
        return status
    match = re.search(r"\|\s*CI\s*\|\s*([a-z]+)\s*\|", previous)
    if match is not None and match.group(1) in CI_STATUSES:
        return match.group(1)
    return "unknown"


def render_summary(lang: str, counts: dict[str, str], status: str) -> str:
    """Render the text summary table for one README language."""
    labels = SUMMARY_LABELS[lang]
    rows = (
        ("version", f"`{counts['version']}`"),
        ("python", counts["python"]),
        ("license", counts["license"]),
        ("ci", status),
        ("formats", counts["formats"]),
        ("packages", counts["packages"]),
        ("l2", labels["l2_value"].format(counts["l2"])),
    )
    lines = [SUMMARY_START, "", f"| {labels['head']} | {labels['value']} |", "|---|---|"]
    lines.extend(f"| {labels[key]} | {value} |" for key, value in rows)
    lines.extend(["", SUMMARY_END])
    return "\n".join(lines)


def update_summary(path: Path, block: str) -> None:
    """Replace the marker block of one README with ``block``."""
    text = path.read_text(encoding="utf-8")
    head, rest = text.split(SUMMARY_START, 1)
    _, tail = rest.split(SUMMARY_END, 1)
    path.write_text(f"{head}{block}{tail}", encoding="utf-8", newline="\n")


def main() -> int:
    entries = discover()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(entries), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT} ({len(entries)} formats)")

    counts = summary_counts()
    for name, lang in SUMMARY_TARGETS:
        path = ROOT / name
        block = render_summary(lang, counts, ci_status(summary_markers(path)))
        update_summary(path, block)
        print(f"wrote {path} (support summary)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
