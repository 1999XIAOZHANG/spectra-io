"""Synthetic fixture generators.

Every generator must be deterministic: the same input always produces the same
bytes. The committed test fixtures are regenerated from these functions, and CI
verifies that they match.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path

Generator = Callable[[Path], None]


def _discover_generators() -> dict[str, Generator]:
    """Find generators by convention instead of a hand-maintained table.

    A generator lives in ``fixtures_gen/<key_with_underscores>.py`` and is
    called ``generate_<key_with_underscores>``. Adding a fixture therefore
    means adding one module, never editing this package.
    """
    generators: dict[str, Generator] = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        stem = path.stem
        if stem.startswith("_") or stem == "cfb":
            continue
        module = importlib.import_module(f"{__name__}.{stem}")
        generator = getattr(module, f"generate_{stem}", None)
        if callable(generator):
            generators[stem.replace("_", "-")] = generator
    return generators


#: Format key -> generator, discovered from the modules in this package.
GENERATORS: dict[str, Generator] = _discover_generators()


def generate(format_key: str, path: Path | str) -> Path:
    """Write a fixture for the given format key."""
    try:
        generator = GENERATORS[format_key]
    except KeyError:
        raise KeyError(
            "no fixture generator for {!r}; known: {}".format(
                format_key, ", ".join(sorted(GENERATORS))
            )
        ) from None
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    generator(path)
    return path


def main(argv: list[str] | None = None) -> int:
    """Command line entry point."""
    import argparse
    import tempfile

    parser = argparse.ArgumentParser(prog="fixtures-gen")
    parser.add_argument("format", help="format key, e.g. jcamp-dx")
    parser.add_argument("--out", required=True, help="output file")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="regenerate and compare with the existing file instead of writing it",
    )
    args = parser.parse_args(argv)

    if not args.verify:
        generate(args.format, args.out)
        print(f"wrote {args.out}")
        return 0

    target = Path(args.out)
    if not target.exists():
        print(f"{target} does not exist", flush=True)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        regenerated = Path(tmp) / target.name
        generate(args.format, regenerated)
        same = regenerated.read_bytes() == target.read_bytes()
    if same:
        print(f"{target} is up to date")
        return 0
    print(f"{target} differs from the generator output")
    return 1


__all__ = ["GENERATORS", "generate", "main"]
