"""Read VAMAS / ISO 14976 surface-analysis files into the canonical Dataset.

The format is positional: every record is a bare value, and optional records
are gated by an inclusion list in the file header. The parser therefore walks
the records as a strict state machine; it never guesses the meaning of a line
from its content alone.

One block is one spectral region, so a survey plus three narrow scans returns
four Signals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    BLOCK_SLOT_COUNT,
    DEFAULT_ENERGY_UNIT,
    EXP_MODES,
    EXTENSIONS,
    MAP_MODES,
    MARKER,
    REGION_COUNT_MODES,
    SCAN_IRREGULAR,
    SCAN_MAPPING,
    SCAN_MODES,
    SCAN_REGULAR,
    SLOT_ABSCISSA,
    SLOT_ADDITIONAL_PARAMETERS,
    SLOT_ANALYSER_MODE,
    SLOT_ANALYSIS_WIDTH,
    SLOT_BLOCK_COMMENTS,
    SLOT_DIFFERENTIAL_WIDTH,
    SLOT_DWELL_TIME,
    SLOT_EXPERIMENT_VARIABLES,
    SLOT_FIELD_OF_VIEW,
    SLOT_LINESCAN,
    SLOT_MAGNIFICATION,
    SLOT_MAP_COORDINATES,
    SLOT_PASS_ENERGY,
    SLOT_SAMPLE_ROTATION,
    SLOT_SAMPLE_TILT,
    SLOT_SCANS,
    SLOT_SIGNAL_MODE,
    SLOT_SOURCE_AZIMUTH,
    SLOT_SOURCE_BEAM_WIDTH,
    SLOT_SOURCE_ENERGY,
    SLOT_SOURCE_LABEL,
    SLOT_SOURCE_POLAR_ANGLE,
    SLOT_SOURCE_STRENGTH,
    SLOT_SPECIES,
    SLOT_SPUTTER_ION,
    SLOT_SPUTTER_SOURCE,
    SLOT_TAKE_OFF,
    SLOT_TARGET_BIAS,
    SLOT_TECHNIQUE,
    SLOT_TIME_CORRECTION,
    SLOT_TRANSITION,
    SLOT_VARIABLES,
    SLOT_WORK_FUNCTION,
    SPUTTER_MODES,
    SPUTTER_TECHNIQUES,
)


class _Cursor:
    """A strict line cursor: every record is consumed exactly once."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.index = 0

    def pop(self, what: str) -> str:
        if self.index >= len(self.lines):
            raise _reject(f"unexpected end of file while reading the {what}")
        value = self.lines[self.index]
        self.index += 1
        return value

    def pop_int(self, what: str) -> int:
        text = self.pop(what)
        try:
            return int(text)
        except ValueError:
            raise _reject(f"the {what} is not an integer: {text!r}") from None

    def pop_float(self, what: str) -> float:
        text = self.pop(what)
        try:
            return float(text)
        except ValueError:
            raise _reject(f"the {what} is not a number: {text!r}") from None

    def skip(self, count: int, what: str) -> None:
        if count < 0:
            raise _reject(f"a negative record count was found for the {what}")
        for _ in range(count):
            self.pop(what)


@dataclass
class _Header:
    format_id: str = ""
    institution: str = ""
    instrument_model: str = ""
    operator: str = ""
    experiment_id: str = ""
    comments: list[str] = field(default_factory=list)
    exp_mode: str = ""
    scan_mode: str = ""
    region_count: int | None = None
    variable_labels: list[str] = field(default_factory=list)
    variable_units: list[str] = field(default_factory=list)
    inclusion: list[bool] = field(default_factory=lambda: [True] * BLOCK_SLOT_COUNT)
    future_block_entries: int = 0
    num_blocks: int = 0


@dataclass
class _Block:
    block_id: str = ""
    sample_id: str = ""
    date_time: str = ""
    comments: list[str] = field(default_factory=list)
    technique: str = ""
    x_coordinate: str = ""
    y_coordinate: str = ""
    experiment_variables: list[str] = field(default_factory=list)
    source_label: str = ""
    source_energy: float | None = None
    source_strength: str = ""
    analyser_mode: str = ""
    pass_energy: float | None = None
    work_function: float | None = None
    target_bias: float | None = None
    species: str = ""
    transition: str = ""
    charge: str = ""
    abscissa_label: str = ""
    abscissa_units: str = ""
    abscissa_start: float | None = None
    abscissa_step: float | None = None
    variable_labels: list[str] = field(default_factory=list)
    variable_units: list[str] = field(default_factory=list)
    signal_mode: str = ""
    dwell_time: float | None = None
    scans: int | None = None
    time_correction: float | None = None
    additional_parameters: dict[str, str] = field(default_factory=dict)
    values: np.ndarray = field(default_factory=lambda: np.empty((0, 1)))
    axis: np.ndarray = field(default_factory=lambda: np.empty(0))
    reordered: bool = False

    @property
    def n_points(self) -> int:
        return int(self.axis.size)


def read_vamas(path: Path | str) -> Dataset:
    """Read one VAMAS file into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_vamas(text, source_path=str(path))


def parse_vamas(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a VAMAS file."""
    lines = [line.strip() for line in text.splitlines()]
    if not lines:
        raise _reject("the file is empty")

    cursor = _Cursor(lines)
    header = _read_header(cursor)
    if header.scan_mode == SCAN_MAPPING:
        raise _reject(
            "MAPPING scan mode is not supported; export each region as a REGULAR "
            "or IRREGULAR spectrum, or convert the file with a VAMAS-aware tool"
        )

    defaults: dict[str, object] = {}
    blocks: list[_Block] = []
    for index in range(header.num_blocks):
        included = [True] * BLOCK_SLOT_COUNT if index == 0 else header.inclusion
        blocks.append(_read_block(cursor, header, included, defaults, index))

    if not blocks:
        raise _reject("the file declares no data block")

    return _build_dataset(header, blocks, source_path=source_path)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head starts with the VAMAS format identifier."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    for line in head.decode("utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped:
            return stripped.startswith(MARKER)
    return False


def _reject(reason: str) -> FormatError:
    return FormatError(
        f"{reason}; the vamas-xps reader expects a VAMAS/ISO 14976 text export with "
        "a 'VAMAS Surface Chemical Analysis' first line. Export the spectra from "
        "CasaXPS or Avantage as VAMAS, or as CSV for the table reader.",
        format_name="vamas-xps",
    )


def _read_header(cursor: _Cursor) -> _Header:
    header = _Header()
    header.format_id = cursor.pop("format identifier")
    if not header.format_id.startswith(MARKER):
        raise _reject(f"the first line is not a VAMAS identifier: {header.format_id!r}")

    header.institution = cursor.pop("institution identifier")
    header.instrument_model = cursor.pop("instrument model identifier")
    header.operator = cursor.pop("operator identifier")
    header.experiment_id = cursor.pop("experiment identifier")

    comment_count = cursor.pop_int("number of comment lines")
    header.comments = [cursor.pop("comment line") for _ in range(comment_count)]

    header.exp_mode = cursor.pop("experiment mode")
    if header.exp_mode not in EXP_MODES:
        raise _reject(f"unknown experiment mode {header.exp_mode!r}")

    header.scan_mode = cursor.pop("scan mode")
    if header.scan_mode not in SCAN_MODES:
        raise _reject(f"unknown scan mode {header.scan_mode!r}")

    if header.exp_mode in REGION_COUNT_MODES:
        header.region_count = cursor.pop_int("number of spectral regions")
    if header.exp_mode in MAP_MODES:
        cursor.pop("number of analysis positions")
        cursor.pop("number of x coordinates")
        cursor.pop("number of y coordinates")

    variable_count = cursor.pop_int("number of experimental variables")
    for _ in range(variable_count):
        header.variable_labels.append(cursor.pop("experimental variable label"))
        header.variable_units.append(cursor.pop("experimental variable unit"))

    inclusion_count = cursor.pop_int("inclusion list size")
    header.inclusion = _read_inclusion(cursor, inclusion_count)

    manually_entered = cursor.pop_int("manually entered item count")
    cursor.skip(manually_entered, "manually entered item")

    future_experiment = cursor.pop_int("future upgrade experiment entry count")
    header.future_block_entries = cursor.pop_int("future upgrade block entry count")
    cursor.skip(future_experiment, "future upgrade experiment entry")

    header.num_blocks = cursor.pop_int("number of blocks")
    if header.num_blocks < 1:
        raise _reject("the file declares fewer than one block")
    return header


def _read_inclusion(cursor: _Cursor, count: int) -> list[bool]:
    """Turn the inclusion/exclusion list into one flag per block slot."""
    if count == 0:
        return [True] * BLOCK_SLOT_COUNT

    included = [False] * BLOCK_SLOT_COUNT if count > 0 else [True] * BLOCK_SLOT_COUNT
    for _ in range(abs(count)):
        slot = cursor.pop_int("inclusion list entry") - 1
        if not 0 <= slot < BLOCK_SLOT_COUNT:
            raise _reject(f"inclusion list refers to slot {slot + 1}, outside 1..40")
        included[slot] = count > 0
    return included


def _read_block(
    cursor: _Cursor,
    header: _Header,
    included: list[bool],
    defaults: dict[str, object],
    index: int,
) -> _Block:
    block = _Block()
    block.block_id = cursor.pop("block identifier")
    block.sample_id = cursor.pop("sample identifier")

    def read(slot: int, key: str, what: str) -> str:
        if included[slot]:
            value = cursor.pop(what)
            defaults[key] = value
            return value
        if key in defaults:
            return str(defaults[key])
        raise _reject(f"block {index + 1} omits the {what} and no earlier block carries it")

    year = read(0, "year", "year")
    month = read(1, "month", "month")
    day = read(2, "day", "day")
    hour = read(3, "hour", "hour")
    minute = read(4, "minute", "minute")
    second = read(5, "second", "second")
    gmt = read(6, "gmt", "GMT offset")
    block.date_time = f"{year}-{month}-{day}T{hour}:{minute}:{second} (GMT{gmt})"

    if included[SLOT_BLOCK_COMMENTS]:
        count = cursor.pop_int("number of block comment lines")
        block.comments = [cursor.pop("block comment line") for _ in range(count)]
        defaults["block_comments"] = list(block.comments)
    else:
        block.comments = list(defaults.get("block_comments", []))  # type: ignore[arg-type]

    block.technique = str(read(SLOT_TECHNIQUE, "technique", "technique"))

    if included[SLOT_MAP_COORDINATES] and header.exp_mode in MAP_MODES:
        block.x_coordinate = cursor.pop("x coordinate")
        block.y_coordinate = cursor.pop("y coordinate")

    values: list[str] = []
    for position in range(len(header.variable_labels)):
        key = f"experiment_variable_{position}"
        if included[SLOT_EXPERIMENT_VARIABLES]:
            value = cursor.pop("experimental variable value")
            defaults[key] = value
            values.append(value)
        else:
            values.append(str(defaults.get(key, "")))
    block.experiment_variables = values

    block.source_label = str(read(SLOT_SOURCE_LABEL, "source_label", "analysis source label"))

    if included[SLOT_SPUTTER_ION] and (
        header.exp_mode in SPUTTER_MODES or block.technique in SPUTTER_TECHNIQUES
    ):
        for what in (
            "sputtering ion atomic number",
            "sputtering ion atom count",
            "sputtering ion charge",
        ):
            cursor.pop(what)

    if included[SLOT_SOURCE_ENERGY]:
        block.source_energy = cursor.pop_float("analysis source energy")
        defaults["source_energy"] = block.source_energy
    elif "source_energy" in defaults:
        block.source_energy = float(defaults["source_energy"])

    block.source_strength = str(read(SLOT_SOURCE_STRENGTH, "source_strength", "source strength"))

    if included[SLOT_SOURCE_BEAM_WIDTH]:
        cursor.pop("analysis source beam width x")
        cursor.pop("analysis source beam width y")

    if included[SLOT_FIELD_OF_VIEW] and header.exp_mode in (
        "MAP",
        "MAPDP",
        "MAPSV",
        "MAPSVDP",
        "SEM",
    ):
        cursor.pop("field of view x")
        cursor.pop("field of view y")

    if included[SLOT_LINESCAN] and header.exp_mode in ("MAP", "MAPSVDP", "SEM"):
        for what in (
            "first linescan x start",
            "first linescan y start",
            "first linescan x end",
            "first linescan y end",
            "last linescan x end",
            "last linescan y end",
        ):
            cursor.pop(what)

    if included[SLOT_SOURCE_POLAR_ANGLE]:
        cursor.pop_float("analysis source polar angle")
    if included[SLOT_SOURCE_AZIMUTH]:
        cursor.pop_float("analysis source azimuth")

    block.analyser_mode = str(read(SLOT_ANALYSER_MODE, "analyser_mode", "analyser mode"))

    if included[SLOT_PASS_ENERGY]:
        block.pass_energy = cursor.pop_float("analyser pass energy")
        defaults["pass_energy"] = block.pass_energy
    elif "pass_energy" in defaults:
        block.pass_energy = float(defaults["pass_energy"])

    if included[SLOT_DIFFERENTIAL_WIDTH] and block.technique == "AES diff":
        cursor.pop_float("differential width")

    if included[SLOT_MAGNIFICATION]:
        cursor.pop_float("analyser magnification")
    if included[SLOT_WORK_FUNCTION]:
        block.work_function = cursor.pop_float("analyser work function")
    if included[SLOT_TARGET_BIAS]:
        block.target_bias = cursor.pop_float("target bias")

    if included[SLOT_ANALYSIS_WIDTH]:
        cursor.pop_float("analysis width x")
        cursor.pop_float("analysis width y")

    if included[SLOT_TAKE_OFF]:
        cursor.pop_float("analyser take off polar angle")
        cursor.pop_float("analyser take off azimuth")

    block.species = str(read(SLOT_SPECIES, "species", "species label"))
    block.transition = str(read(SLOT_TRANSITION, "transition", "transition label"))
    if included[SLOT_TRANSITION]:
        block.charge = cursor.pop("charge of detected particle")

    _read_abscissa(cursor, header, included, defaults, block)
    _read_variables(cursor, header, included, defaults, block)

    block.signal_mode = str(read(SLOT_SIGNAL_MODE, "signal_mode", "signal mode"))

    if included[SLOT_DWELL_TIME]:
        block.dwell_time = cursor.pop_float("signal collection time")
        defaults["dwell_time"] = block.dwell_time
    elif "dwell_time" in defaults:
        block.dwell_time = float(defaults["dwell_time"])

    if included[SLOT_SCANS]:
        block.scans = cursor.pop_int("number of scans")
        defaults["scans"] = block.scans
    elif "scans" in defaults:
        block.scans = int(defaults["scans"])  # type: ignore[arg-type]

    if included[SLOT_TIME_CORRECTION]:
        block.time_correction = cursor.pop_float("signal time correction")
        defaults["time_correction"] = block.time_correction
    elif "time_correction" in defaults:
        block.time_correction = float(defaults["time_correction"])

    if included[SLOT_SPUTTER_SOURCE] and (
        header.exp_mode in SPUTTER_MODES
        and block.technique in ("AES", "AES diff", "AES dir", "EDX", "ELS", "UPS", "XPS", "XRF")
    ):
        for what in (
            "sputter source energy",
            "sputter source beam current",
            "sputter source width x",
            "sputter source width y",
            "sputter source incidence polar angle",
            "sputter source azimuth",
        ):
            cursor.pop(what)

    if included[SLOT_SAMPLE_TILT]:
        cursor.pop_float("sample normal polar angle of tilt")
        cursor.pop_float("sample normal tilt azimuth")
    if included[SLOT_SAMPLE_ROTATION]:
        cursor.pop_float("sample rotate angle")

    if included[SLOT_ADDITIONAL_PARAMETERS]:
        count = cursor.pop_int("additional parameter count")
        for _ in range(count):
            label = cursor.pop("additional parameter label")
            unit = cursor.pop("additional parameter unit")
            value = cursor.pop("additional parameter value")
            block.additional_parameters[label] = f"{value} {unit}".strip()

    cursor.skip(header.future_block_entries, "future upgrade block entry")
    _read_data(cursor, header, block)
    return block


def _read_abscissa(
    cursor: _Cursor,
    header: _Header,
    included: list[bool],
    defaults: dict[str, object],
    block: _Block,
) -> None:
    if not included[SLOT_ABSCISSA]:
        block.abscissa_label = str(defaults.get("abscissa_label", ""))
        block.abscissa_units = str(defaults.get("abscissa_units", ""))
        block.abscissa_start = _optional_float(defaults.get("abscissa_start"))
        block.abscissa_step = _optional_float(defaults.get("abscissa_step"))
        block.variable_labels = list(defaults.get("variable_labels", []))  # type: ignore[arg-type]
        block.variable_units = list(defaults.get("variable_units", []))  # type: ignore[arg-type]
        return

    if header.scan_mode == SCAN_REGULAR:
        block.abscissa_label = cursor.pop("abscissa label")
        block.abscissa_units = cursor.pop("abscissa units")
        block.abscissa_start = cursor.pop_float("abscissa start")
        block.abscissa_step = cursor.pop_float("abscissa increment")
        defaults["abscissa_label"] = block.abscissa_label
        defaults["abscissa_units"] = block.abscissa_units
        defaults["abscissa_start"] = block.abscissa_start
        defaults["abscissa_step"] = block.abscissa_step
    else:
        total_variables = cursor.pop_int("number of variables including the abscissa")
        block.abscissa_label = cursor.pop("abscissa label")
        block.abscissa_units = cursor.pop("abscissa units")
        defaults["abscissa_label"] = block.abscissa_label
        defaults["abscissa_units"] = block.abscissa_units
        block.variable_labels = []
        block.variable_units = []
        for _ in range(max(total_variables - 1, 0)):
            block.variable_labels.append(cursor.pop("corresponding variable label"))
            block.variable_units.append(cursor.pop("corresponding variable unit"))
        defaults["variable_labels"] = list(block.variable_labels)
        defaults["variable_units"] = list(block.variable_units)


def _read_variables(
    cursor: _Cursor,
    header: _Header,
    included: list[bool],
    defaults: dict[str, object],
    block: _Block,
) -> None:
    if header.scan_mode != SCAN_REGULAR:
        return
    if not included[SLOT_VARIABLES]:
        block.variable_labels = list(defaults.get("variable_labels", []))  # type: ignore[arg-type]
        block.variable_units = list(defaults.get("variable_units", []))  # type: ignore[arg-type]
        return

    count = cursor.pop_int("number of corresponding variables")
    if count < 1:
        raise _reject("a block declares fewer than one corresponding variable")
    block.variable_labels = []
    block.variable_units = []
    for _ in range(count):
        block.variable_labels.append(cursor.pop("corresponding variable label"))
        block.variable_units.append(cursor.pop("corresponding variable unit"))
    defaults["variable_labels"] = list(block.variable_labels)
    defaults["variable_units"] = list(block.variable_units)


def _read_data(cursor: _Cursor, header: _Header, block: _Block) -> None:
    ordinate_count = cursor.pop_int("number of ordinate values")
    if ordinate_count < 1:
        raise _reject("a block declares fewer than one ordinate value")
    variables = len(block.variable_labels) or 1

    # The ordinate count is followed by the abscissa limits (IRREGULAR only)
    # and one minimum/maximum pair per corresponding variable, and only then by
    # the values themselves.
    if header.scan_mode == SCAN_IRREGULAR:
        cursor.skip(2, "abscissa minimum and maximum")
    cursor.skip(2 * variables, "ordinate minimum and maximum")

    raw = np.asarray(
        [cursor.pop_float("ordinate value") for _ in range(ordinate_count)],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(raw)):
        raise _reject("a block holds a non-finite ordinate value")

    if header.scan_mode == SCAN_REGULAR:
        if block.abscissa_start is None or block.abscissa_step is None:
            raise _reject("a REGULAR block has no abscissa start or increment")
        if ordinate_count % variables:
            raise _reject(
                f"{ordinate_count} ordinate values cannot be split over {variables} variables"
            )
        n_points = ordinate_count // variables
        axis = block.abscissa_start + block.abscissa_step * np.arange(n_points, dtype=np.float64)
        values = raw.reshape(n_points, variables)
    else:
        stride = variables + 1
        if ordinate_count % stride:
            raise _reject(
                f"{ordinate_count} values cannot be split over {variables} variables "
                "plus the abscissa"
            )
        n_points = ordinate_count // stride
        axis = raw[0::stride].copy()
        values = np.column_stack([raw[offset::stride] for offset in range(1, stride)])

    if not np.all(np.diff(axis) > 0):
        if axis.size > 1 and np.all(np.diff(axis) < 0):
            axis = axis[::-1].copy()
            values = values[::-1].copy()
            block.reordered = True
        elif axis.size > 1:
            raise _reject("the abscissa is not monotonic")

    block.axis = axis
    block.values = values


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _region_name(block: _Block, index: int) -> str:
    """A readable region name built from the block's own labels."""
    parts = [part for part in (block.species, block.transition) if part]
    if parts:
        return " ".join(parts)
    if block.block_id:
        return block.block_id
    return f"region {index + 1}"


def _build_dataset(header: _Header, blocks: list[_Block], *, source_path: str | None) -> Dataset:
    signals: list[Signal] = []
    records: list[dict[str, object]] = []
    reordered: list[int] = []

    for index, block in enumerate(blocks):
        if block.values.size == 0 or block.axis.size == 0:
            raise _reject(f"block {index + 1} holds no ordinate values")
        region = _region_name(block, index)
        unit = block.abscissa_units or DEFAULT_ENERGY_UNIT
        label = block.abscissa_label or "binding energy"
        axis = Axis(block.axis, unit=unit, label=label)
        variables = block.values.shape[1]
        for variable in range(variables):
            variable_label = (
                block.variable_labels[variable]
                if variable < len(block.variable_labels) and block.variable_labels[variable]
                else ("intensity" if variable == 0 else f"variable {variable + 1}")
            )
            name = region if variable == 0 else f"{region} {variable_label}"
            signals.append(
                Signal(
                    values=block.values[:, variable],
                    dims=("x",),
                    coords={"x": axis},
                    role="sample",
                    name=name,
                )
            )
        if block.reordered:
            reordered.append(index)
        records.append(
            {
                "index": index,
                "region": region,
                "block_id": block.block_id,
                "sample_id": block.sample_id,
                "technique": block.technique,
                "date_time": block.date_time,
                "analyser_mode": block.analyser_mode,
                "pass_energy": block.pass_energy,
                "dwell_time": block.dwell_time,
                "scans": block.scans,
                "species": block.species,
                "transition": block.transition,
                "signal_mode": block.signal_mode,
                "source_label": block.source_label,
                "source_energy": block.source_energy,
                "source_strength": block.source_strength,
                "work_function": block.work_function,
                "target_bias": block.target_bias,
                "experiment_variables": list(block.experiment_variables),
                "x_coordinate": block.x_coordinate,
                "y_coordinate": block.y_coordinate,
                "comments": list(block.comments),
                "additional_parameters": dict(block.additional_parameters),
                "n_points": block.n_points,
                "variables": list(block.variable_labels),
                "abscissa_label": block.abscissa_label,
                "abscissa_units": block.abscissa_units,
                "abscissa_start": block.abscissa_start,
                "abscissa_step": block.abscissa_step,
                "reordered": block.reordered,
            }
        )

    if not signals:
        raise _reject("no spectral region could be built")

    metadata = Metadata()
    metadata["x.label"] = signals[0].x.label
    metadata["x.unit"] = signals[0].x.unit
    metadata["y.label"] = "intensity"
    metadata["vamas.format_id"] = header.format_id
    metadata["vamas.institution"] = header.institution
    metadata["vamas.instrument_model"] = header.instrument_model
    metadata["vamas.operator"] = header.operator
    metadata["vamas.experiment_id"] = header.experiment_id
    metadata["vamas.exp_mode"] = header.exp_mode
    metadata["vamas.scan_mode"] = header.scan_mode
    metadata["vamas.blocks"] = header.num_blocks
    metadata["vamas.regions"] = [record["region"] for record in records]
    metadata["vamas.region_records"] = records
    metadata["vamas.region_split"] = "one_block_per_region"
    metadata["vamas.header_comments"] = list(header.comments)
    metadata["vamas.confidence"] = "reported"
    metadata["vamas.synthetic_only"] = True
    if header.region_count is not None:
        metadata["vamas.declared_regions"] = header.region_count
        metadata["vamas.declared_regions_match_blocks"] = header.region_count == len(blocks)
    if reordered:
        metadata["x.reordered"] = True

    provenance = Provenance(
        format_name="vamas-xps",
        producer="VAMAS / ISO 14976 export",
        source_path=source_path,
        notes=("VAMAS surface-analysis text",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)
