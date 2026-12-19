#!/usr/bin/env python3
"""Fail when the repository contains material that must not be published.

The release tree is the public repository. Working notes, acceptance
snapshots, batch patches, local environments, editor droppings, secrets and
marketing prose do not belong in it; this script is the gate that keeps them
out. It uses the standard library only, so CI can run it before ``uv sync``.

Rules, in order:

  path     forbidden directories and file names (``docs/research/``,
           ``*.patch``, ``.venv``, ``manifest.json`` outside the corpus ...)
  size     tracked files above the size limit
  secret   token / private-key / password shapes, credential files
  private  absolute home paths, internal hosts, shared-disk paths
  tone     marketing and self-congratulation phrases, emoji piles

Usage::

    python tools/release/check_clean.py              # check the tree
    python tools/release/check_clean.py --fix        # delete fixable leftovers
    python tools/release/check_clean.py --strict     # warnings become failures
    python tools/release/check_clean.py --rules      # list every rule
    python tools/release/check_clean.py --json out.json

``--fix`` only removes untracked caches, logs and editor files. Everything
else is reported with the file and line so a human decides. To silence a
single line on purpose, append ``release-check: allow <reason>`` to it.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

#: Files that define the rules and therefore quote the words they ban.
RULE_FILES = {
    "tools/release/check_clean.py",
    "docs/release/clean-release-checklist.md",
}

#: Text files that are scanned line by line.
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".rst",
    ".toml",
    ".yml",
    ".yaml",
    ".json",
    ".cfg",
    ".ini",
    ".sh",
    ".txt",
    ".svg",
    ".cff",
    ".typed",
    ".xy",
    ".xrdml",
    ".vms",
    ".def",
}

#: Paths that are allowed to exist despite matching a forbidden pattern.
PATH_EXCEPTIONS = {
    "tests/corpus/external/manifest.json",
    "docs/release/clean-release-checklist.md",
}

MAX_BYTES = 1024 * 1024

FORBIDDEN_PATHS = (
    (r"(^|/)docs/research(/|$)", "内部研究笔记不应发布"),
    (r"(^|/)docs/testing(/|$)", "内部测试报告与快照不应发布"),
    (r"(^|/)release-artifacts(/|$)", "发布过程产物不应入库"),
    (r"(^|/)reports?(/|$)", "报告目录不应入库"),
    (r"(^|/)tools/acceptance(/|$)", "版本专用验收脚本与清单不应入库"),
    (r"\.(patch|diff|mbox|rej|orig)$", "补丁文件不应入库，走 PR"),
    (r"\.(log|tmp|bak|swp|swo|pyc|pyo)$", "日志与临时文件不应入库"),
    (
        r"(^|/)(\.venv|venv|env|__pycache__|\.pytest_cache|\.ruff_cache|\.mypy_cache)(/|$)",
        "本地环境与缓存不应入库",
    ),
    (r"(^|/)(\.idea|\.vscode|node_modules)(/|$)", "编辑器与前端构建产物不应入库"),
    (r"(^|/)\.DS_Store$", "macOS 编辑器残留不应入库"),
    (r"(^|/)\.env(\.|$)", "环境变量文件不应入库"),
    (r"(^|/)(\.netrc|\.pypirc|credentials\.json|id_rsa|id_ed25519)$", "凭据文件不应入库"),
    (r"\.(pem|key|p12|pfx)$", "私钥与证书私钥不应入库"),
)

MANIFEST_ALLOWED = {"tests/corpus/external/manifest.json"}

SECRET_PATTERNS = (
    (r"gh[pousr]_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub fine-grained token"),
    (r"glpat-[A-Za-z0-9_-]{16,}", "GitLab token"),
    (r"AKIA[0-9A-Z]{16}", "AWS access key id"),
    (r"sk-[A-Za-z0-9]{20,}", "generic secret key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key block"),
    (
        r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*"
        r"[\"'][^\"'\s]{8,}[\"']",
        "hard-coded credential",
    ),
)

PRIVATE_PATTERNS = (
    (r"/home/[A-Za-z0-9._-]+/", "绝对家目录路径"),
    (r"/Users/[A-Za-z0-9._-]+/", "绝对家目录路径"),
    (r"[A-Za-z]:\\\\?Users\\\\?[A-Za-z0-9._-]+", "Windows 家目录路径"),
    (r"/trae/shared", "团队共享目录路径"),
    (r"\bagv2_[0-9a-f]{20,}\b", "内部 Agent ID"),
    (r"\bTRAE_[A-Z_]+\b", "内部环境变量名"),
    (r"(?i)https?://[A-Za-z0-9.-]*\.(internal|corp|local|lan)\b", "内部主机名"),
    (
        r"\b[A-Za-z0-9._%+-]+@(?!example\.(com|org)|.*\.invalid|noreply)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "个人邮箱",
    ),
)

TONE_PATTERNS = (
    (r"全面(覆盖|支持|升级|赋能)", "空泛的“全面”表述，写具体格式或能力"),
    (r"无缝(集成|衔接|对接|体验)", "空泛的“无缝”表述，写实际行为"),
    (r"(赋能|颠覆|一网打尽|应有尽有|开箱即用|一站式|极致|打造)", "营销词，改成可验证的事实"),
    (r"(业界|行业|世界)(领先|首个|唯一|最强)", "夸张断言，去掉或补可核查依据"),
    (r"(最全|最强|唯一支持|领先于|领先|无人能及)", "夸张断言，去掉或补可核查依据"),
    (
        r"(?i)\b(seamless(ly)?|empower(s|ed|ing)?|revolution(ary)?|game.changing)\b",
        "marketing adjective",
    ),
    (
        r"(?i)\b(cutting.edge|world.class|state.of.the.art|best.in.class|unparalleled)\b",
        "marketing adjective",
    ),
    (r"(?i)\b(blazing(ly)? fast|effortless(ly)?|delightful|delight)\b", "marketing adjective"),
    (r"(?i)\bwe are (excited|thrilled|proud) to (announce|share)\b", "announcement voice"),
    (r"(?i)\bwave\s+(patch|integration)\b", "内部批次流程用语"),
    (r"验收对照|证据等级|已收口|本批次|批次 [A-Z0-9]", "内部流程用语，改成对外可读的描述"),
    (
        r"(?i)do not edit by hand|generated by tools/",
        "文档自我说明，删掉生成器说明",
    ),
    (r"(?i)\b(comprehensive|powerful|robust)(ly)?\b", "空泛形容词，写具体能力"),
)

EMOJI = re.compile("[\U0001f000-\U0001faff]")
SUPPRESS = re.compile(r"release-check:\s*allow")

#: Lock files must resolve from PyPI only; a local mirror must never be published.
LOCK_FILES = {"uv.lock", "poetry.lock", "Pipfile.lock"}
ALLOWED_LOCK_HOSTS = ("pypi.org", "files.pythonhosted.org")
LOCK_URL = re.compile(r"https?://([A-Za-z0-9.-]+)")
LOCK_INDEX = re.compile(r"(?i)\b(index-url|extra-index-url|mirrors\.)")

FIXABLE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
FIXABLE_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp", ".bak", ".swp", ".swo", ".orig", ".rej"}

#: Never deleted by ``--fix``: environments and the user's own instrument files.
FIX_KEEP = {".venv", "venv", "env", "node_modules"}
FIX_KEEP_PATHS = ("tests/fixtures/local/", "fixtures/private/")


@dataclass
class Finding:
    rule: str
    path: str
    message: str
    line: int | None = None
    severity: str = "error"


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    scanned: int = 0

    def add(self, finding: Finding) -> None:
        self.findings.append(finding)

    @property
    def errors(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "warning"]


def git(*args: str) -> list[str]:
    """Return one entry per line, or an empty list when git is unavailable."""
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line for line in completed.stdout.splitlines() if line]


def release_files() -> list[str]:
    """Tracked files plus untracked files that are not ignored."""
    tracked = git("ls-files")
    untracked = git("ls-files", "--others", "--exclude-standard")
    seen = dict.fromkeys([*tracked, *untracked])
    return sorted(seen)


def check_paths(files: list[str], report: Report) -> None:
    for name in files:
        if name in PATH_EXCEPTIONS:
            continue
        for pattern, message in FORBIDDEN_PATHS:
            if re.search(pattern, name):
                report.add(Finding("path", name, message))
                break
        if Path(name).name == "manifest.json" and name not in MANIFEST_ALLOWED:
            report.add(
                Finding(
                    "path",
                    name,
                    "manifest.json 只允许作为外部样本登记表出现；内部交付清单不入库",
                )
            )


def check_sizes(files: list[str], report: Report) -> None:
    for name in files:
        path = ROOT / name
        if not path.is_file():
            continue
        size = path.stat().st_size
        if size > MAX_BYTES:
            report.add(
                Finding(
                    "size",
                    name,
                    f"{size / 1024 / 1024:.1f} MiB 超过 {MAX_BYTES // 1024} KiB；"
                    "大样本用生成器合成，不要入库",
                )
            )


def mask(match: str) -> str:
    """Describe a secret without reproducing it."""
    return f"命中 {len(match)} 字符，内容已隐去"


def check_content(files: list[str], report: Report) -> None:
    for name in files:
        if name in RULE_FILES:
            continue
        path = ROOT / name
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        report.scanned += 1
        for number, line in enumerate(text.splitlines(), start=1):
            if SUPPRESS.search(line):
                continue
            for pattern, label in SECRET_PATTERNS:
                found = re.search(pattern, line)
                if found:
                    report.add(
                        Finding(
                            "secret",
                            name,
                            f"{label}：{mask(found.group(0))}",
                            line=number,
                        )
                    )
            for pattern, label in PRIVATE_PATTERNS:
                found = re.search(pattern, line)
                if found:
                    report.add(Finding("private", name, f"{label}：{found.group(0)}", line=number))
            for pattern, label in TONE_PATTERNS:
                found = re.search(pattern, line)
                if found:
                    report.add(Finding("tone", name, f"{label}（{found.group(0)}）", line=number))
            marks = EMOJI.findall(line)
            if len(marks) >= 3 and not line.lstrip().startswith("|"):
                report.add(
                    Finding(
                        "tone",
                        name,
                        f"一行 {len(marks)} 个 emoji，README 与 docs 不放表情符号",
                        line=number,
                    )
                )


def fix(report: Report) -> int:
    """Delete untracked and ignored caches, logs and editor files.

    Tracked files, virtualenvs and ``tests/fixtures/local/`` are never touched.
    Returns the number of files removed.
    """
    removed = 0
    candidates = git("ls-files", "--others", "--exclude-standard") + git(
        "ls-files", "--others", "--ignored", "--exclude-standard"
    )
    for name in dict.fromkeys(candidates):
        path = ROOT / name
        if not path.is_file():
            continue
        if set(path.relative_to(ROOT).parts) & FIX_KEEP:
            continue
        if any(name.startswith(prefix) for prefix in FIX_KEEP_PATHS):
            continue
        parts = set(path.relative_to(ROOT).parts[:-1])
        if (
            path.suffix in FIXABLE_SUFFIXES
            or path.name == ".DS_Store"
            or bool(parts & FIXABLE_DIRS)
        ):
            path.unlink()
            removed += 1
    for leftover in sorted(ROOT.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        if leftover.name in FIXABLE_DIRS and leftover.is_dir() and ".git" not in leftover.parts:
            try:
                leftover.rmdir()
            except OSError:
                pass
    if removed:
        report.add(Finding("fix", "-", f"已删除 {removed} 个本地残留文件"))
    return removed


def check_lock_files(files: list[str], report: Report) -> None:
    """A published lock file may only point at PyPI, never at a local mirror."""
    for name in files:
        if Path(name).name not in LOCK_FILES:
            continue
        path = ROOT / name
        if not path.is_file():
            continue
        report.scanned += 1
        hits: list[tuple[int, str]] = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if SUPPRESS.search(line):
                continue
            index_hit = LOCK_INDEX.search(line)
            host_hit = LOCK_URL.search(line)
            if index_hit:
                hits.append((number, f"镜像或 index 配置（{index_hit.group(0)}）"))
            elif host_hit and not host_hit.group(1).endswith(ALLOWED_LOCK_HOSTS):
                hits.append((number, f"下载地址指向 {host_hit.group(1)}"))
        if hits:
            first_line, first_reason = hits[0]
            report.add(
                Finding(
                    "lock",
                    name,
                    f"{len(hits)} 处不指向 pypi.org：首处第 {first_line} 行{first_reason}；"
                    "用 uv lock --default-index https://pypi.org/simple 重新生成",
                    line=first_line,
                )
            )


def render(report: Report) -> str:
    lines: list[str] = []
    width = max((len(item.path) for item in report.findings), default=0)
    for item in sorted(report.findings, key=lambda entry: (entry.path, entry.line or 0)):
        where = item.path if item.line is None else f"{item.path}:{item.line}"
        lines.append(f"{where:<{width}}  [{item.rule:<7}] {item.message}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_clean",
        description="检查发布树是否只含可对外发布的内容。",
    )
    parser.add_argument("--fix", action="store_true", help="删除缓存、日志与编辑器残留")
    parser.add_argument("--strict", action="store_true", help="把 warning 也当作失败")
    parser.add_argument("--rules", action="store_true", help="列出全部规则后退出")
    parser.add_argument("--json", metavar="PATH", help="把结果写成 JSON")
    parser.add_argument("--quiet", action="store_true", help="只在失败时输出")
    args = parser.parse_args(argv)

    if args.rules:
        for pattern, message in FORBIDDEN_PATHS:
            print(f"path    {pattern:<62} {message}")
        for pattern, label in SECRET_PATTERNS:
            print(f"secret  {pattern[:62]:<62} {label}")
        for pattern, label in PRIVATE_PATTERNS:
            print(f"private {pattern[:62]:<62} {label}")
        for pattern, label in TONE_PATTERNS:
            print(f"tone    {pattern[:62]:<62} {label}")
        print(f"size    文件大于 {MAX_BYTES // 1024} KiB")
        print(f"lock    {' '.join(sorted(LOCK_FILES))} 只允许指向 pypi.org")
        return 0

    report = Report()
    if args.fix:
        fix(report)
        report.findings = [item for item in report.findings if item.rule == "fix"]

    files = release_files()
    check_paths(files, report)
    check_sizes(files, report)
    check_content(files, report)
    check_lock_files(files, report)

    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "scanned": report.scanned,
                    "findings": [item.__dict__ for item in report.findings],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    errors = report.errors
    failed = bool(errors) or (args.strict and bool(report.warnings))
    if not args.quiet or failed:
        if report.findings:
            print(render(report))
            print()
        print(
            f"扫描 {report.scanned} 个文本文件，{len(errors)} 个错误，"
            f"{len(report.warnings)} 个警告。"
        )
    if failed:
        print("\n处理方式：")
        print("  1. 内部记录、验收快照、批次补丁：从发布树删除，改放共享目录或 CI artifact。")
        print("  2. 缓存与编辑器残留：python tools/release/check_clean.py --fix")
        print("  3. 密钥：立即撤销并轮换，再从文件与 Git 历史中清除；不要在 PR 里贴出内容。")
        print("  4. 营销措辞：改成可验证的事实，或在该行加 release-check: allow <理由>。")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
