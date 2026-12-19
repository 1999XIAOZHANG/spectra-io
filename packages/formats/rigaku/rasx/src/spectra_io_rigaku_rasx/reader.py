"""Read Rigaku SmartLab ``.rasx`` archives into the canonical Dataset.

A ``.rasx`` file is a ZIP archive with one manifest and one directory per
measurement::

    sample.rasx
    ├── root.xml
    ├── Data0/
    │   ├── MesurementConditions0.xml   # vendor spelling, one "s"
    │   └── Profile0.txt                # angle, intensity, attenuator
    └── Data1/
        └── ...

Every ``DataN/ProfileN.txt`` becomes one one-dimensional ``Signal`` named
``DataN``. The archive is never flattened into an unnamed series: two
measurements stay two signals even when they share an axis.

The manifest and the conditions XML are informative, not authoritative. The
reader enumerates ``Data*`` elements from ``root.xml`` and also accepts
``Data*`` directories that the manifest does not list, because the exact
``root.xml`` schema changes between SmartLab Studio II versions.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
from spectra_io import ROLE_SAMPLE, Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    AXIS_ELEMENT,
    AXIS_NAME_ATTR,
    AXIS_OFFSET_ATTR,
    AXIS_POSITION_ATTR,
    AXIS_RESOLUTION_ATTR,
    AXIS_STATE_ATTR,
    AXIS_UNIT_ATTR,
    COL_ANGLE,
    COL_ATTENUATOR,
    COL_INTENSITY,
    CONDITIONS_ALTERNATE_PREFIX,
    CONDITIONS_PREFIX,
    CONDITIONS_SUFFIX,
    CONFIDENCE,
    COUNTS_LABEL,
    COUNTS_UNIT,
    DATA_PREFIX,
    DEFAULT_AXIS_LABEL,
    DEFAULT_AXIS_UNIT,
    EXTENSIONS,
    MAX_COLUMNS,
    MIN_POINTS,
    PROFILE_COMMENT_PREFIXES,
    PROFILE_PREFIX,
    PROFILE_SEPARATORS,
    PROFILE_SUFFIX,
    ROOT_MEMBER,
    SAMPLE_NAMES,
    SCAN_STATE,
    SLIT_NAMES,
    SPEED_NAMES,
    START_NAMES,
    STEP_NAMES,
    STOP_NAMES,
    TARGET_NAMES,
    TEXT_ENCODINGS,
    UTF16_BOMS,
    ZIP_MAGIC,
)

#: One row of ``ProfileN.txt``. Tabs, commas, semicolons and whitespace all
#: separate columns; public converters use tabs.
_SPLIT = re.compile("[" + re.escape("".join(PROFILE_SEPARATORS)) + r"\s]+")

#: The first number inside a conditions value such as ``"5.000 deg"``.
_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def read_rigaku_rasx(path: Path | str) -> Dataset:
    """Read one Rigaku ``.rasx`` archive into a Dataset."""
    path = Path(path)
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise _reject("the file is not a readable ZIP archive") from exc

    with archive:
        index = _member_index(archive.namelist())
        root_name = _find_member(index, ROOT_MEMBER)
        if root_name is None:
            raise _reject("the archive has no root.xml manifest")

        root_bytes = _read_member(archive, root_name)
        root_text = _decode(root_bytes)
        listed, root_error = _folders_from_root(root_text)
        folders = _measurement_folders(listed, index)
        if not folders:
            raise _reject("root.xml lists no Data* measurement folder")

        signals: list[Signal] = []
        records: list[dict[str, object]] = []
        skipped: list[str] = []
        for folder in folders:
            number = _folder_number(folder)
            profile_name = _find_data_file(index, folder, (PROFILE_PREFIX,), PROFILE_SUFFIX, number)
            if profile_name is None:
                skipped.append(folder)
                continue

            conditions_name = _find_data_file(
                index,
                folder,
                (CONDITIONS_PREFIX, CONDITIONS_ALTERNATE_PREFIX),
                CONDITIONS_SUFFIX,
                number,
            )
            conditions, conditions_error = _conditions(archive, conditions_name)
            scan = _scan(archive, profile_name)

            axis_label = _text_field(conditions, "scan_axis") or DEFAULT_AXIS_LABEL
            axis_unit = _text_field(conditions, "scan_axis_unit") or DEFAULT_AXIS_UNIT
            signals.append(
                Signal(
                    values=scan["y"],
                    dims=("x",),
                    coords={"x": Axis(scan["x"], unit=axis_unit, label=axis_label)},
                    role=ROLE_SAMPLE,
                    name=folder,
                )
            )
            records.append(
                _scan_record(
                    folder=folder,
                    profile_name=profile_name,
                    conditions_name=conditions_name,
                    conditions=conditions,
                    conditions_error=conditions_error,
                    scan=scan,
                )
            )

        if not signals:
            raise _reject(
                "no Data*/Profile*.txt member could be read"
                + (f" (folders seen: {', '.join(skipped)})" if skipped else "")
            )

        metadata = _metadata(
            root_name=root_name,
            root_error=root_error,
            folders=folders,
            skipped=skipped,
            records=records,
            signals=signals,
        )
        provenance = Provenance(
            format_name="rigaku-rasx",
            producer="Rigaku (SmartLab)",
            source_path=str(path),
            notes=(
                "Rigaku SmartLab RASX ZIP archive",
                "MesurementConditions spelling preserved from the vendor format",
            ),
        )
        return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is a ZIP archive under the ``.rasx`` suffix.

    The ZIP signature alone is shared by every archive, so the suffix is part
    of the evidence. The archive members cannot be inspected from the 4 kB
    head, so the reader validates ``root.xml`` and the ``Data*`` layout and
    reports a clear error when they are missing.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    return head[: len(ZIP_MAGIC)] == ZIP_MAGIC


def _reject(reason: str) -> FormatError:
    return FormatError(
        f"{reason}; the Rigaku .rasx reader expects a ZIP archive with root.xml "
        "and Data*/Profile*.txt (MesurementConditions*.xml is optional). Export the "
        "scan as .ras, .xy or .csv if this is not a SmartLab archive.",
        format_name="rigaku-rasx",
    )


def _member_index(names: list[str]) -> dict[str, str]:
    """Map a normalised lowercase member name to the name stored in the ZIP."""
    index: dict[str, str] = {}
    for name in names:
        key = name.replace("\\", "/").strip("/").lower()
        if key:
            index.setdefault(key, name)
    return index


def _find_member(index: dict[str, str], name: str) -> str | None:
    return index.get(name.replace("\\", "/").strip("/").lower())


def _read_member(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        return archive.read(name)
    except (KeyError, OSError, RuntimeError, zipfile.BadZipFile) as exc:
        raise _reject(f"{name} cannot be read from the archive") from exc


def _folders_from_root(text: str) -> tuple[list[str], str | None]:
    """The ``Data*`` element names of root.xml, and an error when unparsable."""
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        return [], f"root.xml is not well-formed XML: {exc}"

    listed: list[str] = []
    for child in root:
        name = _local(child.tag)
        lowered = name.lower()
        if lowered == DATA_PREFIX.lower():
            # Some versions wrap the folder name in a <Data> element instead of
            # naming the element after the folder itself.
            text_value = (child.text or "").strip()
            if text_value.lower().startswith(DATA_PREFIX.lower()):
                listed.append(text_value)
                continue
            for node in child.iter():
                nested = (node.text or "").strip()
                if nested.lower().startswith(DATA_PREFIX.lower()):
                    listed.append(nested)
                    break
            continue
        if lowered.startswith(DATA_PREFIX.lower()):
            listed.append(name)
    return listed, None


def _measurement_folders(listed: list[str], index: dict[str, str]) -> list[str]:
    """Order the manifest folders first, then unlisted ``Data*`` folders."""
    seen: dict[str, str] = {}
    order: list[str] = []

    for name in listed:
        key = name.replace("\\", "/").strip("/").lower()
        if key in seen:
            continue
        seen[key] = _folder_spelling(index, key) or name
        order.append(key)

    extras: list[str] = []
    for actual in index.values():
        normalized = actual.replace("\\", "/").strip("/")
        first, separator, _ = normalized.partition("/")
        if not separator or not first.lower().startswith(DATA_PREFIX.lower()):
            continue
        key = first.lower()
        if key not in seen:
            seen[key] = first
            extras.append(key)

    extras.sort(key=lambda key: _folder_key(seen[key]))
    return [seen[key] for key in order] + [seen[key] for key in extras]


def _folder_spelling(index: dict[str, str], key: str) -> str | None:
    for actual in index.values():
        first = actual.replace("\\", "/").strip("/").split("/", 1)[0]
        if first.lower() == key:
            return first
    return None


def _folder_key(folder: str) -> tuple[int, int, str]:
    number = _folder_number(folder)
    if number is None:
        return (1, 0, folder.lower())
    return (0, int(number), folder.lower())


def _folder_number(folder: str) -> str | None:
    match = re.search(r"(\d+)$", folder)
    return match.group(1) if match else None


def _find_data_file(
    index: dict[str, str],
    folder: str,
    prefixes: tuple[str, ...],
    suffix: str,
    number: str | None,
) -> str | None:
    """Find the best matching member inside one ``DataN`` folder."""
    folder_key = folder.replace("\\", "/").strip("/").lower()
    candidates: list[tuple[tuple[int, int, str], str]] = []
    for key, actual in index.items():
        parent, separator, base = key.rpartition("/")
        if not separator or parent != folder_key:
            continue
        if not base.endswith(suffix.lower()):
            continue
        stem = base[: -len(suffix)]
        rank = _file_rank(stem, prefixes, number)
        if rank is not None:
            candidates.append((rank, actual))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _file_rank(
    stem: str, prefixes: tuple[str, ...], number: str | None
) -> tuple[int, int, str] | None:
    for prefix in prefixes:
        lowered = prefix.lower()
        if not stem.startswith(lowered):
            continue
        rest = stem[len(lowered) :]
        if number is not None and rest == number:
            return (0, 0, stem)
        if rest.isdigit():
            return (1, int(rest), stem)
        return (2, 0, stem)
    return None


def _decode(raw: bytes) -> str:
    """Decode a text member, honouring a UTF-16 or UTF-8 byte-order mark."""
    if raw.startswith(UTF16_BOMS):
        return raw.decode("utf-16")
    for encoding in TEXT_ENCODINGS:
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _scan(archive: zipfile.ZipFile, member: str) -> dict[str, object]:
    """Parse one ProfileN.txt member into axis, intensity and attenuator."""
    text = _decode(_read_member(archive, member))
    rows: list[list[float]] = []
    skipped = 0
    columns = 0

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(PROFILE_COMMENT_PREFIXES):
            skipped += 1
            continue
        parts = [part for part in _SPLIT.split(stripped) if part]
        if len(parts) < 2:
            skipped += 1
            continue
        try:
            values = [float(part) for part in parts[:MAX_COLUMNS]]
        except ValueError:
            skipped += 1
            continue
        rows.append(values)
        columns = max(columns, len(parts))

    if len(rows) < MIN_POINTS:
        raise _reject(
            f"{member} holds {len(rows)} readable data row(s); a diffraction "
            f"pattern needs at least {MIN_POINTS}"
        )

    data = np.asarray([row[:2] for row in rows], dtype=np.float64)
    x = data[:, COL_ANGLE]
    y = data[:, COL_INTENSITY]
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
        raise _reject(f"{member} contains a non-finite angle or intensity")

    attenuation = np.asarray(
        [row[COL_ATTENUATOR] if len(row) > COL_ATTENUATOR else np.nan for row in rows],
        dtype=np.float64,
    )
    if not np.any(np.isfinite(attenuation)):
        attenuation = np.empty(0, dtype=np.float64)

    reversed_axis = False
    if not np.all(np.diff(x) > 0):
        if np.all(np.diff(x) < 0):
            x = x[::-1].copy()
            y = y[::-1].copy()
            attenuation = attenuation[::-1].copy()
            reversed_axis = True
        elif x.size > 1:
            raise _reject(f"{member} has a non-monotonic scan-angle column")

    return {
        "x": x,
        "y": y,
        "attenuation": attenuation,
        "columns": columns,
        "skipped_lines": skipped,
        "reversed": reversed_axis,
    }


def _conditions(
    archive: zipfile.ZipFile, member: str | None
) -> tuple[dict[str, object], str | None]:
    """Read MesurementConditionsN.xml, tolerating a missing or broken file."""
    if member is None:
        return {}, None
    text = _decode(_read_member(archive, member))
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        return {}, f"{member} is not well-formed XML: {exc}"

    flat = _flatten(root)
    axis = _axis_info(root)
    wavelengths = _wavelengths(flat)

    conditions: dict[str, object] = {}
    target = _pick_text(flat, TARGET_NAMES)
    if target:
        conditions["target"] = target
    if wavelengths:
        conditions["wavelengths_angstrom"] = wavelengths
        primary = _primary_wavelength(wavelengths)
        if primary is not None:
            conditions["wavelength_angstrom"] = primary
    if axis:
        if axis.get("name"):
            conditions["scan_axis"] = axis["name"]
        if axis.get("unit"):
            conditions["scan_axis_unit"] = axis["unit"]
    for name, value in (
        ("start", _pick_number(flat, START_NAMES, prefer="scan")),
        ("stop", _pick_number(flat, STOP_NAMES, prefer="scan")),
        ("step", _pick_number(flat, STEP_NAMES, prefer="scan")),
        ("speed", _pick_number(flat, SPEED_NAMES, prefer="scan")),
    ):
        if value is not None:
            conditions[name] = value
    sample = _sample_name(flat)
    if sample:
        conditions["sample_name"] = sample
    slits = _slits(flat)
    if slits:
        conditions["slits"] = slits
    conditions["fields"] = flat
    return conditions, None


def _scan_record(
    *,
    folder: str,
    profile_name: str,
    conditions_name: str | None,
    conditions: dict[str, object],
    conditions_error: str | None,
    scan: dict[str, object],
) -> dict[str, object]:
    """The metadata record of one measurement."""
    record: dict[str, object] = {
        "name": folder,
        "profile": profile_name,
        "conditions": conditions_name,
        "points": int(np.asarray(scan["y"]).size),
        "columns": scan["columns"],
        "skipped_lines": scan["skipped_lines"],
        "reversed": scan["reversed"],
    }
    if conditions_error:
        record["conditions_error"] = conditions_error
    for key, value in conditions.items():
        if key != "fields":
            record[key] = value
    fields = conditions.get("fields")
    if fields:
        record["condition_fields"] = fields

    attenuation = np.asarray(scan["attenuation"], dtype=np.float64)
    if attenuation.size:
        record["attenuator"] = _attenuator_summary(attenuation)
    return record


def _attenuator_summary(values: np.ndarray) -> dict[str, object]:
    finite = values[np.isfinite(values)]
    unique = np.unique(finite)
    return {
        "present": True,
        "varies": bool(unique.size > 1),
        "min": float(finite.min()),
        "max": float(finite.max()),
        "unique": [float(value) for value in unique[:20]],
    }


def _metadata(
    *,
    root_name: str,
    root_error: str | None,
    folders: list[str],
    skipped: list[str],
    records: list[dict[str, object]],
    signals: list[Signal],
) -> Metadata:
    metadata = Metadata()
    metadata["x.label"] = signals[0].x.label
    metadata["x.unit"] = signals[0].x.unit
    metadata["y.label"] = COUNTS_LABEL
    metadata["y.unit"] = COUNTS_UNIT
    metadata["rasx.container"] = "zip"
    metadata["rasx.root"] = root_name
    metadata["rasx.data_folders"] = list(folders)
    metadata["rasx.scan_count"] = len(signals)
    metadata["rasx.scan_records"] = records
    metadata["rasx.confidence"] = CONFIDENCE
    if root_error:
        metadata["rasx.root_error"] = root_error
    if skipped:
        metadata["rasx.skipped_folders"] = list(skipped)
    if any(record.get("reversed") for record in records):
        metadata["x.reordered"] = True
    if any("attenuator" in record for record in records):
        metadata["rasx.attenuator_present"] = True
        metadata["rasx.attenuator_applied"] = False
        metadata["rasx.attenuator_varies"] = any(
            bool(record["attenuator"].get("varies")) for record in records if "attenuator" in record
        )
    metadata["vendor"] = {
        "format": "Rigaku SmartLab RASX",
        "root": root_name,
        "measurements": [
            {key: value for key, value in record.items() if key != "condition_fields"}
            for record in records
        ],
    }
    return metadata


def _flatten(element: ElementTree.Element) -> dict[str, str]:
    """Every leaf text and attribute of a conditions XML, keyed by its path."""
    flat: dict[str, str] = {}

    def walk(node: ElementTree.Element, path: list[str]) -> None:
        here = path + [_local(node.tag)]
        children = list(node)
        text = (node.text or "").strip()
        if text and not children:
            flat[".".join(here)] = text
        for key, value in node.attrib.items():
            if value.strip():
                flat[".".join(here) + "@" + key] = value.strip()
        for child in children:
            walk(child, here)

    walk(element, [])
    return flat


def _axis_info(root: ElementTree.Element) -> dict[str, str]:
    """The scanned ``Axis`` element's name, unit, position and resolution."""
    axes = [element for element in root.iter() if _local(element.tag) == AXIS_ELEMENT]
    if not axes:
        return {}
    chosen = axes[0]
    for element in axes:
        if _attribute(element, AXIS_STATE_ATTR).lower() == SCAN_STATE:
            chosen = element
            break
    values = {
        "name": _attribute(chosen, AXIS_NAME_ATTR),
        "unit": _attribute(chosen, AXIS_UNIT_ATTR),
        "position": _attribute(chosen, AXIS_POSITION_ATTR),
        "offset": _attribute(chosen, AXIS_OFFSET_ATTR),
        "resolution": _attribute(chosen, AXIS_RESOLUTION_ATTR),
        "state": _attribute(chosen, AXIS_STATE_ATTR),
    }
    return {key: value for key, value in values.items() if value}


def _attribute(element: ElementTree.Element, name: str) -> str:
    for key, value in element.attrib.items():
        if key.lower() == name.lower():
            return value.strip()
    return ""


def _wavelengths(flat: dict[str, str]) -> dict[str, float]:
    values: dict[str, float] = {}
    for path, text in flat.items():
        if "@" in path:
            continue
        leaf = _leaf(path)
        if "wavelength" not in leaf:
            continue
        number = _number(text)
        if number is not None:
            values[leaf] = number
    return values


def _primary_wavelength(values: dict[str, float]) -> float | None:
    for key, value in values.items():
        if "alpha1" in key:
            return value
    return next(iter(values.values()), None)


def _sample_name(flat: dict[str, str]) -> str | None:
    for path, text in flat.items():
        if "@" in path:
            continue
        lower_path = path.lower()
        if "sample" in lower_path and _leaf(path) in ("name", "id", *SAMPLE_NAMES):
            return text
    return _pick_text(flat, (*SAMPLE_NAMES, "sample"))


def _slits(flat: dict[str, str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for path, text in flat.items():
        if "@" in path:
            continue
        if "slit" in path.lower() or _leaf(path) in SLIT_NAMES:
            values[path] = text
    return values


def _pick_number(
    flat: dict[str, str], names: tuple[str, ...], *, prefer: str | None = None
) -> float | None:
    candidates: list[tuple[int, str, float]] = []
    for path, text in flat.items():
        if "@" in path or _leaf(path) not in names:
            continue
        number = _number(text)
        if number is None:
            continue
        rank = 0 if prefer and prefer in path.lower() else 1
        candidates.append((rank, path, number))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][2]


def _pick_text(
    flat: dict[str, str], names: tuple[str, ...], *, prefer: str | None = None
) -> str | None:
    candidates: list[tuple[int, str, str]] = []
    for path, text in flat.items():
        if "@" in path or _leaf(path) not in names:
            continue
        rank = 0 if prefer and prefer in path.lower() else 1
        candidates.append((rank, path, text))
    if not candidates:
        return None
    candidates.sort()
    return candidates[0][2]


def _leaf(path: str) -> str:
    return path.rsplit(".", 1)[-1].split("@", 1)[0].lower()


def _number(text: str) -> float | None:
    match = _NUMBER.search(text)
    if match is None:
        return None
    try:
        return float(match.group())
    except ValueError:
        return None


def _text_field(conditions: dict[str, object], key: str) -> str | None:
    value = conditions.get(key)
    return value if isinstance(value, str) and value else None


def _local(tag: object) -> str:
    text = str(tag)
    return text.rsplit("}", 1)[-1]
