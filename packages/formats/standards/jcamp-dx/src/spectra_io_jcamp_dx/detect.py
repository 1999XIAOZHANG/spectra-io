"""Content detection for JCAMP-DX.

A JCAMP-DX file announces itself with labelled records, so the detector reads the
first lines instead of trusting the extension: renamed exports and files written
by tools that do not use ``.jdx`` still reach this plugin.
"""

from __future__ import annotations

import re

from .constants import DETECT_LABELS, DETECT_LINES

#: A record label right after ``##``. The label must follow the hashes without a
#: blank, as the standard writes it (``##TITLE=``); a Markdown or reStructuredText
#: heading (``## TITLE``) is not a JCAMP-DX record. Blanks before the equals sign
#: are tolerated, and the label is matched case insensitively.
_RECORD = re.compile(
    rb"##(?:" + b"|".join(label.encode() for label in DETECT_LABELS) + rb")[ \t]*=",
    re.IGNORECASE,
)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head window holds a JCAMP-DX record."""
    for line in head.splitlines()[:DETECT_LINES]:
        stripped = line.strip()
        if stripped and _RECORD.match(stripped):
            return True
    return False
