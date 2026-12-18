"""Dump RData variables with the MIT-licensed ``rdata`` package.

This is the fallback oracle for environments without R. It parses the object
returned by ``load()`` from a workspace file (``.rda``/``.RData``).
"""

from __future__ import annotations

import argparse
import json
import warnings

import numpy as np
import rdata


def _variable(value: object) -> dict[str, object] | None:
    filled = getattr(value, "filled", None)
    if callable(filled):
        value = filled(np.nan)
    array = np.asarray(value)
    if array.dtype.kind not in "biufc":
        return None
    return {
        "shape": list(array.shape),
        "values": np.asarray(array, dtype=np.float64).tolist(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    payload: dict[str, object] = {
        "oracle": "rdata.read_rda",
        "tool": "rdata",
        "version": getattr(rdata, "__version__", "unknown"),
        "format": "rdata",
        "ok": True,
    }
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            data = rdata.read_rda(args.input)
    except Exception as exc:  # the oracle may refuse a non-canonical file
        payload.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        print(json.dumps(payload))
        return 0

    variables = {}
    for name, value in data.items():
        variable = _variable(value)
        if variable is not None:
            variables[str(name)] = variable
    payload["variables"] = variables
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
