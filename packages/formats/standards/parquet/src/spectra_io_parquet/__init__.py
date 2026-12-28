"""Parquet plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, PARQUET_MAGIC
from .reader import read_parquet


def _detect(head: bytes, suffix: str) -> bool:
    """Claim a Parquet file by its leading magic and a Parquet suffix.

    The magic on its own is already strong evidence, so it stays in ``magic``.
    This detector adds the same content evidence for the usual suffixes, which
    keeps the generic text-table detector from outranking a real container.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    return head.startswith(PARQUET_MAGIC)


plugin = FormatPlugin(
    name="parquet",
    vendor="Apache",
    extensions=EXTENSIONS,
    magic=(PARQUET_MAGIC,),
    detector=_detect,
    reader=read_parquet,
    description="Parquet tables with an axis column and numeric spectra columns (pyarrow extra)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["plugin", "read_parquet"]
