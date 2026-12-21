"""Audit the PEP 621 metadata of every publishable package.

Usage:

    python tools/release/check-metadata.py
    python tools/release/check-metadata.py --tag v1.6.0

Every package under ``packages/`` is a separate distribution, so every
package has to carry the full metadata on its own: a README, an SPDX license
expression plus the license file, classifiers, project URLs, keywords and an
a lower bound on the internal ``spectra-io`` dependency. This script is the
gate that keeps that true; CI runs it.

Requires Python 3.11+ because it uses ``tomllib``.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ROOT / "packages"
CORE = PACKAGES / "core" / "pyproject.toml"

REQUIRED_PYTHON = ">=3.10"
REQUIRED_LICENSE = "MIT"
REQUIRED_URLS = ("Homepage", "Documentation", "Repository", "Issues", "Changelog")
REQUIRED_CLASSIFIERS = (
    "Development Status ::",
    "Intended Audience ::",
    "Programming Language :: Python :: 3",
    "Topic :: Scientific/Engineering ::",
)
#: Packages that legitimately ship no plugin entry point.
NO_ENTRY_POINT = {"spectra-io-core"}
INTERNAL_DEPENDENCY = re.compile(r"^spectra-io(?:-[a-z0-9]+)*$")
#: A module-level version literal; every one of them must match pyproject.
VERSION_LITERAL = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.MULTILINE)


def distribution_name(requirement: str) -> str:
    """``'spectra-io[extra]>=1.4,<2'`` -> ``'spectra-io'``."""
    return re.split(r"[\[<>=!~;\s]", requirement, maxsplit=1)[0].strip().lower()


def find_packages() -> list[Path]:
    return sorted(path.parent for path in PACKAGES.rglob("pyproject.toml"))


def check_package(package_dir: Path, version: str) -> list[str]:
    problems: list[str] = []
    path = package_dir / "pyproject.toml"
    project = tomllib.loads(path.read_text(encoding="utf-8")).get("project", {})

    def require(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    name = project.get("name", "")
    require(bool(name), "project.name is missing")
    require(name.startswith("spectra-io"), f"name {name!r} is outside the spectra-io namespace")
    require(project.get("version") == version, f"version is not the workspace version {version}")
    require(bool(project.get("description")), "project.description is missing")

    require(project.get("readme") == "README.md", 'readme must be "README.md"')
    require((package_dir / "README.md").is_file(), "README.md is missing")

    require(
        project.get("requires-python") == REQUIRED_PYTHON,
        f"requires-python is not {REQUIRED_PYTHON}",
    )
    require(project.get("license") == REQUIRED_LICENSE, "license must be the SPDX string 'MIT'")
    require(project.get("license-files") == ["LICENSE"], 'license-files must be ["LICENSE"]')
    require((package_dir / "LICENSE").is_file(), "LICENSE is missing")

    require(bool(project.get("authors")), "project.authors is missing")
    require(bool(project.get("keywords")), "project.keywords is missing")

    classifiers = project.get("classifiers") or []
    for prefix in REQUIRED_CLASSIFIERS:
        require(
            any(classifier.startswith(prefix) for classifier in classifiers),
            f"classifier {prefix!r} is missing",
        )
    require(
        not any(classifier.startswith("License ::") for classifier in classifiers),
        "License :: classifiers are superseded by the license expression (PEP 639)",
    )

    urls = project.get("urls") or {}
    for key in REQUIRED_URLS:
        require(bool(urls.get(key)), f"project.urls.{key} is missing")

    dependencies = project.get("dependencies") or []
    for dependency in dependencies:
        internal = INTERNAL_DEPENDENCY.match(distribution_name(dependency))
        if internal and ">=" not in dependency:
            problems.append(f"internal dependency {dependency!r} needs a lower bound")

    for extra, requirements in (project.get("optional-dependencies") or {}).items():
        require(extra == extra.lower(), f"extra {extra!r} must be lowercase")
        require(bool(requirements), f"extra {extra!r} is empty")

    has_entry_points = bool(project.get("entry-points") or project.get("scripts"))
    require(has_entry_points or name in NO_ENTRY_POINT, "no entry point is declared")

    # One version, one place: pyproject is the source of truth, so any
    # __version__ literal in the sources has to repeat it exactly.
    for source in sorted((package_dir / "src").rglob("*.py")):
        for literal in VERSION_LITERAL.findall(source.read_text(encoding="utf-8")):
            require(
                literal == version,
                f"{source.relative_to(package_dir).as_posix()}: __version__ is {literal!r}, "
                f"not {version!r}",
            )

    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check-metadata")
    parser.add_argument("--tag", default=None, help="release tag, e.g. v1.6.0")
    args = parser.parse_args(argv)

    version = tomllib.loads(CORE.read_text(encoding="utf-8"))["project"]["version"]
    problems: list[str] = []

    if args.tag is not None:
        tag = args.tag.strip()
        expected = f"v{version}"
        if tag != expected:
            problems.append(f"tag {tag!r} does not match the workspace version ({expected})")

    packages = find_packages()
    for package_dir in packages:
        package = package_dir.relative_to(ROOT).as_posix()
        for problem in check_package(package_dir, version):
            problems.append(f"{package}: {problem}")

    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"\n{len(problems)} metadata problem(s) in {len(packages)} packages", file=sys.stderr)
        return 1

    print(f"metadata ok: {len(packages)} packages at version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
