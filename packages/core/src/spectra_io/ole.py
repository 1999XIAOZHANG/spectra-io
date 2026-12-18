"""A minimal reader for OLE2 compound documents (Microsoft Compound File).

Only what the spectroscopy formats need: list the streams (with their full
paths below the root storage) and read them. This keeps the project free of
third-party runtime dependencies beyond numpy.

The layout is the published compound file binary format: a 512 byte header, a
FAT that chains the sectors, a directory of 128 byte entries, and a separate
mini FAT for the streams smaller than the mini stream cutoff.
"""

from __future__ import annotations

import struct

from spectra_io import FormatError

from .probe import OLE2_SIGNATURE

#: The compound document signature.
MAGIC = OLE2_SIGNATURE

#: Directory entry object types.
TYPE_STORAGE = 1
TYPE_STREAM = 2
TYPE_ROOT = 5

#: Special sector numbers.
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD
DIFSECT = 0xFFFFFFFC

#: The default mini stream cutoff (4096 bytes).
DEFAULT_MINI_CUTOFF = 4096


class CompoundFile:
    """Read the streams of an OLE2 compound document."""

    def __init__(self, data: bytes, format_name: str = "ole2") -> None:
        if data[:8] != MAGIC:
            raise FormatError("not an OLE2 compound document", format_name=format_name)
        if len(data) < 512:
            raise FormatError("the compound document header is truncated", format_name=format_name)

        self._data = data
        self._format_name = format_name

        self._sector_size = 1 << struct.unpack_from("<H", data, 30)[0]
        self._mini_sector_size = 1 << struct.unpack_from("<H", data, 32)[0]
        self._fat_sector_count = struct.unpack_from("<I", data, 44)[0]
        self._directory_start = struct.unpack_from("<I", data, 48)[0]
        self._mini_cutoff = struct.unpack_from("<I", data, 56)[0] or DEFAULT_MINI_CUTOFF
        self._mini_fat_start = struct.unpack_from("<I", data, 60)[0]
        self._mini_fat_count = struct.unpack_from("<I", data, 64)[0]
        self._difat_start = struct.unpack_from("<I", data, 68)[0]
        self._difat_count = struct.unpack_from("<I", data, 72)[0]

        self._fat = self._read_fat()
        self._mini_fat = self._read_mini_fat()
        self._entries = self._read_directory()
        self._paths = self._build_paths()

    # -- public API ----------------------------------------------------

    def streams(self) -> dict[str, bytes]:
        """Every stream in the document, keyed by its full path."""
        result: dict[str, bytes] = {}
        for index, entry in enumerate(self._entries):
            if entry["type"] != TYPE_STREAM:
                continue
            path = self._paths.get(index)
            if path is None:
                continue
            result[path] = self._read_stream(entry)
        return result

    def stream_paths(self) -> list[str]:
        """The paths of every stream, in directory order."""
        return [
            self._paths[index]
            for index, entry in enumerate(self._entries)
            if entry["type"] == TYPE_STREAM and index in self._paths
        ]

    def read_path(self, path: str) -> bytes | None:
        """One stream by its full path, for example DataStorage0/DataSet0/X Data.1."""
        target = path if path.endswith("/") else path + "/"
        for index, entry in enumerate(self._entries):
            if entry["type"] != TYPE_STREAM:
                continue
            if self._paths.get(index) == target:
                return self._read_stream(entry)
        return None

    def read(self, name: str) -> bytes | None:
        """One stream by its leaf name, wherever it sits in the tree."""
        for entry in self._entries:
            if entry["type"] == TYPE_STREAM and entry["name"] == name:
                return self._read_stream(entry)
        return None

    # -- internals -----------------------------------------------------

    def _sector(self, index: int) -> bytes:
        """The raw bytes of one sector."""
        start = 512 + index * self._sector_size
        end = start + self._sector_size
        if index < 0 or start >= len(self._data):
            raise FormatError(
                f"sector {index} is outside the document",
                format_name=self._format_name,
            )
        return self._data[start:end]

    def _chain(self, start: int, fat: list[int]) -> list[int]:
        """Follow a sector chain."""
        chain: list[int] = []
        current = start
        seen: set[int] = set()
        while current not in (ENDOFCHAIN, FREESECT) and current < len(fat):
            if current in seen:
                raise FormatError(
                    f"the sector chain loops at {current}",
                    format_name=self._format_name,
                )
            seen.add(current)
            chain.append(current)
            current = fat[current]
        return chain

    def _fat_sector_numbers(self) -> list[int]:
        """The sector numbers that hold the FAT, taken from the DIFAT."""
        numbers: list[int] = []
        for index in range(109):
            value = struct.unpack_from("<I", self._data, 76 + 4 * index)[0]
            if value in (FREESECT, ENDOFCHAIN):
                break
            numbers.append(value)

        current = self._difat_start
        entries_per_sector = self._sector_size // 4 - 1
        while current not in (ENDOFCHAIN, FREESECT) and len(numbers) < self._fat_sector_count + 109:
            sector = self._sector(current)
            for _ in range(entries_per_sector):
                value = struct.unpack_from("<I", sector, 4 * index)[0]
                if value in (FREESECT, ENDOFCHAIN):
                    break
                numbers.append(value)
            current = struct.unpack_from("<I", sector, 4 * entries_per_sector)[0]
        return numbers[: self._fat_sector_count] if self._fat_sector_count else numbers

    def _read_fat(self) -> list[int]:
        """Build the sector allocation table."""
        fat: list[int] = []
        for sector_number in self._fat_sector_numbers():
            sector = self._sector(sector_number)
            for index in range(self._sector_size // 4):
                fat.append(struct.unpack_from("<I", sector, 4 * index)[0])
        return fat

    def _read_mini_fat(self) -> list[int]:
        """Build the mini sector allocation table."""
        if self._mini_fat_start in (ENDOFCHAIN, FREESECT) or not self._mini_fat_count:
            return []
        mini_fat: list[int] = []
        for sector_number in self._chain(self._mini_fat_start, self._fat):
            sector = self._sector(sector_number)
            for index in range(self._sector_size // 4):
                mini_fat.append(struct.unpack_from("<I", sector, 4 * index)[0])
        return mini_fat

    def _read_directory(self) -> list[dict]:
        """Read the directory entries."""
        entries: list[dict] = []
        raw = b"".join(
            self._sector(sector_number)
            for sector_number in self._chain(self._directory_start, self._fat)
        )
        for offset in range(0, len(raw) - 127, 128):
            entry = raw[offset : offset + 128]
            name_length = struct.unpack_from("<H", entry, 64)[0]
            name = ""
            if name_length >= 2:
                name = entry[: name_length - 2].decode("utf-16-le", errors="replace")
            entries.append(
                {
                    "name": name,
                    "type": entry[66],
                    "left": struct.unpack_from("<I", entry, 68)[0],
                    "right": struct.unpack_from("<I", entry, 72)[0],
                    "child": struct.unpack_from("<I", entry, 76)[0],
                    "start": struct.unpack_from("<I", entry, 116)[0],
                    "size": struct.unpack_from("<Q", entry, 120)[0],
                }
            )
        return entries

    def _build_paths(self) -> dict[int, str]:
        """Walk the directory tree and record the path of every entry."""
        paths: dict[int, str] = {}
        if not self._entries:
            return paths

        def visit(index: int, prefix: str, seen: set[int]) -> None:
            if index in (FREESECT, ENDOFCHAIN) or index >= len(self._entries):
                return
            if index in seen:
                return
            seen.add(index)
            entry = self._entries[index]
            path = prefix + entry["name"] + "/"
            paths[index] = path
            if entry["type"] == TYPE_STORAGE:
                visit(entry["child"], path, seen)
            visit(entry["left"], prefix, seen)
            visit(entry["right"], prefix, seen)

        root = self._entries[0]
        visit(root["child"], "", set())
        return paths

    def _read_stream(self, entry: dict) -> bytes:
        """Read one stream, from the mini stream when it is small."""
        size = int(entry["size"])
        if size == 0:
            return b""
        if size < self._mini_cutoff and self._mini_fat:
            return self._read_mini_stream(entry, size)
        chunks = [
            self._sector(sector_number)
            for sector_number in self._chain(int(entry["start"]), self._fat)
        ]
        return b"".join(chunks)[:size]

    def _read_mini_stream(self, entry: dict, size: int) -> bytes:
        """Read a stream that lives in the mini stream."""
        root = self._entries[0] if self._entries else None
        if root is None:
            raise FormatError(
                "the compound document has no root entry",
                format_name=self._format_name,
            )
        mini_stream = b"".join(
            self._sector(sector_number)
            for sector_number in self._chain(int(root["start"]), self._fat)
        )[: int(root["size"])]

        chunks: list[bytes] = []
        for mini_sector in self._chain(int(entry["start"]), self._mini_fat):
            start = mini_sector * self._mini_sector_size
            chunks.append(mini_stream[start : start + self._mini_sector_size])
        return b"".join(chunks)[:size]


def read_streams(data: bytes, format_name: str = "ole2") -> dict[str, bytes]:
    """Every stream of a compound document, keyed by its full path."""
    return CompoundFile(data, format_name=format_name).streams()
