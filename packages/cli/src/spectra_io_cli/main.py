"""The `spectra-io` command line interface."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from spectra_io import (
    AmbiguousFormatError,
    KnownButRejectedError,
    SpectraIOError,
    __version__,
    convert,
    default_registry,
    list_formats,
    read_dataset,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spectra-io",
        description="Read, inspect and convert spectroscopy data files.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    formats = sub.add_parser("formats", help="list the formats that are installed")
    formats.add_argument("--json", action="store_true", help="machine readable output")

    info = sub.add_parser("info", help="show what is inside a file or directory")
    info.add_argument("path")
    info.add_argument("--format", default=None, help="force a plugin instead of sniffing")

    inspect = sub.add_parser(
        "inspect", help="dump everything known about a file or directory as JSON"
    )
    inspect.add_argument("path")
    inspect.add_argument("--format", default=None, help="force a plugin instead of sniffing")

    read = sub.add_parser("read", help="read a file or directory and print a summary or CSV")
    read.add_argument("path")
    read.add_argument("--format", default=None, help="force a plugin instead of sniffing")
    read.add_argument("--csv", action="store_true", help="print the data as CSV")

    conv = sub.add_parser("convert", help="convert a file or directory into another format")
    conv.add_argument("src")
    conv.add_argument("dst")
    conv.add_argument("--src-format", default=None)
    conv.add_argument("--dst-format", default=None)

    export = sub.add_parser("export", help="export a file or directory to CSV or JSON")
    export.add_argument("path")
    export.add_argument("--to", default="csv", choices=["csv", "json"])
    export.add_argument("--out", default=None, help="output file (default: stdout)")
    export.add_argument("--format", default=None, help="force a plugin instead of sniffing")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # A plugin that failed to import is a degradation, not a crash: report it
    # once on stderr and keep working with the plugins that did load.
    for warning in default_registry().warnings:
        print(f"warning: {warning}", file=sys.stderr)
    try:
        if args.command == "formats":
            return cmd_formats(args)
        if args.command == "info":
            return cmd_info(args)
        if args.command == "inspect":
            return cmd_inspect(args)
        if args.command == "read":
            return cmd_read(args)
        if args.command == "convert":
            return cmd_convert(args)
        if args.command == "export":
            return cmd_export(args)
    except KnownButRejectedError as exc:
        print(f"error: {exc}", file=sys.stderr)
        if exc.reason:
            print(f"reason: {exc.reason}", file=sys.stderr)
        if exc.suggestion:
            print(f"hint: {exc.suggestion}", file=sys.stderr)
        return 1
    except AmbiguousFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        if exc.candidates:
            print("candidates: " + ", ".join(exc.candidates), file=sys.stderr)
        return 1
    except SpectraIOError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc.strerror or exc}", file=sys.stderr)
        return 1
    return 2


def cmd_formats(args: argparse.Namespace) -> int:
    plugins = list_formats()
    if args.json:
        payload = [
            {
                "name": p.name,
                "vendor": p.vendor,
                "extensions": list(p.extensions),
                "read": p.can_read,
                "write": p.can_write,
                "experimental": p.experimental,
                "description": p.description,
            }
            for p in plugins
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    header = "{:<16} {:<18} {:<6} {:<6} {}".format(
        "format", "vendor", "read", "write", "extensions"
    )
    print(header)
    for p in plugins:
        extensions = " ".join(p.extensions)
        if p.experimental:
            extensions = extensions + " (experimental)"
        row = (
            f"{p.name:<16} {p.vendor:<18} {yes_no(p.can_read):<6} "
            f"{yes_no(p.can_write):<6} {extensions}"
        )
        print(row)
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    dataset = read_dataset(args.path, format=args.format)
    provenance = dataset.provenance
    format_name = provenance.format_name if provenance else "unknown"
    producer = provenance.producer if provenance else "unknown"
    x_unit = dataset.x.unit or "unknown"
    print(f"file        : {Path(args.path).name}")
    print(f"format      : {format_name}")
    print(f"producer    : {producer}")
    print(f"points      : {dataset.n_points}")
    print(f"series      : {dataset.n_series}")
    print(f"x unit      : {x_unit}")
    print(f"x range     : {dataset.x.values.min():.6g} .. {dataset.x.values.max():.6g}")
    if dataset.z is not None:
        print("z axis      : {} ({})".format(dataset.z.values.size, dataset.z.unit or "?"))
    if dataset.metadata:
        print("metadata    :")
        for key in sorted(dataset.metadata):
            print(f"  {key} = {dataset.metadata[key]}")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    dataset = read_dataset(args.path, format=args.format)
    provenance = dataset.provenance
    payload = {
        "file": str(Path(args.path).name),
        "format": provenance.format_name if provenance else None,
        "producer": provenance.producer if provenance else None,
        "notes": list(provenance.notes) if provenance else [],
        "n_points": dataset.n_points,
        "n_series": dataset.n_series,
        "x": {
            "unit": dataset.x.unit,
            "label": dataset.x.label,
            "first": float(dataset.x.values[0]) if dataset.n_points else None,
            "last": float(dataset.x.values[-1]) if dataset.n_points else None,
        },
        "metadata": _jsonable(dict(dataset.metadata)),
    }
    if dataset.z is not None:
        payload["z"] = {
            "unit": dataset.z.unit,
            "label": dataset.z.label,
            "values": [float(value) for value in dataset.z.values],
        }
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_read(args: argparse.Namespace) -> int:
    dataset = read_dataset(args.path, format=args.format)
    if not args.csv:
        print(f"{dataset.n_points} points, {dataset.n_series} series")
        for index, (x, y) in enumerate(dataset.iter_series()):
            summary = f"series {index}: y[0]={y[0]:.6g} y[-1]={y[-1]:.6g} x[0]={x[0]:.6g}"
            print(summary)
        return 0

    _write_csv(dataset, sys.stdout)
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    convert(args.src, args.dst, src_format=args.src_format, dst_format=args.dst_format)
    print(f"wrote {args.dst}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    dataset = read_dataset(args.path, format=args.format)
    if args.to == "json":
        payload = {
            "x": [float(value) for value in dataset.x.values],
            "x_unit": dataset.x.unit,
            "series": [
                [float(value) for value in dataset.to_2d()[:, index]]
                for index in range(dataset.n_series)
            ],
        }
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    else:
        import io

        buffer = io.StringIO()
        _write_csv(dataset, buffer)
        text = buffer.getvalue()

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 0


def _write_csv(dataset, stream) -> None:
    """Write a dataset as CSV to a text stream."""
    writer = csv.writer(stream, lineterminator="\n")
    header = ["x"] + [f"y{index}" for index in range(dataset.n_series)]
    writer.writerow(header)
    x = dataset.x.values
    values = dataset.to_2d()
    for row in range(dataset.n_points):
        writer.writerow([repr(float(x[row]))] + [repr(float(value)) for value in values[row]])


def _jsonable(mapping: dict) -> dict:
    """Make a metadata mapping JSON serialisable."""
    result: dict = {}
    for key, value in mapping.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            result[key] = value
        elif isinstance(value, (list, tuple)):
            result[key] = [_jsonable_item(item) for item in value]
        elif isinstance(value, dict):
            result[key] = _jsonable(value)
        else:
            result[key] = str(value)
    return result


def _jsonable_item(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def yes_no(value: bool) -> str:
    return "yes" if value else "no"
