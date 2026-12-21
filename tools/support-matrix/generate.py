"""Regenerate docs/formats/README.md from the installed plugins and the catalogue.

The `Evidence` column is not inferred from the code: every format key takes its
level from ``docs/formats/evidence.json``, which is cross-checked against the
committed corpus by ``tests/conformance/test_corpus_evidence.py``.

Usage:

    python tools/support-matrix/generate.py
"""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORMATS_DIR = ROOT / "packages" / "formats"
CATALOGUE = ROOT / "docs" / "formats" / "catalogue.json"
EVIDENCE = ROOT / "docs" / "formats" / "evidence.json"
OUTPUT = ROOT / "docs" / "formats" / "README.md"

CLOSED_STATUSES = {"rejected", "covered", "archived"}

#: Cell rendered for each level in ``docs/formats/evidence.json``.
EVIDENCE_CELLS = {
    "real-l2": "real samples (corpus)",
    "known-gap": "real file rejected (known gap)",
    "external": "external corpus (manifest)",
    "synthetic": "synthetic samples",
    "none": "not declared",
}

#: Suffix for ``synthetic``: what the plugin itself claims about its maturity.
DECLARED_SUFFIX = {"experimental": " (experimental)", "silent": " (not declared)"}

HEADER = "# Format support matrix"

FOOTNOTE = [
    "`Evidence` 列取自 [evidence.json](evidence.json)，它是每个格式验证级别的唯一真源，"
    "逐条对应 `tests/corpus/` 下可复核的字节或清单；级别定义见 "
    "[tests/corpus/README.md](../../tests/corpus/README.md)。",
    "",
    "- `real samples (corpus)`：真实文件已入库，关键字段由 "
    "`tests/conformance/test_corpus_l2.py` 断言。",
    "- `real file rejected (known gap)`：真实文件已入库，但读取器当前明确拒绝，不计入 L2。",
    "- `external corpus (manifest)`：只在 `tests/corpus/external/manifest.json` 里登记"
    "来源、许可与 sha256，载荷不入库，不构成 L2。",
    "- `synthetic samples (experimental)`：只有 `tools/fixtures-gen` 生成的合成样本，"
    "插件用 `experimental=True` 声明了这一点。",
    "- `synthetic samples (not declared)`：同样只有合成样本，但插件没有声明 "
    "`experimental`；这不代表已用真实文件验证过。",
    "- `not declared`：没有登记任何验证级别。",
]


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


def evidence_cell(plugin: object, evidence: dict[str, str]) -> str:
    """Render the Evidence cell for one plugin from the evidence file."""
    level = evidence.get(plugin.name, "none")
    cell = EVIDENCE_CELLS[level]
    if level == "synthetic":
        cell += DECLARED_SUFFIX["experimental" if plugin.experimental else "silent"]
    return cell


def render(entries: list[object]) -> str:
    """Render the matrix: every installed plugin and the formats it reads or writes."""
    evidence = load_evidence()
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
                evidence_cell(plugin, evidence),
                plugin.name.replace("-", "-"),
            )
        )
    lines.append("")
    if entries:
        lines.extend(FOOTNOTE)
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


def load_evidence() -> dict[str, str]:
    """Format key -> level, from the single source of truth."""
    data = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    return {key: str(level) for key, level in data["formats"].items()}


def load_catalogue() -> dict:
    """The format catalogue: one entry per known format and its status."""
    if not CATALOGUE.exists():
        return {}
    try:
        return json.loads(CATALOGUE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def main() -> int:
    entries = discover()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(entries), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT} ({len(entries)} formats)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
