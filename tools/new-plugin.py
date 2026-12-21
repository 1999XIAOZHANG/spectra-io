"""Scaffold a new format plugin.

Usage:

    python tools/new-plugin.py --vendor acme --format acm

This creates the package skeleton, the fixture generator stub, the format
documentation stub and the test stub, so that adding a format is a matter of
filling in the reader.
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PYPROJECT = """
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "spectra-io-{vendor}-{format}"
version = "{version}"
description = "{vendor_name} {format} reader for spectra-io"
readme = "README.md"
requires-python = ">=3.10"
license = "MIT"
license-files = ["LICENSE"]
authors = [{{ name = "spectra-io contributors" }}]
keywords = ["spectroscopy", "file-format", "{vendor}", "spectra-io"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Science/Research",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Topic :: Scientific/Engineering :: Chemistry",
    "Topic :: Scientific/Engineering :: Physics",
]
dependencies = ["spectra-io-core{dependency_spec}", "numpy>=1.24"]

[project.urls]
Homepage = "https://github.com/1999XIAOZHANG/spectra-io"
Documentation = "https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/{vendor}/{format}.md"
Repository = "https://github.com/1999XIAOZHANG/spectra-io"
Issues = "https://github.com/1999XIAOZHANG/spectra-io/issues"
Changelog = "https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md"

[project.entry-points."spectra_io.formats"]
{key} = "{module}:plugin"

[tool.hatch.build.targets.wheel]
packages = ["src/{module}"]
core-metadata-version = "2.4"

[tool.hatch.build.targets.sdist]
core-metadata-version = "2.4"
"""

README = """
# spectra-io-{vendor}-{format}

{vendor_name} {format} reader for spectra-io. Part of
[spectra-io](https://github.com/1999XIAOZHANG/spectra-io), a vendor-agnostic I/O
layer for spectroscopy and instrument data.

| | |
|---|---|
| Plugin name | `{plugin_name}` |
| Entry point | `{key}` |
| Extensions | `.{format}` |
| Capabilities | read only |
| Entry point group | `spectra_io.formats` |
| Status | scaffold |

## Install

This package is not published to PyPI. Work from a checkout of the repository:

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
```

## Usage

```python
from spectra_io import read_dataset

dataset = read_dataset("scan.{format}")
print(dataset.signals[0].values[:5])
```

The package registers itself through the `spectra_io.formats` entry point, so
`spectra_io.list_formats()` finds it as soon as it is installed in the
workspace virtualenv.

## Documentation

- Format specification: [docs/formats/{vendor}/{format}.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/{vendor}/{format}.md)
- Support matrix: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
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


def workspace_version(root: Path) -> str:
    """The version every package in the workspace shares (from packages/core)."""
    for candidate in (root, ROOT):
        pyproject = candidate / "packages" / "core" / "pyproject.toml"
        if pyproject.is_file():
            match = re.search(r'^version = "([^"]+)"', pyproject.read_text(), re.MULTILINE)
            if match is not None:
                return match.group(1)
    return "0.0.1"


def scaffold(vendor: str, fmt: str, vendor_name: str, root: Path) -> list[Path]:
    """Create the skeleton for one new format. Returns the written paths."""
    plugin_name = f"{vendor}-{fmt}"
    key = plugin_name.replace("-", "_")
    module = f"spectra_io_{key}"
    package_dir = root / "packages" / "formats" / vendor / fmt
    source_dir = package_dir / "src" / module
    version = workspace_version(root)
    dependency_spec = f">={version}"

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
            version=version,
            dependency_spec=dependency_spec,
        ),
    )
    write(
        package_dir / "README.md",
        README.format(
            vendor=vendor,
            format=fmt,
            vendor_name=vendor_name,
            key=key,
            plugin_name=plugin_name,
        ),
    )
    license_file = ROOT / "LICENSE"
    if license_file.is_file():
        shutil.copyfile(license_file, package_dir / "LICENSE")
        written.append(package_dir / "LICENSE")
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
