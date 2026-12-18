"""Format detection must work on content, not on the file name."""

from __future__ import annotations

from fixtures_gen.bruker_opus import build_opus
from fixtures_gen.thermo_grams import build_spc


def test_opus_is_detected_by_its_magic(tmp_path):
    from spectra_io import Registry
    from spectra_io_bruker_opus import plugin as opus_plugin

    registry = Registry([opus_plugin])
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_opus(n_points=8))
    assert registry.detect(path).name == "bruker-opus"


def test_spc_is_detected_by_its_version_byte(tmp_path):
    from spectra_io import Registry
    from spectra_io_thermo_grams import plugin as grams_plugin

    registry = Registry([grams_plugin])
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_spc(n_points=8))
    assert registry.detect(path).name == "thermo-grams"


def test_opus_magic_does_not_claim_an_spc_file(tmp_path):
    from spectra_io import Registry
    from spectra_io_bruker_opus import plugin as opus_plugin
    from spectra_io_thermo_grams import plugin as grams_plugin

    registry = Registry([opus_plugin, grams_plugin])
    path = tmp_path / "sample.spc"
    path.write_bytes(build_spc(n_points=8))
    assert registry.detect(path).name == "thermo-grams"
