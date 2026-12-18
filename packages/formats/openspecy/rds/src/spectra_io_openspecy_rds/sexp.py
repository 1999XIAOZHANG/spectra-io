"""Parse the R serialization stream (SEXP) used by ``saveRDS()``.

The parser is deliberately small and dependency free: it walks the XDR stream
described by R Internals, "Serialization Formats", and returns a tree of
:class:`RSexp` nodes. It covers the SEXP types an OpenSpecy spectral object is
made of (numeric vectors, strings, lists, data frames and their attributes)
plus a few opaque types that must be skipped to stay in sync with the stream.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from spectra_io import FormatError

from .constants import (
    ASCII_SERIALIZATION_HEADER,
    CHARSXP_ENCODINGS,
    FLAG_HAS_ATTR,
    FLAG_HAS_TAG,
    FLAG_LEVELS_SHIFT,
    MAX_DEPTH,
    MAX_ELEMENTS,
    MAX_ENCODING_NAME_BYTES,
    MAX_STRING_BYTES,
    NA_INTEGER,
    R_ALTREP_SXP,
    R_BUILTINSXP,
    R_CHARSXP,
    R_CPLXSXP,
    R_ENVSXP,
    R_EXPRSXP,
    R_EXTPTRSXP,
    R_INTSXP,
    R_LGLSXP,
    R_NAMESPACESXP,
    R_NILSXP,
    R_NILVALUE_SXP,
    R_PACKAGESXP,
    R_PAIRLIST_TYPES,
    R_PERSISTSXP,
    R_PLACEHOLDER_TYPES,
    R_RAWSXP,
    R_REALSXP,
    R_REFSXP,
    R_S4SXP,
    R_SPECIALSXP,
    R_STRSXP,
    R_SYMSXP,
    R_VECSXP,
    R_WEAKREFSXP,
    SERIALIZATION_HEADERS,
    SERIALIZATION_VERSIONS,
    TYPE_MASK,
)

FORMAT_NAME = "openspecy-rds"


@dataclass
class RSexp:
    """One deserialized R object.

    kind is a readable name (``"real"``, ``"character"``, ``"list"``, ...).
    value holds the payload: a numpy array for vectors, a string for a
    CHARSXP, a list for VECSXP/EXPRSXP, ``(tag, value)`` pairs for a pairlist,
    and ``None`` for opaque objects such as environments.
    """

    kind: str
    value: Any = None
    attrs: dict[str, Any] = field(default_factory=dict)

    def attr(self, name: str) -> Any | None:
        return self.attrs.get(name)

    def class_names(self) -> tuple[str, ...]:
        return as_strings(self.attrs.get("class")) or ()

    def names(self) -> tuple[str, ...]:
        return as_strings(self.attrs.get("names")) or ()


@dataclass(frozen=True)
class RdsObject:
    """A parsed RDS file: the header facts plus the top level object."""

    header: bytes
    endian: str
    serialization_version: int
    writer_version: str
    min_reader_version: str
    native_encoding: str
    value: RSexp | None


def as_float_array(node: Any) -> np.ndarray | None:
    """Return the payload of a numeric-ish vector, or None."""
    if isinstance(node, RSexp) and node.kind in {"real", "integer", "logical"}:
        return node.value
    return None


def as_strings(node: Any) -> tuple[str, ...] | None:
    """Return the payload of a character vector, or None."""
    if isinstance(node, RSexp) and node.kind == "character":
        return tuple("" if item is None else item for item in node.value)
    return None


def as_list(node: Any) -> list[Any] | None:
    """Return the payload of a generic vector (list), or None."""
    if isinstance(node, RSexp) and node.kind == "list":
        return node.value
    return None


def as_pairlist(node: Any) -> list[tuple[str | None, Any]] | None:
    """Return the cells of a pairlist, or None."""
    if isinstance(node, RSexp) and node.kind == "pairlist":
        return node.value
    return None


def attributes_of(node: Any) -> dict[str, Any]:
    """The attributes of a node, or an empty mapping."""
    return node.attrs if isinstance(node, RSexp) else {}


def decode_r_version(value: int) -> str:
    """Decode R's packed version integer (for example 0x040301 -> 4.3.1)."""
    return f"{(value >> 16) & 0xFF}.{(value >> 8) & 0xFF}.{value & 0xFF}"


def parse_rds(data: bytes) -> RdsObject:
    """Parse an uncompressed RDS byte stream."""
    if len(data) < 2:
        raise FormatError(
            "the file is too short to be an RDS serialization",
            format_name=FORMAT_NAME,
        )
    header = data[:2]
    if header == ASCII_SERIALIZATION_HEADER:
        raise FormatError(
            "ASCII R serialization is not supported; save with ascii = FALSE",
            format_name=FORMAT_NAME,
        )
    if header not in SERIALIZATION_HEADERS:
        raise FormatError(
            f"unexpected serialization header {header!r}; expected 'X\\n' (XDR) or 'B\\n'",
            offset=0,
            format_name=FORMAT_NAME,
        )

    endian = SERIALIZATION_HEADERS[header]
    reader = _SexpReader(data, endian, start=2)
    serialization_version, writer_version, min_reader_version = reader.read_version_block()
    if serialization_version not in SERIALIZATION_VERSIONS:
        raise FormatError(
            f"unsupported R serialization version {serialization_version}",
            offset=2,
            format_name=FORMAT_NAME,
        )
    native_encoding = reader.read_native_encoding(serialization_version)
    value = reader.parse_item()
    return RdsObject(
        header=header,
        endian=endian,
        serialization_version=serialization_version,
        writer_version=decode_r_version(writer_version),
        min_reader_version=decode_r_version(min_reader_version),
        native_encoding=native_encoding,
        value=value,
    )


class _SexpReader:
    """A cursor over an uncompressed R serialization stream."""

    def __init__(self, data: bytes, endian: str, start: int = 0) -> None:
        self.data = data
        self.endian = endian
        self.position = start
        #: Version 3 reference table. Symbols, environments and external
        #: pointers are added in stream order and later replaced by REFSXP.
        self.refs: list[Any] = []
        self.version = 2

    # -- primitive reads ---------------------------------------------------

    def read_version_block(self) -> tuple[int, int, int]:
        if self.position + 12 > len(self.data):
            raise FormatError(
                "truncated RDS version block",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        values = struct.unpack_from(f"{self.endian}iii", self.data, self.position)
        self.position += 12
        self.version = values[0]
        return values

    def read_native_encoding(self, version: int) -> str:
        """Version 3 stores the writer's native encoding after the version block."""
        if version < 3:
            return ""
        length = self.read_int()
        if length < 0 or length > MAX_ENCODING_NAME_BYTES:
            raise FormatError(
                f"invalid native encoding name length {length}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        raw = self.read_bytes(length, what="native encoding name")
        return raw.decode("latin-1")

    def read_int(self) -> int:
        if self.position + 4 > len(self.data):
            raise FormatError(
                "truncated R serialization integer",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        value = struct.unpack_from(f"{self.endian}i", self.data, self.position)[0]
        self.position += 4
        return value

    def read_double(self) -> float:
        if self.position + 8 > len(self.data):
            raise FormatError(
                "truncated R serialization double",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        value = struct.unpack_from(f"{self.endian}d", self.data, self.position)[0]
        self.position += 8
        return value

    def read_bytes(self, count: int, *, what: str) -> bytes:
        if count < 0 or self.position + count > len(self.data):
            raise FormatError(
                f"truncated R serialization {what}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        value = self.data[self.position : self.position + count]
        self.position += count
        return value

    def read_length(self) -> int:
        """Read a vector length, including R's long vector encoding."""
        length = self.read_int()
        if length == -1:
            upper = self.read_int()
            lower = self.read_int()
            if upper < 0 or lower < 0:
                raise FormatError(
                    "invalid long vector length in the R serialization",
                    offset=self.position,
                    format_name=FORMAT_NAME,
                )
            length = (upper << 32) + lower
        if length < 0:
            raise FormatError(
                f"negative vector length {length} in the R serialization",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        if length > MAX_ELEMENTS:
            raise FormatError(
                f"vector length {length} exceeds the reader limit of {MAX_ELEMENTS}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        return length

    # -- SEXP tree ---------------------------------------------------------

    def parse_item(self, depth: int = 0) -> Any:
        """Read one SEXP and return its node."""
        if depth > MAX_DEPTH:
            raise FormatError(
                f"R serialization nests deeper than {MAX_DEPTH} levels",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        return self.parse_flags(self.read_int(), depth)

    def parse_flags(self, flags: int, depth: int) -> Any:
        type_code = flags & TYPE_MASK
        levels = (flags >> FLAG_LEVELS_SHIFT) & 0x3

        if type_code == R_NILVALUE_SXP or type_code == R_NILSXP:
            return None
        if type_code == R_REFSXP:
            return self.read_reference(flags)
        if type_code in R_PLACEHOLDER_TYPES:
            return RSexp("special", type_code)
        if type_code == R_ALTREP_SXP:
            return self.parse_altrep(flags, depth)
        if type_code == R_SYMSXP:
            return self.parse_symbol(depth)
        if type_code in (R_PACKAGESXP, R_NAMESPACESXP):
            return self.parse_named_environment(flags, depth)
        if type_code == R_PERSISTSXP:
            return self.parse_persistent(flags, depth)
        if type_code == R_CHARSXP:
            return self.parse_charsxp(flags & FLAG_HAS_ATTR, levels, depth)
        if type_code in R_PAIRLIST_TYPES:
            return self.parse_pairlist(flags, depth)
        if type_code == R_ENVSXP:
            return self.parse_environment(flags, depth)
        if type_code == R_EXTPTRSXP:
            return self.parse_external_pointer(flags, depth)
        if type_code == R_WEAKREFSXP:
            node = RSexp("weakref")
            self.add_reference(node)
            node.attrs = self.read_attributes(flags & FLAG_HAS_ATTR, depth)
            return node
        if type_code in (R_SPECIALSXP, R_BUILTINSXP):
            return self.parse_primitive(flags & FLAG_HAS_ATTR, depth)
        if type_code in (R_S4SXP,):
            return self.finish(RSexp("s4"), flags & FLAG_HAS_ATTR, depth)

        node = self.parse_vector(type_code, flags, levels, depth)
        return node

    def parse_vector(self, type_code: int, flags: int, levels: int, depth: int) -> Any:
        if type_code in (R_LGLSXP, R_INTSXP):
            length = self.read_length()
            raw = self.read_bytes(length * 4, what="integer vector")
            values = np.frombuffer(raw, dtype=np.dtype(f"{self.endian}i4")).astype(np.float64)
            values[values == NA_INTEGER] = np.nan
            node = RSexp("logical" if type_code == R_LGLSXP else "integer", values)
        elif type_code == R_REALSXP:
            length = self.read_length()
            raw = self.read_bytes(length * 8, what="real vector")
            node = RSexp("real", np.frombuffer(raw, dtype=np.dtype(f"{self.endian}f8")).copy())
        elif type_code == R_CPLXSXP:
            length = self.read_length()
            raw = self.read_bytes(length * 16, what="complex vector")
            node = RSexp("complex", np.frombuffer(raw, dtype=np.dtype(f"{self.endian}c16")).copy())
        elif type_code == R_STRSXP:
            length = self.read_length()
            node = RSexp("character", [self.parse_item(depth + 1) for _ in range(length)])
            node.value = [self._string_element(item) for item in node.value]
        elif type_code in (R_VECSXP, R_EXPRSXP):
            length = self.read_length()
            node = RSexp("list", [self.parse_item(depth + 1) for _ in range(length)])
        elif type_code == R_RAWSXP:
            length = self.read_length()
            raw = self.read_bytes(length, what="raw vector")
            node = RSexp("raw", np.frombuffer(raw, dtype=np.uint8).copy())
        else:
            raise FormatError(
                f"unsupported R SEXP type {type_code} in the RDS stream",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        node.attrs = self.read_attributes(flags & FLAG_HAS_ATTR, depth)
        return node

    def parse_symbol(self, depth: int) -> RSexp:
        print_name = self.parse_item(depth + 1)
        if not isinstance(print_name, RSexp) or print_name.kind != "character":
            raise FormatError(
                "R symbol without a character print name",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        node = RSexp("symbol", print_name.value)
        node.attrs = print_name.attrs
        self.add_reference(node)
        return node

    def parse_charsxp(self, has_attr: bool, levels: int, depth: int) -> RSexp:
        length = self.read_int()
        if length < -1:
            raise FormatError(
                f"invalid CHARSXP length {length}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        if length == -1:
            text: str | None = None
        else:
            if length > MAX_STRING_BYTES:
                raise FormatError(
                    f"string of {length} bytes exceeds the reader limit",
                    offset=self.position,
                    format_name=FORMAT_NAME,
                )
            raw = self.read_bytes(length, what="string")
            text = _decode_string(raw, CHARSXP_ENCODINGS.get(levels, "native"))
        node = self.finish(RSexp("character", text), has_attr, depth)
        return node

    def parse_pairlist(self, flags: int, depth: int) -> RSexp:
        cells: list[tuple[str | None, Any]] = []
        while True:
            type_code = flags & TYPE_MASK
            if type_code == R_NILVALUE_SXP:
                break
            if type_code not in R_PAIRLIST_TYPES:
                # A pairlist whose CDR is not another pairlist (a dotted pair).
                cells.append((None, self.parse_flags(flags, depth + 1)))
                break
            if flags & FLAG_HAS_ATTR:
                # A cons cell can technically carry attributes; consume them so
                # the cursor stays aligned.
                self.read_attributes(True, depth)
            tag: str | None = None
            if flags & FLAG_HAS_TAG:
                tag_node = self.parse_item(depth + 1)
                if not isinstance(tag_node, RSexp) or tag_node.kind != "symbol":
                    raise FormatError(
                        "pairlist tag is not an R symbol",
                        offset=self.position,
                        format_name=FORMAT_NAME,
                    )
                tag = tag_node.value
            value = self.parse_item(depth + 1)
            cells.append((tag, value))
            flags = self.read_int()
            if flags & TYPE_MASK == R_NILVALUE_SXP:
                break
        return RSexp("pairlist", cells, attrs={})

    def parse_altrep(self, flags: int, depth: int) -> RSexp:
        info = self.parse_item(depth + 1)
        state = self.parse_item(depth + 1)
        attrs = self.read_attributes_unconditional(depth + 1)
        class_name = _altrep_class_name(info)
        values = as_float_array(state)
        if class_name not in (
            "compact_intseq",
            "compact_realseq",
        ):
            raise FormatError(
                f"unsupported ALTREP class {class_name!r} in the RDS stream; "
                "save the object with ALTREP compact sequences expanded",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        if values is None or values.size < 3:
            raise FormatError(
                f"invalid ALTREP state for class {class_name!r}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        length, first, step = (float(values[0]), float(values[1]), float(values[2]))
        if not np.isfinite(length) or length < 0 or length > MAX_ELEMENTS:
            raise FormatError(
                f"invalid ALTREP sequence length {length!r}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        sequence = first + step * np.arange(int(length), dtype=np.float64)
        kind = "integer" if class_name == "compact_intseq" else "real"
        return RSexp(kind, sequence, attrs=attrs)

    def parse_environment(self, flags: int, depth: int) -> RSexp:
        self.read_int()  # locked flag
        node = RSexp("environment")
        self.add_reference(node)
        self.parse_item(depth + 1)  # enclosure
        self.parse_item(depth + 1)  # frame
        self.parse_item(depth + 1)  # hash table
        node.attrs = self.read_attributes(flags & FLAG_HAS_ATTR, depth)
        return node

    def parse_external_pointer(self, flags: int, depth: int) -> RSexp:
        node = RSexp("externalptr")
        self.add_reference(node)
        self.parse_item(depth + 1)  # protected object
        self.parse_item(depth + 1)  # tag
        node.attrs = self.read_attributes(flags & FLAG_HAS_ATTR, depth)
        return node

    def parse_primitive(self, has_attr: bool, depth: int) -> RSexp:
        length = self.read_int()
        if length < 0 or length > 255:
            raise FormatError(
                f"invalid primitive name length {length}",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        raw = self.read_bytes(length, what="primitive name")
        return self.finish(RSexp("primitive", raw.decode("latin-1")), has_attr, depth)

    def parse_named_environment(self, flags: int, depth: int) -> RSexp:
        name_node = self.parse_item(depth + 1)
        strings = as_strings(name_node)
        node = RSexp("environment", strings[0] if strings else None)
        self.add_reference(node)
        node.attrs = self.read_attributes(flags & FLAG_HAS_ATTR, depth)
        return node

    def parse_persistent(self, flags: int, depth: int) -> RSexp:
        name_node = self.parse_item(depth + 1)
        node = RSexp("persistent", as_strings(name_node))
        self.add_reference(node)
        return self.finish(node, flags & FLAG_HAS_ATTR, depth)

    def finish(self, node: RSexp, has_attr: bool, depth: int) -> RSexp:
        node.attrs = self.read_attributes(has_attr, depth)
        return node

    # -- helpers -----------------------------------------------------------

    def read_attributes(self, has_attr: bool, depth: int) -> dict[str, Any]:
        if not has_attr:
            return {}
        return self.attributes_from(self.parse_item(depth + 1))

    def read_attributes_unconditional(self, depth: int) -> dict[str, Any]:
        return self.attributes_from(self.parse_item(depth + 1))

    def attributes_from(self, node: Any) -> dict[str, Any]:
        if node is None:
            return {}
        cells = as_pairlist(node)
        if cells is None:
            raise FormatError(
                "R attribute list is not a pairlist",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        attrs: dict[str, Any] = {}
        for tag, value in cells:
            if tag is None:
                raise FormatError(
                    "R attribute without a symbol tag",
                    offset=self.position,
                    format_name=FORMAT_NAME,
                )
            attrs[str(tag)] = value
        return attrs

    def read_reference(self, flags: int) -> Any:
        index = flags >> 8
        if index == 0:
            index = self.read_int()
        if not 1 <= index <= len(self.refs):
            raise FormatError(
                f"R serialization reference {index} is outside the reference table",
                offset=self.position,
                format_name=FORMAT_NAME,
            )
        return self.refs[index - 1]

    def add_reference(self, node: Any) -> None:
        if self.version >= 3:
            self.refs.append(node)

    @staticmethod
    def _string_element(node: Any) -> str | None:
        if node is None:
            return None
        if isinstance(node, RSexp) and node.kind == "character":
            return node.value
        raise FormatError(
            "R character vector contains a non-string element",
            format_name=FORMAT_NAME,
        )


def _decode_string(raw: bytes, encoding: str) -> str:
    if encoding == "utf-8":
        return raw.decode("utf-8", errors="replace")
    if encoding == "latin-1" or encoding == "bytes":
        return raw.decode("latin-1")
    # "native" strings carry no encoding mark; UTF-8 covers modern R sessions
    # and Latin-1 is the safe fallback for older ones.
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _altrep_class_name(info: Any) -> str:
    cells = as_pairlist(info)
    if cells:
        first = cells[0][1]
        if isinstance(first, RSexp) and first.kind == "symbol":
            return str(first.value)
    return "<unknown>"
