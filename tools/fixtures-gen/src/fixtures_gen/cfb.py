"""Write OLE2 compound documents, for synthetic fixtures.

Mirrors the reader in spectra_io.ole: a 512 byte header, a FAT, a directory of
128 byte entries and a mini FAT for the small streams. The directory tree is
built as a right leaning sibling chain, which every reader understands.
"""

from __future__ import annotations

import struct

SECTOR_SIZE = 512
MINI_SECTOR_SIZE = 64
MINI_CUTOFF = 4096

FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD

OLE_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")

#: The directory index of the root entry.
ROOT_INDEX = 0


def write_cfb(tree: dict) -> bytes:
    """Write a compound document from a nested dict.

    The keys are entry names; a bytes value is a stream, a dict value is a
    storage whose keys are its children.
    """
    entries: list[dict] = []

    def add(name: str, node, parent: int) -> None:
        index = len(entries)
        if isinstance(node, dict):
            entries.append({"name": name, "type": 1, "data": b"", "parent": parent})
            for key, value in node.items():
                add(key, value, index + 1)
        else:
            entries.append({"name": name, "type": 2, "data": bytes(node), "parent": parent})

    for key, value in tree.items():
        add(key, value, ROOT_INDEX)

    children: dict[int, list[int]] = {}
    for index, entry in enumerate(entries):
        children.setdefault(entry["parent"], []).append(index + 1)

    mini_data = bytearray()
    mini_fat: list[int] = []
    for entry in entries:
        if entry["type"] != 2:
            continue
        size = len(entry["data"])
        if size >= MINI_CUTOFF:
            continue
        start = len(mini_data) // MINI_SECTOR_SIZE
        count = max(1, (size + MINI_SECTOR_SIZE - 1) // MINI_SECTOR_SIZE)
        mini_data += entry["data"].ljust(count * MINI_SECTOR_SIZE, b"\x00")
        for offset in range(count):
            mini_fat.append(start + offset + 1 if offset + 1 < count else ENDOFCHAIN)
        entry["mini_start"] = start

    directory_sectors = ((len(entries) + 1) * 128 + SECTOR_SIZE - 1) // SECTOR_SIZE
    minifat_sectors = (len(mini_fat) * 4 + SECTOR_SIZE - 1) // SECTOR_SIZE
    ministream_sectors = (len(mini_data) + SECTOR_SIZE - 1) // SECTOR_SIZE

    big = [entry for entry in entries if entry["type"] == 2 and len(entry["data"]) >= MINI_CUTOFF]
    big_counts = [(len(entry["data"]) + SECTOR_SIZE - 1) // SECTOR_SIZE for entry in big]

    fat_sectors = 1
    for _ in range(10):
        total = (
            fat_sectors + directory_sectors + minifat_sectors + ministream_sectors + sum(big_counts)
        )
        needed = max(1, (total + SECTOR_SIZE // 4 - 1) // (SECTOR_SIZE // 4))
        if needed == fat_sectors:
            break
        fat_sectors = needed

    directory_start = fat_sectors
    minifat_start = directory_start + directory_sectors
    ministream_start = minifat_start + minifat_sectors
    next_sector = ministream_start + ministream_sectors
    big_starts: list[int] = []
    for count in big_counts:
        big_starts.append(next_sector)
        next_sector += count

    fat = [FREESECT] * (fat_sectors * (SECTOR_SIZE // 4))
    for index in range(fat_sectors):
        fat[index] = FATSECT

    def chain(start: int, count: int) -> None:
        for offset in range(count):
            fat[start + offset] = start + offset + 1 if offset + 1 < count else ENDOFCHAIN

    chain(directory_start, directory_sectors)
    chain(minifat_start, minifat_sectors)
    chain(ministream_start, ministream_sectors)
    for _start, count in zip(big_starts, big_counts, strict=False):
        chain(start, count)

    def dir_entry(name, etype, left, right, child, start, size) -> bytes:
        raw_name = name.encode("utf-16-le") + b"\x00\x00"
        buffer = bytearray(128)
        buffer[0 : len(raw_name)] = raw_name
        struct.pack_into("<H", buffer, 64, len(raw_name))
        buffer[66] = etype
        buffer[67] = 1
        struct.pack_into("<III", buffer, 68, left, right, child)
        struct.pack_into("<I", buffer, 116, start)
        struct.pack_into("<Q", buffer, 120, size)
        return bytes(buffer)

    directory = bytearray()
    top = children.get(ROOT_INDEX, [])
    root_child = top[0] if top else FREESECT
    root_start = ministream_start if mini_data else ENDOFCHAIN
    directory += dir_entry(
        "Root Entry", 5, FREESECT, FREESECT, root_child, root_start, len(mini_data)
    )

    for index, entry in enumerate(entries):
        dir_index = index + 1
        kids = children.get(dir_index, [])
        child_ptr = kids[0] if kids else FREESECT
        siblings = children.get(entry["parent"], [])
        position = siblings.index(dir_index)
        right = siblings[position + 1] if position + 1 < len(siblings) else FREESECT
        if entry["type"] == 1:
            start, size = ENDOFCHAIN, 0
        elif len(entry["data"]) >= MINI_CUTOFF:
            big_index = big.index(entry)
            start, size = big_starts[big_index], len(entry["data"])
        else:
            start, size = entry["mini_start"], len(entry["data"])
        directory += dir_entry(
            entry["name"], entry["type"], FREESECT, right, child_ptr, start, size
        )

    directory = bytes(directory).ljust(directory_sectors * SECTOR_SIZE, b"\x00")

    header = bytearray(512)
    header[0:8] = OLE_MAGIC
    struct.pack_into("<H", header, 24, 0x003E)
    struct.pack_into("<H", header, 26, 0x0003)
    struct.pack_into("<H", header, 28, 0xFFFE)
    struct.pack_into("<H", header, 30, 0x0009)
    struct.pack_into("<H", header, 32, 0x0006)
    struct.pack_into("<I", header, 40, 0)
    struct.pack_into("<I", header, 44, fat_sectors)
    struct.pack_into("<I", header, 48, directory_start)
    struct.pack_into("<I", header, 56, MINI_CUTOFF)
    struct.pack_into("<I", header, 60, minifat_start if mini_fat else ENDOFCHAIN)
    struct.pack_into("<I", header, 64, minifat_sectors if mini_fat else 0)
    struct.pack_into("<I", header, 68, ENDOFCHAIN)
    struct.pack_into("<I", header, 72, 0)
    for index in range(109):
        struct.pack_into("<I", header, 76 + 4 * index, index if index < fat_sectors else FREESECT)

    out = bytes(header)
    out += b"".join(struct.pack("<I", value) for value in fat)
    out += directory
    if mini_fat:
        out += b"".join(struct.pack("<I", value) for value in mini_fat)
        padding = minifat_sectors * SECTOR_SIZE - len(mini_fat) * 4
        out += b"\xff" * padding
    out += bytes(mini_data).ljust(ministream_sectors * SECTOR_SIZE, b"\x00")
    for entry, _start, count in zip(big, big_starts, big_counts, strict=False):
        out += entry["data"].ljust(count * SECTOR_SIZE, b"\x00")
    return out
