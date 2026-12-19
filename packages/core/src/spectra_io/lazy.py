"""Read-only memory-mapped views for large binary payloads.

This module is the core half of the lazy-loading design described in
``docs/architecture/lazy-loading.md``. It can describe and open an ndarray view
over one region of a file without copying, and the data model knows how to keep
such a view lazy (see :attr:`~spectra_io.Signal.is_lazy` and
:meth:`~spectra_io.Dataset.load`).

It deliberately knows no vendor format. A plugin that owns a raw payload layout
(ENVI BSQ/BIL/BIP, an ERDAS LAN image, a flat HDF5 dataset) can build a
:class:`MemmapSpec` from its own constants and hand the view to a ``Signal``.

Nothing here is used by :func:`spectra_io.read_dataset` yet: the reader path is
unchanged, so a caller who does not ask for a view never gets one. That keeps
the "read returns a complete Dataset" contract intact.

Constraints:

* numpy only, no new runtime dependency;
* read-only, because a Dataset is data, not a writable store;
* the file size is validated up front, so a truncated payload fails at open
  time instead of raising ``SIGBUS`` on first access.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .errors import FormatError


@dataclass(frozen=True)
class MemmapSpec:
    """A typed window into a file: everything needed to reopen the view.

    ``shape`` and ``dtype`` describe the array; ``offset`` is the byte position
    of its first element; ``order`` is ``"C"`` (default) or ``"F"``. The values
    are exactly those an on-disk payload declares, so the spec can be logged,
    compared and rebuilt after the array has been dropped.
    """

    path: Path
    dtype: str
    shape: tuple[int, ...]
    offset: int = 0
    order: str = "C"

    def __post_init__(self) -> None:
        shape = tuple(int(size) for size in self.shape)
        if not shape or any(size <= 0 for size in shape):
            raise FormatError(f"memmap shape must be positive, got {shape!r}")
        offset = int(self.offset)
        if offset < 0:
            raise FormatError(f"memmap offset must not be negative, got {offset}")
        order = str(self.order).upper()
        if order not in ("C", "F"):
            raise FormatError(f"memmap order must be 'C' or 'F', got {self.order!r}")
        try:
            dtype = np.dtype(self.dtype).name
        except TypeError as exc:
            raise FormatError(f"unsupported memmap dtype {self.dtype!r}: {exc}") from exc
        object.__setattr__(self, "path", Path(self.path))
        object.__setattr__(self, "dtype", dtype)
        object.__setattr__(self, "shape", shape)
        object.__setattr__(self, "offset", offset)
        object.__setattr__(self, "order", order)

    @property
    def nbytes(self) -> int:
        """Bytes the view covers."""
        itemsize = np.dtype(self.dtype).itemsize
        return math.prod(self.shape) * itemsize

    def open(self) -> np.memmap:
        """Open the view read-only, after checking it fits the file."""
        try:
            size = self.path.stat().st_size
        except OSError as exc:
            raise FormatError(f"cannot stat {self.path.name}: {exc}") from exc
        needed = self.offset + self.nbytes
        if size < needed:
            raise FormatError(f"{self.path.name} holds {size} bytes but the view needs {needed}")
        return np.memmap(
            self.path,
            dtype=self.dtype,
            mode="r",
            offset=self.offset,
            shape=self.shape,
            order=self.order,
        )


def open_memmap(
    path: Path | str,
    *,
    dtype: str,
    shape: tuple[int, ...],
    offset: int = 0,
    order: str = "C",
) -> np.memmap:
    """Open a read-only array view over one region of ``path``."""
    return MemmapSpec(path=path, dtype=dtype, shape=shape, offset=offset, order=order).open()


def is_lazy(values: object) -> bool:
    """True when the array is backed by a memory map instead of loaded data."""
    return isinstance(values, np.memmap)


def materialize(values: np.ndarray) -> np.ndarray:
    """Copy a (possibly mapped) array into plain in-memory storage."""
    return np.array(values, dtype=np.float64, copy=True)


__all__ = ["MemmapSpec", "is_lazy", "materialize", "open_memmap"]
