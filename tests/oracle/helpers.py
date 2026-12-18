"""Helpers shared by the oracle tests."""

from __future__ import annotations

import numpy as np


def assert_close(label: str, actual: object, expected: object, *, atol: float = 1e-12) -> None:
    """Assert that a reader output and an oracle value agree numerically."""
    left = np.asarray(actual, dtype=np.float64)
    right = np.asarray(expected, dtype=np.float64)
    assert left.shape == right.shape, f"{label}: shape {left.shape} != oracle {right.shape}"
    assert np.allclose(left, right, rtol=0.0, atol=atol), f"{label}: values differ from oracle"
