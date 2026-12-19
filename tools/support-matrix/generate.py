"""Regenerate docs/formats/README.md from the installed plugins and the catalogue.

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
OUTPUT = ROOT / "docs" / "formats" / "README.md"

CLOSED_STATUSES = {"rejected", "covered", "archived"}

#: Cell rendered for a plugin declared ``experimental=True``.
EXPERIMENTAL_EVIDENCE = "synthetic samples (experimental)"

HEADER = "# Format support matrix"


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


def main() -> int:
    entries = discover()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(entries), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT} ({len(entries)} formats)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
