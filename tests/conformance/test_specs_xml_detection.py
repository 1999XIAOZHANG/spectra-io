"""SpecsLab 2 detection against the two other plugins that live in ``.xml``.

``.xml`` is the only extension SPECS shares with other formats, so the three
content detectors must stay mutually exclusive: a SpecsLab 2 document may not
be claimed by FGI or Horiba, and neither of theirs may be claimed by SPECS.
"""

from __future__ import annotations

import pytest
from fixtures_gen.fgi_hdf5_xml import build_fgi_pair
from fixtures_gen.horiba_labspec import build_labspec
from fixtures_gen.specs_xml import build_specs_xml
from spectra_io import Registry, UnknownFormatError, read_dataset
from spectra_io_fgi_hdf5_xml import plugin as fgi_plugin
from spectra_io_horiba_labspec import plugin as horiba_plugin
from spectra_io_specs_xml import plugin as specs_plugin


def _registry() -> Registry:
    return Registry([specs_plugin, fgi_plugin, horiba_plugin])


def test_a_specslab_document_is_claimed_by_specs(tmp_path):
    path = tmp_path / "measurement.xml"
    path.write_text(build_specs_xml(), encoding="utf-8")

    assert _registry().detect(path).name == "specs-xml"


def test_a_specslab_document_is_read_through_the_registry(tmp_path):
    path = tmp_path / "measurement.xml"
    path.write_text(build_specs_xml(), encoding="utf-8")

    dataset = read_dataset(path, registry=_registry())

    assert dataset.provenance.format_name == "specs-xml"
    assert dataset.metadata["specs.region_count"] == 2
    assert len(dataset.signals) == 2


def test_content_wins_over_a_misleading_extension(tmp_path):
    path = tmp_path / "measurement.dat"
    path.write_text(build_specs_xml(), encoding="utf-8")

    assert _registry().detect(path).name == "specs-xml"


def test_an_fgi_sidecar_stays_with_fgi(tmp_path):
    pytest.importorskip("h5py")
    path = build_fgi_pair(tmp_path / "measurement.xml", points=8)

    assert _registry().detect(path).name == "fgi-hdf5-xml"


def test_a_horiba_export_stays_with_horiba(tmp_path):
    path = tmp_path / "measurement.txt"
    path.write_text(build_labspec(n_points=8), encoding="utf-8")

    assert _registry().detect(path).name == "horiba-labspec"


def test_an_unrelated_xml_is_not_claimed_by_specs(tmp_path):
    path = tmp_path / "settings.xml"
    path.write_text('<?xml version="1.0"?><settings><item>1</item></settings>', encoding="utf-8")

    assert _registry().detect(path).name != "specs-xml"


def test_an_unrelated_file_is_unknown(tmp_path):
    path = tmp_path / "settings.bin"
    path.write_text('<?xml version="1.0"?><settings><item>1</item></settings>', encoding="utf-8")

    with pytest.raises(UnknownFormatError):
        _registry().detect(path)


def test_the_specs_detector_rejects_the_other_two_markup_documents(tmp_path):
    fgi_head = b'<?xml version="1.0"?><FGIMeasurement><DataReference path="a.h5"/></FGIMeasurement>'
    horiba_head = build_labspec(n_points=4).encode("utf-8")

    assert not specs_plugin.detector(fgi_head, ".xml")
    assert not specs_plugin.detector(horiba_head, ".txt")
    assert specs_plugin.detector(build_specs_xml().encode("utf-8")[:4096], ".xml")
