"""The canonical data model.

Every format plugin returns a Dataset. A Dataset holds one or more Signals; a
Signal is an n-dimensional array with named dimensions, coordinates and a role.
The old ``Dataset(x=..., y=..., z=...)`` form is still supported and becomes a
single ``sample`` signal, so existing plugins keep working unchanged.

Time-domain NMR/EPR data uses the ``fid`` role (``ROLE_FID``) with an axis in
seconds; a processed frequency-domain spectrum stays ``sample`` with a ``ppm``
or ``Hz`` axis. ``ROLE_TIME_DOMAIN`` is the broader umbrella role for other
time-domain signals (for example a transient or a kinetic trace).

See docs/architecture/data-model.md for the full contract.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .errors import FormatError
from .lazy import is_lazy, materialize

#: Role of a measurement signal. Roles are intentionally open strings so a
#: vendor plugin can add a more precise one, but these cover the common cases.
ROLE_SAMPLE = "sample"
ROLE_BACKGROUND = "background"
ROLE_INTERFEROGRAM = "interferogram"
ROLE_REFERENCE = "reference"
ROLE_UNKNOWN = "unknown"
#: A raw free-induction decay (NMR/EPR). Its axis is time in seconds.
ROLE_FID = "fid"
#: Any time-domain signal that is not specifically a free-induction decay.
ROLE_TIME_DOMAIN = "time_domain"

ROLES = (
    ROLE_SAMPLE,
    ROLE_BACKGROUND,
    ROLE_INTERFEROGRAM,
    ROLE_REFERENCE,
    ROLE_UNKNOWN,
    ROLE_FID,
    ROLE_TIME_DOMAIN,
)

#: The default name of a signal's independent-variable dimension.
DEFAULT_AXIS_DIM = "x"


@dataclass(frozen=True, eq=False)
class Axis:
    """A measurement axis: values plus optional unit and label."""

    values: np.ndarray
    unit: str | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        values = np.asarray(self.values, dtype=np.float64).ravel()
        object.__setattr__(self, "values", values)

    @property
    def size(self) -> int:
        return int(self.values.size)

    def is_increasing(self) -> bool:
        """True when the axis is strictly ascending."""
        if self.values.size < 2:
            return True
        return bool(np.all(np.diff(self.values) > 0))


class Metadata(dict):
    """A flat, string-keyed metadata store with dotted lookup."""

    def get_path(self, path: str, default: Any = None) -> Any:
        """Look up a nested value with a dotted path, e.g. acq.instrument.model."""
        node: Any = self
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return default
            node = node[part]
        return node

    def set_path(self, path: str, value: Any) -> None:
        """Set a nested value, creating intermediate dicts as needed."""
        parts = path.split(".")
        node: dict[str, Any] = self
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value


@dataclass(frozen=True)
class Provenance:
    """Where the data came from and how much we trust the reading."""

    format_name: str
    producer: str | None = None
    source_path: str | None = None
    spec_revision: str | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, eq=False)
class Signal:
    """One measured signal with named dimensions and coordinates.

    values: the data array. Its axes follow ``dims`` exactly. A native float64
        ``numpy.memmap`` is kept as a lazy view instead of being copied, so a
        reader can hand over a large payload without loading it; use
        :meth:`load` to force the data into memory.
    dims: one name per axis, for example ``("x",)`` for a single spectrum,
        ``("x", "series")`` for several spectra, or
        ``("x", "y", "wavelength")`` for a hyperspectral cube.
    coords: one Axis per dimension, in the same order as ``dims``. The names
        must match exactly.
    axis_dim: the dimension that holds the independent variable (wavelength,
        wavenumber, OPD, ...). It defaults to ``"x"``. ``Dataset.x`` always
        returns this coordinate, even when the array is a cube.
    role: what the signal represents: ``sample``, ``background``,
        ``interferogram``, ``reference``, ``fid``, ``time_domain`` or a
        vendor-specific string. A ``fid`` signal is time domain (axis unit
        ``s``); a processed NMR/EPR spectrum stays ``sample`` (unit ``ppm`` or
        ``Hz``).
    name: optional label when a dataset holds several signals of one role.
    """

    values: np.ndarray
    dims: tuple[str, ...]
    coords: Mapping[str, Axis]
    role: str = ROLE_SAMPLE
    name: str | None = None
    axis_dim: str = DEFAULT_AXIS_DIM

    def __post_init__(self) -> None:
        values = self.values
        if not (is_lazy(values) and values.dtype == np.float64):
            # A float64 memory map is already what the model requires;
            # np.asarray would return a plain view and hide that it is mapped.
            values = np.asarray(values, dtype=np.float64)
        if values.ndim == 0:
            raise FormatError("signal values must have at least one dimension")

        dims = tuple(str(dim) for dim in self.dims)
        if len(dims) != values.ndim:
            raise FormatError(
                f"signal has {len(dims)} dimension names but values have {values.ndim} axes"
            )
        if len(set(dims)) != len(dims):
            raise FormatError(f"signal dimension names are not unique: {dims!r}")

        axis_dim = str(self.axis_dim)
        if axis_dim not in dims:
            raise FormatError(
                f"axis dimension {axis_dim!r} is not one of the signal dimensions {dims!r}"
            )

        coords: dict[str, Axis] = {}
        for name, coord in self.coords.items():
            key = str(name)
            if key not in dims:
                raise FormatError(f"coordinate {key!r} has no matching dimension in {dims!r}")
            coords[key] = coord if isinstance(coord, Axis) else Axis(coord)
        for index, name in enumerate(dims):
            coord = coords.get(name)
            if coord is None:
                raise FormatError(f"dimension {name!r} has no coordinate")
            if coord.size != values.shape[index]:
                raise FormatError(
                    f"coordinate {name!r} has {coord.size} values but the dimension "
                    f"has size {values.shape[index]}"
                )

        role = str(self.role).strip().lower()
        if not role:
            raise FormatError("signal role must not be empty")

        coords = {name: coords[name] for name in dims}
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "dims", dims)
        object.__setattr__(self, "coords", coords)
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "axis_dim", axis_dim)
        if self.name is not None:
            object.__setattr__(self, "name", str(self.name))

    @property
    def ndim(self) -> int:
        return int(self.values.ndim)

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(int(size) for size in self.values.shape)

    @property
    def axis_index(self) -> int:
        return self.dims.index(self.axis_dim)

    @property
    def x(self) -> Axis:
        """The independent-variable coordinate."""
        return self.coords[self.axis_dim]

    @property
    def n_points(self) -> int:
        return int(self.values.shape[self.axis_index])

    @property
    def n_series(self) -> int:
        """Number of spectra when all non-axis dimensions are flattened."""
        return int(
            math.prod(
                size for index, size in enumerate(self.values.shape) if index != self.axis_index
            )
        )

    def coord(self, name: str) -> Axis:
        """Return one coordinate by dimension name."""
        try:
            return self.coords[name]
        except KeyError as exc:
            raise KeyError(f"signal has no coordinate {name!r}") from exc

    @property
    def is_lazy(self) -> bool:
        """True when ``values`` is a memory-mapped view rather than loaded data."""
        return is_lazy(self.values)

    def load(self) -> Signal:
        """Return an in-memory signal, copying only when the values are mapped.

        An already-loaded signal is returned unchanged: copying here would
        double the memory of every ordinary read for no reason.
        """
        if not self.is_lazy:
            return self
        return Signal(
            values=materialize(self.values),
            dims=self.dims,
            coords=self.coords,
            role=self.role,
            name=self.name,
            axis_dim=self.axis_dim,
        )

    def to_2d(self) -> np.ndarray:
        """Return values as (n_points, n_series), moving the axis dimension first."""
        if self.values.ndim == 1:
            return self.values[:, None]
        moved = np.moveaxis(self.values, self.axis_index, 0)
        return moved.reshape(moved.shape[0], -1)

    def series(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        """Return (x, y) for one flattened series."""
        matrix = self.to_2d()
        n_series = matrix.shape[1]
        if index < -n_series or index >= n_series:
            raise IndexError(f"signal has {n_series} series, index {index} requested")
        return self.x.values, matrix[:, index]

    def iter_series(self) -> Iterable[tuple[np.ndarray, np.ndarray]]:
        """Iterate over (x, y) pairs."""
        for index in range(self.n_series):
            yield self.series(index)

    def select(self, index: int) -> Signal:
        """One series as a new one-dimensional signal with the same role."""
        x, y = self.series(index)
        return Signal(
            values=y,
            dims=(self.axis_dim,),
            coords={self.axis_dim: self.x},
            role=self.role,
            name=self.name,
            axis_dim=self.axis_dim,
        )

    def band(self, index: int) -> np.ndarray:
        """One band of a cube along the axis dimension, as a float64 array.

        For a hyperspectral cube with ``dims=("row", "col", "x")`` this returns
        the ``(row, col)`` image of band ``index``. When the values are a lazy
        view, only that slice is converted, not the whole cube.
        """
        slicer: list[slice | int] = [slice(None)] * self.ndim
        slicer[self.axis_index] = int(index)
        return np.asarray(self.values[tuple(slicer)], dtype=np.float64)

    def mean(self) -> Signal:
        """The mean of all series as a new one-dimensional signal."""
        return Signal(
            values=self.to_2d().mean(axis=1),
            dims=(self.axis_dim,),
            coords={self.axis_dim: self.x},
            role=self.role,
            name=self.name,
            axis_dim=self.axis_dim,
        )

    def normalized(self) -> Signal:
        """A copy scaled by the largest absolute value across the whole signal."""
        values = self.values.astype(np.float64, copy=True)
        peak = float(np.max(np.abs(values))) if values.size else 0.0
        if peak:
            values /= peak
        return Signal(
            values=values,
            dims=self.dims,
            coords=self.coords,
            role=self.role,
            name=self.name,
            axis_dim=self.axis_dim,
        )

    def to_table(self) -> dict[str, np.ndarray]:
        """The signal as a mapping of column name to values.

        The numeric columns are ``x`` plus ``y0``..``yn``. ``role`` is a
        constant text column, so a table still says which signal it came
        from (``sample``, ``background``, ``fid``, ...) once it leaves the
        dataset.
        """
        matrix = self.to_2d()
        table: dict[str, np.ndarray] = {"x": self.x.values}
        for index in range(matrix.shape[1]):
            table[f"y{index}"] = matrix[:, index]
        table["role"] = np.full(self.x.values.shape[0], self.role)
        return table

    def __repr__(self) -> str:
        return (
            f"Signal(role={self.role!r}, dims={self.dims!r}, "
            f"shape={self.shape!r}, name={self.name!r})"
        )


class Dataset:
    """The single object every plugin returns.

    A dataset is a collection of Signals plus dataset-wide metadata and
    provenance. The first signal (or the one selected with ``primary``) is the
    primary signal; ``x``, ``y``, ``z``, ``n_points`` and ``n_series`` are
    compatibility shortcuts for it.

    The legacy constructor ``Dataset(x=..., y=..., z=...)`` builds a single
    sample signal. Passing ``signals=`` builds a multi-signal dataset.
    """

    def __init__(
        self,
        x: Axis | Any | None = None,
        y: Any | None = None,
        z: Axis | Any | None = None,
        metadata: Mapping[str, Any] | Metadata | None = None,
        provenance: Provenance | None = None,
        *,
        signals: Sequence[Signal] | None = None,
        primary: int = 0,
        _z_explicit: bool | None = None,
    ) -> None:
        if signals is not None:
            if x is not None or y is not None or z is not None:
                raise TypeError("pass either x/y/z or signals=, not both")
            self.signals = tuple(signals)
            if not self.signals:
                raise FormatError("a Dataset needs at least one signal")
            for signal in self.signals:
                if not isinstance(signal, Signal):
                    raise TypeError(f"signals must be Signal instances, got {type(signal)!r}")
            self.primary_index = int(primary)
            if not 0 <= self.primary_index < len(self.signals):
                raise FormatError(
                    f"primary signal index {self.primary_index} is outside "
                    f"0..{len(self.signals) - 1}"
                )
            self.metadata = metadata if isinstance(metadata, Metadata) else Metadata(metadata or {})
            self.provenance = provenance
            if _z_explicit is None:
                _z_explicit = "series" in self.primary.dims
            self._z_explicit = bool(_z_explicit) and "series" in self.primary.dims
            return

        if x is None or y is None:
            raise TypeError("Dataset needs x and y, or signals=")

        x_axis = x if isinstance(x, Axis) else Axis(x)
        z_axis = z if z is None or isinstance(z, Axis) else Axis(z)
        values = np.asarray(y, dtype=np.float64)
        if values.ndim not in (1, 2):
            raise FormatError(
                f"y must be 1-D or 2-D, got shape {values.shape}; "
                "use signals= for a multidimensional signal"
            )
        if values.shape[0] != x_axis.size:
            raise FormatError(f"y has {values.shape[0]} rows but x has {x_axis.size} points")

        if values.ndim == 1:
            signal = Signal(
                values=values, dims=(DEFAULT_AXIS_DIM,), coords={DEFAULT_AXIS_DIM: x_axis}
            )
            z_explicit = False
        else:
            series_axis = (
                z_axis
                if z_axis is not None
                else Axis(np.arange(values.shape[1], dtype=np.float64), label="series")
            )
            signal = Signal(
                values=values,
                dims=(DEFAULT_AXIS_DIM, "series"),
                coords={DEFAULT_AXIS_DIM: x_axis, "series": series_axis},
            )
            z_explicit = z_axis is not None

        self.signals = (signal,)
        self.primary_index = 0
        self.metadata = metadata if isinstance(metadata, Metadata) else Metadata(metadata or {})
        self.provenance = provenance
        self._z_explicit = z_explicit

    @property
    def primary(self) -> Signal:
        """The signal exposed by the compatibility properties."""
        return self.signals[self.primary_index]

    @property
    def x(self) -> Axis:
        return self.primary.x

    @property
    def y(self) -> np.ndarray:
        """Compatibility view of the primary signal.

        One-dimensional and axis-first two-dimensional signals are returned as
        stored. Higher-dimensional signals are flattened to
        (n_points, n_series).
        """
        values = self.primary.values
        if values.ndim == 1:
            return values
        if values.ndim == 2 and self.primary.dims[0] == self.primary.axis_dim:
            return values
        return self.primary.to_2d()

    @property
    def z(self) -> Axis | None:
        """The explicit series coordinate, if the primary signal has one."""
        if not self._z_explicit or "series" not in self.primary.dims:
            return None
        return self.primary.coord("series")

    @property
    def n_points(self) -> int:
        return self.primary.n_points

    @property
    def n_series(self) -> int:
        return self.primary.n_series

    @property
    def roles(self) -> tuple[str, ...]:
        """Roles of all signals, in storage order."""
        return tuple(signal.role for signal in self.signals)

    @property
    def is_lazy(self) -> bool:
        """True when any signal is backed by a memory map."""
        return any(signal.is_lazy for signal in self.signals)

    def load(self) -> Dataset:
        """Return a dataset whose signals are all in memory.

        This is the explicit opt-out from laziness; :func:`spectra_io.read_dataset`
        already returns loaded data, so the method only matters for datasets a
        plugin or caller built from a memory map.
        """
        if not self.is_lazy:
            return self
        return Dataset(
            signals=tuple(signal.load() for signal in self.signals),
            primary=self.primary_index,
            metadata=self.metadata,
            provenance=self.provenance,
            _z_explicit=self._z_explicit,
        )

    @property
    def sample(self) -> Signal | None:
        return self._first_role(ROLE_SAMPLE)

    @property
    def background(self) -> Signal | None:
        return self._first_role(ROLE_BACKGROUND)

    @property
    def interferogram(self) -> Signal | None:
        return self._first_role(ROLE_INTERFEROGRAM)

    @property
    def reference(self) -> Signal | None:
        return self._first_role(ROLE_REFERENCE)

    @property
    def fid(self) -> Signal | None:
        """The first free-induction-decay signal, if any."""
        return self._first_role(ROLE_FID)

    @property
    def time_domain(self) -> Signal | None:
        """The first time-domain signal (``fid`` or ``time_domain``)."""
        signal = self._first_role(ROLE_FID)
        if signal is not None:
            return signal
        return self._first_role(ROLE_TIME_DOMAIN)

    def _first_role(self, role: str) -> Signal | None:
        for signal in self.signals:
            if signal.role == role:
                return signal
        return None

    def get_signal(self, *, name: str | None = None, role: str | None = None) -> Signal:
        """Find a signal by name and/or role; no selector returns the primary."""
        if name is None and role is None:
            return self.primary
        wanted_role = role.strip().lower() if role is not None else None
        matches = [
            signal
            for signal in self.signals
            if (name is None or signal.name == name)
            and (wanted_role is None or signal.role == wanted_role)
        ]
        if not matches:
            selectors = []
            if name is not None:
                selectors.append(f"name={name!r}")
            if role is not None:
                selectors.append(f"role={role!r}")
            raise KeyError(f"no signal matches {' and '.join(selectors)}")
        return matches[0]

    def series(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        """Return (x, y) for one series of the primary signal."""
        return self.primary.series(index)

    def iter_series(self) -> Iterable[tuple[np.ndarray, np.ndarray]]:
        """Iterate over (x, y) pairs of the primary signal."""
        return self.primary.iter_series()

    def to_2d(self) -> np.ndarray:
        """Return the primary signal as (n_points, n_series)."""
        return self.primary.to_2d()

    def with_provenance(self, provenance: Provenance) -> Dataset:
        """Return a copy carrying the given provenance."""
        return Dataset(
            signals=self.signals,
            primary=self.primary_index,
            metadata=self.metadata,
            provenance=provenance,
            _z_explicit=self._z_explicit,
        )

    def with_signal(self, signal: Signal, *, primary: bool = False) -> Dataset:
        """Return a copy with one more signal."""
        signals = self.signals + (signal,)
        index = len(signals) - 1 if primary else self.primary_index
        return Dataset(
            signals=signals,
            primary=index,
            metadata=self.metadata,
            provenance=self.provenance,
            _z_explicit=self._z_explicit,
        )

    def to_table(self, signal: Signal | str | int | None = None) -> dict[str, np.ndarray]:
        """The selected signal as a mapping of column name to values.

        One signal per table: ``x``, ``y0``..``yn``, plus a constant ``role``
        column naming the signal it came from.
        """
        return self._resolve_signal(signal).to_table()

    def to_dataframe(self, signal: Signal | str | int | None = None):
        """The selected signal as a pandas DataFrame (pandas is optional)."""
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover - pandas is optional
            raise ImportError(
                "to_dataframe needs pandas; install it with `pip install pandas`"
            ) from exc
        return pd.DataFrame(self.to_table(signal))

    def select(
        self,
        index: int = 0,
        *,
        role: str | None = None,
        signal: Signal | str | int | None = None,
    ) -> Dataset:
        """One series of a signal, as a new single-spectrum dataset.

        ``role`` selects the signal by role (for example ``role="fid"``) and is
        a convenience shorthand for ``select(0, signal="fid")``.
        """
        if role is not None:
            if signal is not None:
                raise TypeError("pass either role= or signal=, not both")
            target = self.get_signal(role=role)
        else:
            target = self._resolve_signal(signal)
        selected = target.select(index)
        return Dataset(
            signals=(selected,),
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
        )

    def mean(self, *, signal: Signal | str | int | None = None) -> Dataset:
        """The mean of all series of a signal, as a new single-spectrum dataset."""
        selected = self._resolve_signal(signal).mean()
        return Dataset(
            signals=(selected,),
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
        )

    def normalized(self) -> Dataset:
        """A copy whose signals are each scaled to a maximum absolute value of one."""
        return Dataset(
            signals=tuple(signal.normalized() for signal in self.signals),
            primary=self.primary_index,
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
            _z_explicit=self._z_explicit,
        )

    def _resolve_signal(self, signal: Signal | str | int | None) -> Signal:
        if signal is None:
            return self.primary
        if isinstance(signal, Signal):
            if signal not in self.signals:
                raise KeyError("the given signal does not belong to this dataset")
            return signal
        if isinstance(signal, int):
            return self.signals[signal]
        if isinstance(signal, str):
            for candidate in self.signals:
                if candidate.name == signal:
                    return candidate
            for candidate in self.signals:
                if candidate.role == signal.strip().lower():
                    return candidate
            raise KeyError(f"no signal matches {signal!r}")
        raise TypeError(f"signal selector must be Signal, str or int, got {type(signal)!r}")

    @classmethod
    def from_signal(
        cls,
        signal: Signal,
        *,
        metadata: Mapping[str, Any] | Metadata | None = None,
        provenance: Provenance | None = None,
    ) -> Dataset:
        """Build a dataset from one signal."""
        return cls(signals=(signal,), metadata=metadata, provenance=provenance)

    @classmethod
    def from_signals(
        cls,
        signals: Sequence[Signal],
        *,
        primary: int = 0,
        metadata: Mapping[str, Any] | Metadata | None = None,
        provenance: Provenance | None = None,
    ) -> Dataset:
        """Build a multi-signal dataset."""
        return cls(
            signals=signals,
            primary=primary,
            metadata=metadata,
            provenance=provenance,
        )

    @classmethod
    def from_arrays(
        cls,
        x,
        y,
        *,
        z=None,
        unit: str | None = None,
        label: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        provenance: Provenance | None = None,
    ) -> Dataset:
        """Build a dataset from raw arrays."""
        return cls(
            x=Axis(x, unit=unit, label=label),
            y=np.asarray(y, dtype=np.float64),
            z=None if z is None else Axis(z),
            metadata=Metadata(metadata or {}),
            provenance=provenance,
        )

    def __repr__(self) -> str:
        return (
            f"Dataset(signals={len(self.signals)}, primary={self.primary_index}, "
            f"n_points={self.n_points}, n_series={self.n_series}, roles={self.roles!r})"
        )
