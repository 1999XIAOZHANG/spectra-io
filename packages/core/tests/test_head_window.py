"""Tests for the configurable detection window."""

from __future__ import annotations

from spectra_io.sniff import (
    DEFAULT_HEAD_BYTES,
    HEAD_BYTES,
    HEAD_BYTES_ENV,
    MAX_HEAD_BYTES,
    head_bytes,
    read_head,
)


def test_the_default_window_is_64_kib():
    assert DEFAULT_HEAD_BYTES == 64 * 1024
    # The old name stays valid for plugins and tests that import it.
    assert HEAD_BYTES == DEFAULT_HEAD_BYTES
    assert head_bytes() == DEFAULT_HEAD_BYTES


def test_the_window_is_overridable_from_the_environment(monkeypatch):
    monkeypatch.setenv(HEAD_BYTES_ENV, "4096")

    assert head_bytes() == 4096


def test_a_malformed_override_falls_back_instead_of_breaking_reads(monkeypatch):
    monkeypatch.setenv(HEAD_BYTES_ENV, "not-a-number")
    assert head_bytes() == DEFAULT_HEAD_BYTES

    monkeypatch.setenv(HEAD_BYTES_ENV, "0")
    assert head_bytes() == DEFAULT_HEAD_BYTES

    monkeypatch.setenv(HEAD_BYTES_ENV, "  ")
    assert head_bytes() == DEFAULT_HEAD_BYTES


def test_an_override_is_capped(monkeypatch):
    monkeypatch.setenv(HEAD_BYTES_ENV, str(MAX_HEAD_BYTES * 4))

    assert head_bytes() == MAX_HEAD_BYTES


def test_read_head_reads_only_the_window(tmp_path):
    path = tmp_path / "large.bin"
    path.write_bytes(b"\x00" * (DEFAULT_HEAD_BYTES + 1024))

    with open(path, "rb") as fh:
        head = read_head(fh)

    assert len(head) == DEFAULT_HEAD_BYTES


def test_read_head_returns_the_whole_small_file(tmp_path):
    path = tmp_path / "small.bin"
    path.write_bytes(b"abc")

    with open(path, "rb") as fh:
        assert read_head(fh) == b"abc"
