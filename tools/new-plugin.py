"""Scaffold a new format plugin.

Usage:

    python tools/new-plugin.py --vendor acme --format acm

This creates the package skeleton, the fixture generator stub, the format
documentation stub and the test stub, so that adding a format is a matter of
filling in the reader.
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PYPROJECT = """
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "spectra-io-{vendor}-{format}"
version = "0.0.1"
description = "{vendor_name} {format} reader for spectra-io"
requires-python = ">=3.10"
license = {{ text = "MIT" }}
authors = [{{ name = "spectra-io contributors" }}]
dependencies = ["spectra-io", "numpy>=1.24"]

[project.entry-points."spectra_io.formats"]
{key} = "{module}:plugin"

[tool.hatch.build.targets.wheel]
packages = ["src/{module}"]
"""

INIT = """
'''{vendor_name} {format} plugin for spectra-io.'''

from __future__ import annotations

from spectra_io import FormatPlugin, PRIORITY_EXTENSION_ONLY

from .constants import EXTENSIONS, MAGIC
from .reader import read_{format}

plugin = FormatPlugin(
    name="{plugin_name}",
    vendor="{vendor_name}",
    extensions=EXTENSIONS,
    magic=MAGIC,
    reader=read_{format},
    writer=None,
    description="{vendor_name} {format} files",
    priority=PRIORITY_EXTENSION_ONLY,
    experimental=True,
)
"""

CONSTANTS = """
'''Constants of the {vendor_name} {format} format.

This file is the single source of truth for the structure of the format.
See docs/provenance.md for the meaning of the confidence levels.
'''

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = {extensions}

#: Leading bytes that identify the format.
MAGIC: tuple[bytes, ...] = ()

# TODO: add every offset the reader relies on, each with a comment naming its
# source and its confidence level.
"""

READER = """
'''Read {vendor_name} {format} files.'''

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset


def read_{format}(path: Path | str) -> Dataset:
    '''Read a {format} file into a Dataset.'''
    raise NotImplementedError("{format} reader is not implemented yet")
"""

TEST = """
'''Tests for the {vendor_name} {format} plugin.'''

from __future__ import annotations

def test_plugin_is_registered():
    from {module} import plugin

    assert plugin.name == "{plugin_name}"
    assert plugin.vendor == "{vendor_name}"
"""

GENERATOR = """
'''Deterministic {vendor_name} {format} fixture generator.'''

from __future__ import annotations

from pathlib import Path


def generate_{key}(path: Path | str) -> None:
    '''Write a deterministic {format} fixture.'''
    raise NotImplementedError("{format} fixture generator is not implemented yet")
"""

DOC = """
# {vendor_name} {format}

Format key: `{key}` · Plugin: `spectra-io-{vendor_slug}-{format}` · Status: **scaffold**

## Container structure

_Describe the file layout here: blocks, headers, offsets._

## What we know

| Element | Detail | Confidence |
|---|---|---|

## Implementation plan

1. Write the synthetic fixture generator.
2. Implement the reader against the generated file.
3. Confirm the structure against a real file, then raise the confidence to
   `verified` and record it in ../provenance.md.

## Open questions

- _What is still unknown about this format?_
"""


def scaffold(vendor: str, fmt: str, vendor_name: str, root: Path) -> list[Path]:
    """Create the skeleton for one new format. Returns the written paths."""
    plugin_name = f"{vendor}-{fmt}"
    key = plugin_name.replace("-", "_")
    module = f"spectra_io_{key}"
    package_dir = root / "packages" / "formats" / vendor / fmt
    source_dir = package_dir / "src" / module

    extensions = "(" + ", ".join(chr(34) + "." + e + chr(34) for e in [fmt]) + ",)"

    written: list[Path] = []

    def write(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        written.append(path)

    write(
        package_dir / "pyproject.toml",
        PYPROJECT.format(
            vendor=vendor,
            format=fmt,
            vendor_name=vendor_name,
            key=key,
            module=module,
        ),
    )
    write(
        source_dir / "__init__.py",
        INIT.format(
            vendor=vendor,
            format=fmt,
            vendor_name=vendor_name,
            key=key,
            module=module,
            plugin_name=plugin_name,
        ),
    )
    write(
        source_dir / "constants.py",
        CONSTANTS.format(vendor_name=vendor_name, format=fmt, extensions=extensions),
    )
    write(source_dir / "reader.py", READER.format(vendor_name=vendor_name, format=fmt))
    write(
        package_dir / "tests" / "test_reader.py",
        TEST.format(
            module=module,
            key=key,
            plugin_name=plugin_name,
            vendor_name=vendor_name,
            format=fmt,
        ),
    )
    write(
        root / "docs" / "formats" / vendor / (fmt + ".md"),
        DOC.format(
            vendor_name=vendor_name,
            format=fmt,
            key=plugin_name,
            vendor_slug=vendor,
        ),
    )
    write(
        root / "tools" / "fixtures-gen" / "src" / "fixtures_gen" / (key + ".py"),
        GENERATOR.format(vendor_name=vendor_name, format=fmt, key=key),
    )
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="new-plugin")
    parser.add_argument("--vendor", required=True, help="vendor directory, e.g. acme")
    parser.add_argument("--format", required=True, help="format name, e.g. acm")
    parser.add_argument("--vendor-name", default=None, help="human readable vendor name")
    parser.add_argument("--root", default=str(ROOT), help="repository root")
    args = parser.parse_args(argv)

    vendor_name = args.vendor_name or args.vendor.title()
    written = scaffold(args.vendor, args.format, vendor_name, Path(args.root))
    print("created:")
    for path in written:
        print(f"  {path}")
    print("")
    print("next steps:")
    print(f"  1. implement the reader in packages/formats/{args.vendor}/{args.format}/src/")
    print("  2. write the fixture generator in tools/fixtures-gen/")
    print(f"  3. document the format in docs/formats/{args.vendor}/{args.format}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
