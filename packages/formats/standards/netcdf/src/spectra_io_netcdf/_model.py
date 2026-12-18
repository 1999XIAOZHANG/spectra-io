"""A container-neutral view of a NetCDF file.

Both the classic parser and the HDF5/NetCDF-4 reader produce this structure, so
axis selection and Dataset construction live in one place.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class VariableData:
    """One variable: values plus the names of its dimensions."""

    name: str
    values: np.ndarray
    dims: tuple[str, ...] = ()
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NetCDFData:
    """Everything a reader needs to build a Dataset."""

    container: str
    version: str
    variables: tuple[VariableData, ...]
    dimension_axes: dict[str, np.ndarray] = field(default_factory=dict)
    dimension_units: dict[str, str | None] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)
    numrecs: int | None = None
    #: Dimensions that carry a real coordinate (a classic coordinate variable
    #: or a NetCDF-4 dimension scale) instead of a synthesised index.
    coordinate_dimensions: frozenset[str] = frozenset()
