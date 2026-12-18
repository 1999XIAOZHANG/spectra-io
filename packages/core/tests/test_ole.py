"""Tests for the OLE2 compound document reader that ships with the core."""

from __future__ import annotations

import struct

import pytest
from spectra_io import CompoundFile, FormatError


def _tree():
    return {
        "DataStorage0": {
            "DataSetGroup": {
                "DataSet0": {
                    "DataSpectrumStorage": {
                        "Data": {
                            "X Data.1": b"x" * 16,
                            "Y Data.1": b"y" * 32,
                        }
                    }
                }
            }
        }
    }


def test_reads_nested_streams_by_path():
    from fixtures_gen.cfb import write_cfb

    document = CompoundFile(write_cfb(_tree()))
    paths = document.stream_paths()

    assert "DataStorage0/DataSetGroup/DataSet0/DataSpectrumStorage/Data/X Data.1/" in paths
    assert (
        document.read_path("DataStorage0/DataSetGroup/DataSet0/DataSpectrumStorage/Data/Y Data.1")
        == b"y" * 32
    )


def test_reads_a_stream_by_its_leaf_name():
    from fixtures_gen.cfb import write_cfb

    document = CompoundFile(write_cfb(_tree()))
    assert document.read("Y Data.1") == b"y" * 32


def test_rejects_a_file_that_is_not_a_compound_document():
    with pytest.raises(FormatError):
        CompoundFile(b"not a compound document at all" * 40)


def test_streams_survive_a_round_trip():
    from fixtures_gen.cfb import write_cfb

    payload = struct.pack("<4d", 1.0, 2.0, 3.0, 4.0)
    tree = {"Root": {"Data": {"Values": payload}}}
    document = CompoundFile(write_cfb(tree))
    assert document.read_path("Root/Data/Values") == payload
