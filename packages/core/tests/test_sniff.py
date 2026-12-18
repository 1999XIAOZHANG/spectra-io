"""Tests for format sniffing."""

from __future__ import annotations

import pytest
from spectra_io import AmbiguousFormatError, FormatPlugin
from spectra_io.probe import OLE2, OLE2_SIGNATURE
from spectra_io.sniff import sniff


def plugin(
    name,
    extensions=(),
    magic=(),
    priority=100,
    *,
    container=None,
    detector=None,
) -> FormatPlugin:
    return FormatPlugin(
        name=name,
        vendor="Demo",
        extensions=extensions,
        magic=magic,
        priority=priority,
        container=container,
        detector=detector,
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


def test_a_container_alone_does_not_claim_a_format():
    a = plugin("a", extensions=(".jws",), container=OLE2)
    assert sniff(OLE2_SIGNATURE + b"payload", ".bin", [a]) is None


def test_a_container_with_the_right_extension_claims_the_format():
    a = plugin("a", extensions=(".jws",), container=OLE2)
    assert sniff(OLE2_SIGNATURE + b"payload", ".jws", [a]).name == "a"


def test_a_container_mismatch_disqualifies_even_with_the_right_extension():
    a = plugin("a", extensions=(".jws",), container=OLE2)
    assert sniff(b"plain text", ".jws", [a]) is None


def test_a_detector_only_runs_for_the_declared_container():
    calls = []

    def detector(head, suffix):
        calls.append(suffix)
        return True

    a = plugin("a", extensions=(".jws",), container=OLE2, detector=detector)
    assert sniff(b"plain text", ".jws", [a]) is None
    assert calls == []


def test_equal_content_evidence_and_priority_is_ambiguous():
    a = plugin("a", magic=(b"MARK",), priority=10)
    b = plugin("b", magic=(b"MARK",), priority=10)
    with pytest.raises(AmbiguousFormatError) as info:
        sniff(b"MARKpayload", "", [a, b])
    assert info.value.candidates == ("a", "b")


def test_extension_only_ties_fall_back_to_priority():
    a = plugin("a", extensions=(".x",), priority=10)
    b = plugin("b", extensions=(".x",), priority=50)
    assert sniff(b"zzz", ".x", [a, b]).name == "a"
