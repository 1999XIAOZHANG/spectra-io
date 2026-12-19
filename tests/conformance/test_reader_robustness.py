"""Damaged input must never escape as a non-``SpectraIOError`` exception.

Every reader is fed the same deterministic battery of truncated and mutated
copies of its own synthetic fixture. The contract is narrow on purpose: a
reader may reject the bytes, but it has to reject them through the exception
hierarchy of the library, so a caller can write ``except SpectraIOError`` and
the CLI never prints a traceback.

The plugin list below is the set that leaked a foreign exception type before
this suite existed (``BadZipFile``, ``RuntimeError`` from h5py, ``ValueError``,
``IndexError``). Keeping it explicit documents why each format is covered.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest
from fixtures_gen import GENERATORS, generate
from spectra_io import MissingDependencyError, SpectraIOError, default_registry, read_dataset
from spectra_io_cli.main import main

#: Format keys that used to leak a foreign exception on damaged input.
DAMAGED_INPUT_FORMATS = (
    "allotrope-adf",
    "bruker-brml",
    "bruker-opus",
    "hdf5",
    "nexus",
    "ocean-optics-procspec",
    "raman-open-database",
    "scio",
)

#: Deterministic seed: the same bytes are mutated on every run and every host.
MUTATION_SEED = 20261219

#: How many byte-flip variants are appended to the truncation cases.
MUTATION_CASES = 6


def _truncate(raw: bytes) -> list[bytes]:
    return [b"", raw[:1], raw[:8], raw[:64], raw[: len(raw) // 2]]


def _mutate(raw: bytes) -> list[bytes]:
    rng = random.Random(MUTATION_SEED)
    cases: list[bytes] = []
    flips = max(1, len(raw) // 200)
    for _ in range(MUTATION_CASES):
        data = bytearray(raw)
        for _ in range(flips):
            data[rng.randrange(len(data))] = rng.randrange(256)
        cases.append(bytes(data))
    return cases


def _damaged_inputs(format_key: str, tmp_path: Path) -> list[tuple[str, bytes]]:
    plugin = default_registry().get(format_key)
    source = tmp_path / ("sample" + plugin.extensions[0])
    try:
        generate(format_key, source)
    except MissingDependencyError as exc:
        pytest.skip(str(exc))
    raw = source.read_bytes()
    cases = _truncate(raw) + _mutate(raw)
    return [(f"case{index}", payload) for index, payload in enumerate(cases)]


@pytest.mark.parametrize("format_key", DAMAGED_INPUT_FORMATS)
def test_damaged_input_raises_only_spectra_io_errors(format_key, tmp_path):
    plugin = default_registry().get(format_key)
    leaks: list[str] = []
    for name, payload in _damaged_inputs(format_key, tmp_path):
        path = tmp_path / (name + plugin.extensions[0])
        path.write_bytes(payload)
        try:
            read_dataset(path, format=format_key)
        except SpectraIOError:
            continue
        except Exception as exc:  # noqa: BLE001 - the assertion is the type contract
            leaks.append(f"{name}: {type(exc).__name__}: {exc}")

    assert not leaks, f"{format_key} leaked a non-SpectraIOError exception: " + "; ".join(leaks)


@pytest.mark.parametrize("format_key", DAMAGED_INPUT_FORMATS)
def test_the_cli_reports_damaged_input_without_a_traceback(format_key, tmp_path, capsys):
    plugin = default_registry().get(format_key)
    cases = _damaged_inputs(format_key, tmp_path)
    broken = tmp_path / ("broken" + plugin.extensions[0])
    broken.write_bytes(_first_rejected_case(format_key, broken, cases))

    code = main(["info", str(broken), "--format", format_key])

    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
    assert captured.err.startswith("error: ")


def _first_rejected_case(format_key: str, path: Path, cases: list[tuple[str, bytes]]) -> bytes:
    """The first damaged payload the reader rejects through SpectraIOError."""
    for _name, payload in cases:
        path.write_bytes(payload)
        try:
            read_dataset(path, format=format_key)
        except SpectraIOError:
            return payload
    pytest.skip(f"{format_key} accepted every damaged case; nothing to report")


def test_every_mutation_suite_format_still_has_a_fixture_generator():
    """The suite skips nothing silently: each key must be generatable."""
    missing = [key for key in DAMAGED_INPUT_FORMATS if key not in GENERATORS]
    assert not missing, "no fixture generator for: " + ", ".join(missing)
