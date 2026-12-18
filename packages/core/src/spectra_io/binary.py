"""Byte-level helpers shared by format plugins.

Plugins are expected to use these so that every malformed-file error carries the
offset where parsing gave up.
"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from .errors import FormatError


class ByteReader:
    """A bounds-checked cursor over a bytes buffer."""

    def __init__(self, data: bytes, *, format_name: str | None = None) -> None:
        self._data = data
        self._pos = 0
        self.format_name = format_name

    @classmethod
    def from_path(
        cls,
        path: Path | str,
        *,
        offset: int = 0,
        length: int | None = None,
        format_name: str | None = None,
    ) -> ByteReader:
        """Read (a slice of) a file into memory."""
        with open(path, "rb") as fh:
            fh.seek(offset)
            data = fh.read() if length is None else fh.read(length)
        return cls(data, format_name=format_name)

    @property
    def position(self) -> int:
        return self._pos

    @property
    def remaining(self) -> int:
        return len(self._data) - self._pos

    def seek(self, position: int) -> None:
        if not 0 <= position <= len(self._data):
            raise FormatError(
                f"seek to {position} outside buffer of {len(self._data)} bytes",
                offset=position,
                format_name=self.format_name,
            )
        self._pos = position

    def read(self, count: int) -> bytes:
        if count < 0:
            raise FormatError(f"negative read length {count}", format_name=self.format_name)
        end = self._pos + count
        if end > len(self._data):
            raise FormatError(
                f"unexpected end of file: need {count} bytes at offset {self._pos}, "
                f"only {self.remaining} left",
                offset=self._pos,
                format_name=self.format_name,
            )
        chunk = self._data[self._pos : end]
        self._pos = end
        return chunk

    def skip(self, count: int) -> None:
        self.read(count)

    def unpack(self, fmt: str) -> tuple:
        """Unpack a struct format, converting truncation into a FormatError."""
        size = struct.calcsize(fmt)
        try:
            return struct.unpack(fmt, self.read(size))
        except struct.error as exc:
            raise FormatError(
                f"cannot unpack {fmt!r} at offset {self._pos - size}: {exc}",
                offset=self._pos - size,
                format_name=self.format_name,
            ) from exc

    def array(self, dtype: str, count: int, *, offset: int | None = None) -> np.ndarray:
        """Read count values of the given numpy dtype."""
        if offset is not None:
            self.seek(offset)
        raw = self.read(count * np.dtype(dtype).itemsize)
        return np.frombuffer(raw, dtype=dtype, count=count)

    def cstring(self, *, encoding: str = "utf-8") -> str:
        """Read a NUL-terminated string."""
        end = self._data.find(b"\x00", self._pos)
        if end == -1:
            raise FormatError(
                "unterminated string",
                offset=self._pos,
                format_name=self.format_name,
            )
        raw = self._data[self._pos : end]
        self._pos = end + 1
        return raw.decode(encoding, errors="replace")
