"""Dump an ASD binary spectrum with pyASDReader as neutral JSON.

pyASDReader is an independent MIT-licensed implementation derived from the
vendor's public file-format description. It exposes the target spectrum, the
white reference and the calibration series separately.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pyASDReader


def _values(value: object) -> list[float] | None:
    if value is None:
        return None
    return [float(item) for item in np.asarray(value, dtype=np.float64).ravel()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    payload: dict[str, object] = {
        "oracle": "pyASDReader.ASDFile",
        "tool": "pyASDReader",
        "version": getattr(pyASDReader, "__version__", "unknown"),
        "format": "asd",
        "ok": True,
    }
    try:
        reader = pyASDReader.ASDFile(args.input)
    except Exception as exc:
        payload.update(ok=False, error=f"{type(exc).__name__}: {exc}")
        print(json.dumps(payload))
        return 0

    if reader.metadata is None:
        payload.update(
            ok=False,
            error="pyASDReader parsed the revision tag but not the metadata block",
            revision=getattr(reader.asdFileVersion, "value", None),
        )
        print(json.dumps(payload))
        return 0

    payload.update(
        revision=int(reader.asdFileVersion.value),
        channels=int(reader.metadata.channels),
        wavelengths=_values(reader.wavelengths),
        spectrum=_values(reader.spectrumData.spectra) if reader.spectrumData else None,
        reference=_values(reader.referenceData.spectra) if reader.referenceData else None,
        calibration={
            name: values
            for name, value in (
                ("absolute", reader.calibrationSeriesABS),
                ("base", reader.calibrationSeriesBSE),
                ("lamp", reader.calibrationSeriesLMP),
                ("fiber_optic", reader.calibrationSeriesFO),
            )
            if (values := _values(value)) is not None
        },
    )
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
