"""Format detection must work on content, not on the file name."""

from __future__ import annotations

import pytest
from fixtures_gen import generate
from fixtures_gen.agilent_uvprobe import build_kin
from fixtures_gen.bruker_opus import build_opus
from fixtures_gen.horiba_labspec import build_labspec
from fixtures_gen.jasco_jws import build_jws
from fixtures_gen.thermo_grams import build_spc
from fixtures_gen.thermo_omnic import build_spg, build_srs
from fixtures_gen.usgs_aref import build_aref
from spectra_io import Registry, UnknownFormatError, read_dataset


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


#: Formats whose files are ZIP archives: byte 1 of ``PK\x03\x04`` is ``K``, the
#: little-endian SPC version byte.
ZIP_FORMAT_KEYS = ("bruker-brml", "excel", "ocean-optics-procspec", "rigaku-rasx")


@pytest.mark.parametrize("format_key", ZIP_FORMAT_KEYS)
def test_a_zip_container_is_never_claimed_by_the_spc_version_byte(format_key, tmp_path):
    from spectra_io import MissingDependencyError, default_registry
    from spectra_io_thermo_grams import plugin as grams_plugin

    plugin = default_registry().get(format_key)
    path = tmp_path / ("sample" + plugin.extensions[0])
    try:
        generate(format_key, path)
    except MissingDependencyError as exc:
        pytest.skip(str(exc))
    head = path.read_bytes()[:4096]
    assert head[:4] == b"PK\x03\x04"

    assert not grams_plugin.matches_magic(head)
    assert not grams_plugin.detector(head, path.suffix.lower())

    registry = Registry([grams_plugin, plugin])
    assert registry.detect(path).name == format_key


def test_agilent_kin_is_not_claimed_by_jasco(tmp_path):
    """JASCO and Agilent both live in OLE2; only the extension separates them."""
    from spectra_io_agilent_uvprobe import plugin as agilent_plugin
    from spectra_io_jasco_jws import plugin as jasco_plugin

    registry = Registry([jasco_plugin, agilent_plugin])
    path = tmp_path / "kinetic.kin"
    path.write_bytes(build_kin(n_datasets=1, n_points=32))

    assert registry.detect(path).name == "agilent-uvprobe"
    dataset = read_dataset(path, registry=registry)
    assert dataset.n_points == 32
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == "agilent-uvprobe"


def test_jasco_jws_is_still_detected(tmp_path):
    from spectra_io_agilent_uvprobe import plugin as agilent_plugin
    from spectra_io_jasco_jws import plugin as jasco_plugin

    registry = Registry([jasco_plugin, agilent_plugin])
    path = tmp_path / "measurement.jws"
    path.write_bytes(build_jws(points=64))

    assert registry.detect(path).name == "jasco-jws"


def test_ole2_container_alone_does_not_claim_jasco(tmp_path):
    """The OLE2 signature is a container probe, not a JASCO format magic."""
    from spectra_io_jasco_jws import plugin as jasco_plugin

    registry = Registry([jasco_plugin])
    path = tmp_path / "mystery.bin"
    path.write_bytes(build_kin(n_datasets=1, n_points=16))

    with pytest.raises(UnknownFormatError):
        registry.detect(path)


def test_vendor_detector_beats_a_weak_text_detector(tmp_path):
    """A common "Wave" header must not let the Avantes reader steal Horiba."""
    from spectra_io_avantes_ascii import plugin as avantes_plugin
    from spectra_io_horiba_labspec import plugin as horiba_plugin

    registry = Registry([avantes_plugin, horiba_plugin])
    path = tmp_path / "labspectrum.txt"
    path.write_text("Wave;Intensity\n" + build_labspec(n_points=16), encoding="utf-8")

    assert registry.detect(path).name == "horiba-labspec"


def test_usgs_aref_beats_a_weak_text_detector(tmp_path):
    from spectra_io_avantes_ascii import plugin as avantes_plugin
    from spectra_io_usgs_aref import plugin as usgs_plugin

    registry = Registry([avantes_plugin, usgs_plugin])
    path = tmp_path / "reflectance.txt"
    path.write_text("Wave;Intensity\n" + build_aref(n_points=16), encoding="utf-8")

    assert registry.detect(path).name == "usgs-aref"


@pytest.mark.parametrize(
    ("suffix", "build", "series"),
    [
        (".spg", build_spg, 2),
        (".srs", build_srs, 2),
    ],
    ids=["spg", "srs"],
)
def test_omnic_group_and_series_are_registered(tmp_path, suffix, build, series):
    from spectra_io_thermo_omnic import plugin as omnic_plugin

    registry = Registry([omnic_plugin])
    path = tmp_path / ("sample" + suffix)
    path.write_bytes(build(n_spectra=2, n_points=16))

    assert registry.detect(path).name == "thermo-omnic"
    dataset = read_dataset(path, registry=registry)
    assert dataset.n_series == series
