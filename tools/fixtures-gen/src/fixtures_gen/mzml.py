"""Deterministic mzML fixture generator.

The document is a plain (not indexed) mzML 1.1.0 file with a ``spectrumList``
of MS1 spectra plus one MS2 spectrum that the reader must skip. Binary arrays
are base64 encoded, one of them zlib compressed, so both decode paths run.
"""

from __future__ import annotations

import base64
import math
import struct
import zlib
from pathlib import Path

#: Namespace of the mzML documents generated here.
NAMESPACE = "http://psi.hupo.org/ms/mzml"

#: Peak positions of the synthetic MS1 spectra, in m/z.
PEAKS = ((391.2, 8.0, 120000.0), (455.6, 10.0, 42000.0), (611.4, 12.0, 18000.0))

#: Id of the shared parameter group used by the 32-bit zlib arrays.
FLOAT32_ZLIB_GROUP = "float32-zlib"


def _param_group_list() -> str:
    """Referenceable parameter groups shared by the binary arrays."""
    return (
        '    <referenceableParamGroupList count="1">\n'
        f'      <referenceableParamGroup id="{FLOAT32_ZLIB_GROUP}">\n'
        '        <cvParam accession="MS:1000521" name="32-bit float"/>\n'
        '        <cvParam accession="MS:1000574" name="zlib compression"/>\n'
        "      </referenceableParamGroup>\n"
        "    </referenceableParamGroupList>\n"
    )


def mz_values(*, n_points: int = 24, start: float = 150.0, step: float = 25.0) -> list[float]:
    return [round(start + step * index, 4) for index in range(n_points)]


def intensities(axis: list[float], *, scale: float = 1.0) -> list[float]:
    values: list[float] = []
    for value in axis:
        total = sum(
            height * math.exp(-(((value - centre) / width) ** 2)) for centre, width, height in PEAKS
        )
        values.append(round(scale * total, 1))
    return values


def encode_array(values: list[float], *, precision: int = 64, compress: bool = False) -> str:
    """Base64 payload of one binary array, optionally zlib compressed."""
    code = "d" if precision == 64 else "f"
    raw = struct.pack("<" + code * len(values), *values)
    if compress:
        raw = zlib.compress(raw)
    return base64.b64encode(raw).decode("ascii")


def _binary_data_array(
    accession: str,
    values: list[float],
    *,
    precision: int,
    compress: bool,
    group_ref: str | None = None,
) -> str:
    compression = (
        '<cvParam accession="MS:1000574" name="zlib compression"/>'
        if compress
        else '<cvParam accession="MS:1000576" name="no compression"/>'
    )
    precision_param = (
        '<cvParam accession="MS:1000523" name="64-bit float"/>'
        if precision == 64
        else '<cvParam accession="MS:1000521" name="32-bit float"/>'
    )
    if group_ref is None:
        format_params = f"{precision_param}\n            {compression}"
    else:
        format_params = f'<referenceableParamGroupRef ref="{group_ref}"/>'
    payload = encode_array(values, precision=precision, compress=compress)
    return (
        '          <binaryDataArray encodedLength="0">\n'
        f'            <cvParam accession="{accession}" name="array"/>\n'
        f"            {format_params}\n"
        f"            <binary>{payload}</binary>\n"
        "          </binaryDataArray>\n"
    )


def _spectrum(
    index: int,
    *,
    mz: list[float],
    intensity: list[float],
    ms_level: int,
    precision: int,
    compress: bool,
    retention_minutes: float,
    group_ref: str | None = None,
) -> str:
    arrays = _binary_data_array(
        "MS:1000514", mz, precision=precision, compress=compress, group_ref=group_ref
    ) + _binary_data_array(
        "MS:1000515", intensity, precision=precision, compress=compress, group_ref=group_ref
    )
    spectrum_type = "MS1 spectrum" if ms_level == 1 else "MS2 spectrum"
    return (
        f'      <spectrum index="{index}" id="scan={index + 1}" '
        f'defaultArrayLength="{len(mz)}">\n'
        f'        <cvParam accession="MS:1000511" name="ms level" value="{ms_level}"/>\n'
        f'        <cvParam accession="MS:1000579" name="{spectrum_type}"/>\n'
        '        <cvParam accession="MS:1000127" name="centroid spectrum"/>\n'
        '        <scanList count="1">\n'
        "          <scan>\n"
        '            <cvParam accession="MS:1000016" name="scan start time" '
        f'value="{retention_minutes}" unitAccession="UO:0000031" unitName="minute"/>\n'
        "          </scan>\n"
        "        </scanList>\n"
        '        <binaryDataArrayList count="2">\n'
        f"{arrays}"
        "        </binaryDataArrayList>\n"
        "      </spectrum>\n"
    )


def build_mzml(*, n_spectra: int = 3, n_points: int = 24, include_ms2: bool = True) -> str:
    """Build one deterministic mzML document with MS1 spectra."""
    spectra: list[str] = []
    for index in range(n_spectra):
        mz = mz_values(n_points=n_points)
        spectra.append(
            _spectrum(
                index,
                mz=mz,
                intensity=intensities(mz, scale=1.0 + 0.2 * index),
                ms_level=1,
                precision=64 if index % 2 == 0 else 32,
                compress=index > 0,
                retention_minutes=0.5 + 0.25 * index,
                group_ref=FLOAT32_ZLIB_GROUP if index % 2 else None,
            )
        )
    if include_ms2:
        mz = mz_values(n_points=8, start=200.0, step=50.0)
        spectra.append(
            _spectrum(
                len(spectra),
                mz=mz,
                intensity=intensities(mz),
                ms_level=2,
                precision=64,
                compress=False,
                retention_minutes=9.0,
            )
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<mzML xmlns="{NAMESPACE}" version="1.1.0">\n'
        '  <run id="run-1" defaultInstrumentConfigurationRef="ic-1">\n'
        f"{_param_group_list()}"
        f'    <spectrumList count="{len(spectra)}">\n'
        f"{''.join(spectra)}"
        "    </spectrumList>\n"
        "  </run>\n"
        "</mzML>\n"
    )


def build_mzml_uneven() -> str:
    """Two MS1 spectra with different point counts."""
    first = mz_values(n_points=12)
    second = mz_values(n_points=18, start=140.0, step=30.0)
    spectra = [
        _spectrum(
            0,
            mz=first,
            intensity=intensities(first),
            ms_level=1,
            precision=64,
            compress=False,
            retention_minutes=0.5,
        ),
        _spectrum(
            1,
            mz=second,
            intensity=intensities(second, scale=2.0),
            ms_level=1,
            precision=64,
            compress=True,
            retention_minutes=1.0,
        ),
    ]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<mzML xmlns="{NAMESPACE}" version="1.1.0">\n'
        '  <run id="run-1">\n'
        f'    <spectrumList count="{len(spectra)}">\n'
        f"{''.join(spectra)}"
        "    </spectrumList>\n"
        "  </run>\n"
        "</mzML>\n"
    )


def generate_mzml(path: Path | str) -> None:
    """Write a deterministic mzML fixture."""
    Path(path).write_text(build_mzml(), encoding="utf-8", newline="\n")
