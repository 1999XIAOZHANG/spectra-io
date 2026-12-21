"""Agilent UV-Probe kinetic plugin for spectra-io.

``.kin`` carries no vendor marker: its storage path, stream names and mode codes
are identical to the Shimadzu UVProbe OLE2 layout read by ``shimadzu-native``.
The vendor lineage is therefore undecided (see docs/formats/agilent/uvprobe.md);
the plugin key keeps its historical name, and detection stays extension +
container because no content probe can tell the two apart.
"""

from __future__ import annotations

from spectra_io import OLE2, PRIORITY_CONTAINER, FormatPlugin

from .constants import X_UNIT
from .reader import read_uvprobe

plugin = FormatPlugin(
    name="agilent-uvprobe",
    vendor="Agilent",
    extensions=(".kin",),
    magic=(),
    container=OLE2,
    reader=read_uvprobe,
    writer=None,
    description="Agilent UV-Probe kinetic measurements (.kin, OLE2 container)",
    priority=PRIORITY_CONTAINER,
    experimental=True,
)

__all__ = ["X_UNIT", "plugin", "read_uvprobe"]
