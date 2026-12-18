"""Dump an XLSX worksheet with openpyxl as neutral JSON.

The payload is the raw cell grid of the active sheet: the test decides which
column is the axis, exactly as the Excel reader's documented rule does.
"""

from __future__ import annotations

import argparse
import json

import openpyxl


def _cell(value: object) -> object:
    if value is None or isinstance(value, bool | int | float | str):
        if isinstance(value, float) and value != value:  # NaN is not JSON
            return None
        return value
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    payload: dict[str, object] = {
        "oracle": "openpyxl.load_workbook",
        "tool": "openpyxl",
        "version": getattr(openpyxl, "__version__", "unknown"),
        "format": "excel",
        "ok": True,
    }
    try:
        workbook = openpyxl.load_workbook(args.input, read_only=True, data_only=True)
    except Exception as exc:
        payload.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        print(json.dumps(payload))
        return 0

    try:
        sheet = workbook.active
        payload["sheet"] = sheet.title
        payload["rows"] = [
            [_cell(value) for value in row] for row in sheet.iter_rows(values_only=True)
        ]
    except Exception as exc:
        payload.update(ok=False, error=f"{type(exc).__name__}: {exc}")
    finally:
        workbook.close()

    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
