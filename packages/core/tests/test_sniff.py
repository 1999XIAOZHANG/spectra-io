"""Tests for format sniffing."""

from __future__ import annotations

from spectra_io import FormatPlugin
from spectra_io.sniff import sniff


def plugin(name, extensions=(), magic=(), priority=100) -> FormatPlugin:
    return FormatPlugin(
        name=name, vendor="Demo", extensions=extensions, magic=magic, priority=priority
    )


def test_magic_wins_over_extension():
    a = plugin("a", extensions=(".x",), magic=(b"AAA",))
    b = plugin("b", extensions=(".x",))
    assert sniff(b"AAA123", ".x", [a, b]).name == "a"


def test_longer_magic_wins():
    a = plugin("a", magic=(b"AA",))
    b = plugin("b", magic=(b"AABB",))
    assert sniff(b"AABBCC", "", [a, b]).name == "b"


def test_no_match_returns_none():
    a = plugin("a", extensions=(".x",), magic=(b"AAA",))
    assert sniff(b"zzz", ".y", [a]) is None


def test_priority_breaks_ties():
    a = plugin("a", extensions=(".x",), priority=10)
    b = plugin("b", extensions=(".x",), priority=50)
    assert sniff(b"zzz", ".x", [a, b]).name == "a"
