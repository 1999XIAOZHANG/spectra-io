"""The canonical data model.

Every format plugin returns a Dataset. This module is the whole contract; see
docs/architecture/data-model.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .errors import FormatError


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


@dataclass
class Dataset:
    """The single object every plugin returns.

    x: the primary axis (wavenumber, wavelength, ppm, ...).
    y: (n_points,) for a single spectrum, (n_points, n_series) for many.
    z: optional secondary axis describing the series dimension (time, detector).
    """

    x: Axis
    y: np.ndarray
    z: Axis | None = None
    metadata: Metadata = field(default_factory=Metadata)
    provenance: Provenance | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.x, Axis):
            self.x = Axis(self.x)
        if self.z is not None and not isinstance(self.z, Axis):
            self.z = Axis(self.z)
        y = np.asarray(self.y, dtype=np.float64)
        if y.ndim not in (1, 2):
            raise FormatError(f"y must be 1-D or 2-D, got shape {y.shape}")
        if y.shape[0] != self.x.size:
            raise FormatError(f"y has {y.shape[0]} rows but x has {self.x.size} points")
        self.y = y

    @property
    def n_points(self) -> int:
        return int(self.x.size)

    @property
    def n_series(self) -> int:
        return 1 if self.y.ndim == 1 else int(self.y.shape[1])

    def series(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        """Return (x, y) for one series; a 1-D dataset has exactly one."""
        if self.y.ndim == 1:
            if index not in (0, -1):
                raise IndexError(f"dataset has 1 series, index {index} requested")
            return self.x.values, self.y
        return self.x.values, self.y[:, index]

    def iter_series(self):
        """Iterate over (x, y) pairs."""
        for i in range(self.n_series):
            yield self.series(i)

    def to_2d(self) -> np.ndarray:
        """Return y with shape (n_points, n_series)."""
        if self.y.ndim == 1:
            return self.y[:, None]
        return self.y

    def with_provenance(self, provenance: Provenance) -> Dataset:
        """Return a copy carrying the given provenance."""
        return Dataset(
            x=self.x,
            y=self.y,
            z=self.z,
            metadata=self.metadata,
            provenance=provenance,
        )

    def to_table(self) -> dict[str, np.ndarray]:
        """The dataset as a mapping of column name to values."""
        table: dict[str, np.ndarray] = {"x": self.x.values}
        if self.y.ndim == 1:
            table["y0"] = self.y
        else:
            for index in range(self.y.shape[1]):
                table[f"y{index}"] = self.y[:, index]
        return table

    def to_dataframe(self):
        """The dataset as a pandas DataFrame (pandas is optional)."""
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover - pandas is optional
            raise ImportError(
                "to_dataframe needs pandas; install it with `pip install pandas`"
            ) from exc
        return pd.DataFrame(self.to_table())

    def select(self, index: int) -> Dataset:
        """One series of the dataset, as a new single spectrum dataset."""
        x, y = self.series(index)
        return Dataset(
            x=self.x,
            y=y,
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
        )

    def mean(self) -> Dataset:
        """The mean of all series, as a new single spectrum dataset."""
        mean = self.to_2d().mean(axis=1)
        return Dataset(
            x=self.x,
            y=mean,
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
        )

    def normalized(self) -> Dataset:
        """A copy whose series are scaled to a maximum of one."""
        values = self.to_2d().astype(np.float64)
        peak = np.max(np.abs(values)) if values.size else 0.0
        if peak:
            values = values / peak
        if values.shape[1] == 1:
            values = values[:, 0]
        return Dataset(
            x=self.x,
            y=values,
            metadata=Metadata(self.metadata),
            provenance=self.provenance,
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
