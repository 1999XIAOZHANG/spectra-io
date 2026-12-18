"""Dump MATLAB variables with scipy.io.loadmat as neutral JSON.

Runs inside the oracle venv only. The payload keeps raw variable names, shapes
and row-major values so the comparison in the test decides what maps to the
spectral axis and to the series.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import scipy
import scipy.io


def _variable(value: object) -> dict[str, object] | None:
    array = np.asarray(value)
    if array.dtype.kind not in "biufc":
        return None
    if array.dtype.kind == "c":
        array = np.abs(array)
    return {
        "shape": list(array.shape),
        "values": np.asarray(array, dtype=np.float64).tolist(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    payload: dict[str, object] = {
        "oracle": "scipy.io.loadmat",
        "tool": "scipy",
        "version": scipy.__version__,
        "format": "mat",
        "ok": True,
    }
    try:
        data = scipy.io.loadmat(args.input)
    except Exception as exc:  # the oracle may refuse a non-canonical file
        payload.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        print(json.dumps(payload))
        return 0

    variables = {}
    for name, value in data.items():
        if name.startswith("__"):
            continue
        variable = _variable(value)
        if variable is not None:
            variables[name] = variable
    payload["variables"] = variables
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
