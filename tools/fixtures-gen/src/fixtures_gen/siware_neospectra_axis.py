"""Deterministic axis-first Si-Ware NeoSpectra fixture."""

from __future__ import annotations

from pathlib import Path

from .siware_neospectra import build_neospectra_axis


def generate_siware_neospectra_axis(path: Path | str) -> None:
    """Write the axis-first NeoSpectra export used by the routing test."""
    Path(path).write_text(build_neospectra_axis(), encoding="utf-8", newline="\n")
