"""Conformance for the 1.5.0 Thermo OMNIC container audit.

The OMNIC family shares two signatures across four suffixes. Detection and
reading are driven by the bytes: a multi header ``Spectral Data File`` is a
group no matter what the file is called, and the series container is read for
both ``.srs`` and the newer ``.srsx``. A suffix that disagrees with the content
is reported in metadata, never renamed or repaired.

``.srsx`` is recognised by the series signature. It is deliberately not added
to ``plugin.extensions`` because the generated support matrix is frozen for
this batch; the signature is sufficient evidence for the registry.
"""

from __future__ import annotations

import pytest
from fixtures_gen.thermo_omnic import build_spa, build_spg, build_srs, build_srsx
from spectra_io import FormatError, UnknownFormatError, default_registry, read_dataset

FORMAT = "thermo-omnic"


def test_srsx_routes_by_signature_without_a_declared_extension(tmp_path):
    plugin = default_registry().get(FORMAT)
    assert ".srsx" not in plugin.extensions

    path = tmp_path / "series.srsx"
    path.write_bytes(build_srsx(n_spectra=3, n_points=16))

    assert default_registry().detect(path).name == FORMAT
    dataset = read_dataset(path)
    assert dataset.metadata["omnic.container"] == "series"
    assert dataset.metadata["omnic.series_variant"] == "srsx"
    assert dataset.metadata["omnic.extension_matches_content"] is True


def test_srs_and_srsx_share_the_payload_but_are_labelled(tmp_path):
    srs = tmp_path / "old.srs"
    srs.write_bytes(build_srs(n_spectra=3, n_points=16))
    srsx = tmp_path / "new.srsx"
    srsx.write_bytes(build_srsx(n_spectra=3, n_points=16))

    old = read_dataset(srs)
    new = read_dataset(srsx)

    assert old.metadata["omnic.series_variant"] == "srs"
    assert new.metadata["omnic.series_variant"] == "srsx"
    assert new.metadata["omnic.navigation_axis_decoded"] is False
    assert old.roles == new.roles == ("sample",)


def test_content_wins_and_the_suffix_mismatch_is_reported(tmp_path):
    group_named_single = tmp_path / "group.spa"
    group_named_single.write_bytes(build_spg(n_spectra=2, n_points=16))

    dataset = read_dataset(group_named_single)

    assert dataset.n_series == 2
    assert dataset.metadata["omnic.container"] == "spg"
    assert dataset.metadata["omnic.extension_matches_content"] is False
    assert dataset.metadata["omnic.extension_mismatch"]["expected_suffixes"] == [".spg"]


def test_series_content_under_a_single_spectrum_suffix_is_flagged(tmp_path):
    series_named_srs = tmp_path / "series.srs"
    series_named_srs.write_bytes(build_srs(n_spectra=2, n_points=16))

    dataset = read_dataset(series_named_srs)
    assert dataset.metadata["omnic.container"] == "series"
    assert dataset.metadata["omnic.extension_matches_content"] is True

    single_named_srs = tmp_path / "single.srs"
    single_named_srs.write_bytes(build_spa(n_points=16))
    dataset = read_dataset(single_named_srs)
    assert dataset.metadata["omnic.container"] == "spa"
    assert dataset.metadata["omnic.extension_matches_content"] is False


def test_spa_roles_are_sample_interferogram_and_background(tmp_path):
    path = tmp_path / "spectrum.spa"
    path.write_bytes(build_spa(n_points=16, interferogram_points=8))

    dataset = read_dataset(path)

    assert dataset.roles == ("sample", "interferogram", "background")
    assert dataset.primary.role == "sample"
    assert dataset.interferogram is not None
    assert dataset.interferogram.name == "sample"
    assert dataset.background is not None
    assert dataset.background.name == "background"


def test_srsx_without_a_known_signature_is_unknown(tmp_path):
    path = tmp_path / "broken.srsx"
    path.write_bytes(b"plain text, no OMNIC signature")

    with pytest.raises(UnknownFormatError):
        default_registry().detect(path)
    with pytest.raises(FormatError):
        read_dataset(path, format=FORMAT)


def test_spectrum_content_under_a_series_suffix_is_not_forced_into_a_series(tmp_path):
    path = tmp_path / "spectrum.srsx"
    path.write_bytes(build_spa(n_points=16))

    dataset = read_dataset(path)

    assert dataset.metadata["omnic.container"] == "spa"
    assert dataset.metadata["omnic.extension_matches_content"] is False
    assert dataset.metadata["omnic.extension_mismatch"]["container"] == "spa"
