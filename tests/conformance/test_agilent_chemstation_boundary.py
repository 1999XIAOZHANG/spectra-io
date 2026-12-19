"""Boundary conformance for the 1.2.0 Agilent ChemStation formats.

The 1.2.0 batch 1 spec (``specs/v1.2-agilent-spec.md``) adds one plugin that
reads ``.ch`` chromatograms, ``.uv`` DAD spectra and ``.D/`` directories. The
plugin is not integrated on this branch yet, so every test that needs it skips
until ``agilent-chemstation`` is registered. The invariants that already hold
on the 1.1.0 baseline (``.d`` is not stolen, directory-only plugins keep
``supports_files=False``) run immediately.

Six acceptance surfaces are pinned:

1. ``.d`` is not stolen from Bruker TopSpin, and a plain ``.d`` file stays
   unknown.
2. ``.ch`` types ``179`` / ``181`` / ``130`` / ``30`` all route to Agilent.
3. ``.ch`` types ``8`` / ``81`` are rejected explicitly, before the body.
4. ``.uv`` is a two-dimensional ``(x, series)`` signal.
5. The ``0x127C`` scaling double sits outside the 4096-byte probe window, so
   the reader -- not the detector -- has to validate it.
6. ``.D/`` directories are recognised, while ``supports_files=False`` keeps a
   directory-only plugin from claiming a regular file.

The ``.ch`` fixtures are written by ``_agilent_chemstation_bytes`` rather than
by the plugin generator, so a wrong reader offset cannot be masked by the same
wrong offset in the fixture.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from _agilent_chemstation_bytes import (  # noqa: E402, I001
    PROBE_WINDOW,
    SCALING_OFFSET,
    build_ch_179,
    build_ch_segmented,
    mutate_scaling,
    mutate_type_no,
)

from spectra_io import (  # noqa: E402
    FormatError,
    Registry,
    UnknownFormatError,
    default_registry,
    read_dataset,
)

AGILENT = "agilent-chemstation"
BRUKER = "bruker-topspin"


def _plugin_names() -> set[str]:
    return {plugin.name for plugin in default_registry().all()}


def _plugin(name: str):
    return default_registry().get(name)


def _require_agilent():
    if AGILENT not in _plugin_names():
        pytest.skip("agilent-chemstation 尚未集成（1.2.0 批次 1）")
    return _plugin(AGILENT)


def _uv_builder():
    """The plugin generator for ``.uv`` samples, tolerant to its exact name.

    The ``.uv`` value encoding still has a ``待核实`` corner (segment time
    unit), so the test asks the plugin's own generator for a sample instead of
    hand-writing one from a half-verified layout.
    """
    module = pytest.importorskip("fixtures_gen.agilent_chemstation")
    for name in ("generate_uv_131", "build_uv_131", "generate_uv", "build_uv"):
        builder = getattr(module, name, None)
        if callable(builder):
            return builder
    pytest.skip("fixtures_gen.agilent_chemstation 缺少 .uv 生成器")


def _materialize(builder, path: Path) -> Path:
    """Call a fixtures-gen builder that either takes a path or returns bytes."""
    parameters = [
        parameter
        for parameter in inspect.signature(builder).parameters.values()
        if parameter.default is parameter.empty
        and parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
    ]
    result = builder(path) if parameters else builder()
    if isinstance(result, (bytes, bytearray)):
        path.write_bytes(bytes(result))
    elif isinstance(result, tuple) and result and isinstance(result[0], (bytes, bytearray)):
        path.write_bytes(bytes(result[0]))
    elif isinstance(result, (str, Path)):
        return Path(result)
    return path


# ---------------------------------------------------------------------------
# 1. .d is not stolen from Bruker TopSpin / plain .d files
# ---------------------------------------------------------------------------


def test_bruker_d_directory_stays_with_bruker(tmp_path):
    if BRUKER not in _plugin_names():
        pytest.skip("bruker-topspin 尚未集成")
    from fixtures_gen.bruker_topspin import build_topspin_dataset

    folder = build_topspin_dataset(tmp_path / "sample.d")
    assert default_registry().detect(folder).name == BRUKER
    dataset = read_dataset(folder, registry=default_registry())
    assert dataset.provenance.format_name == BRUKER


def test_plain_d_file_is_not_claimed(tmp_path):
    path = tmp_path / "regular.d"
    path.write_text("not a dataset directory", encoding="utf-8")
    with pytest.raises(UnknownFormatError):
        default_registry().detect(path)


def test_agilent_does_not_declare_dot_d():
    plugin = _require_agilent()
    lowered = {extension.lower() for extension in plugin.extensions}
    assert ".d" not in lowered
    assert plugin.supports_directories is True
    # .ch and .uv are the file inputs; .D is reached through the directory path
    assert ".ch" in lowered and ".uv" in lowered


# ---------------------------------------------------------------------------
# 2. .ch type 179 / 181 / 130 / 30 all route to Agilent
# ---------------------------------------------------------------------------


def test_ch_179_routes_and_reads(tmp_path):
    _require_agilent()
    path = tmp_path / "FID1A.ch"
    path.write_bytes(build_ch_179([float(index) for index in range(16)]))

    assert default_registry().detect(path).name == AGILENT
    dataset = read_dataset(path)
    assert dataset.provenance.format_name == AGILENT
    assert dataset.n_points == 16

    signal = dataset.signals[0]
    assert signal.x.unit == "min"
    assert signal.x.is_increasing()
    assert list(signal.values) == [float(index) for index in range(16)]
    assert "179" in str(dataset.provenance.spec_revision)


def test_ch_181_routes(tmp_path):
    _require_agilent()
    path = tmp_path / "FID1A.ch"
    path.write_bytes(mutate_type_no(build_ch_179([float(index) for index in range(8)]), "181"))

    assert default_registry().detect(path).name == AGILENT
    dataset = read_dataset(path)
    assert dataset.provenance.format_name == AGILENT
    assert "181" in str(dataset.provenance.spec_revision)


def test_ch_130_routes_and_reads(tmp_path):
    _require_agilent()
    path = tmp_path / "DAD1A.ch"
    # Flat segments keep the delta interpretation unambiguous (see the builder).
    path.write_bytes(build_ch_segmented([[100, 100, 100, 100]] * 3))

    assert default_registry().detect(path).name == AGILENT
    dataset = read_dataset(path)
    assert dataset.n_points == 12
    assert list(dataset.signals[0].values) == [100.0] * 12
    assert "130" in str(dataset.provenance.spec_revision)


def test_ch_30_routes(tmp_path):
    _require_agilent()
    path = tmp_path / "DAD1A.ch"
    path.write_bytes(mutate_type_no(build_ch_segmented([[50, 50, 50]] * 2), "30"))

    assert default_registry().detect(path).name == AGILENT
    dataset = read_dataset(path)
    assert dataset.provenance.format_name == AGILENT
    assert "30" in str(dataset.provenance.spec_revision)


# ---------------------------------------------------------------------------
# 3. .ch type 8 / 81 is rejected explicitly
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("type_no", ["8", "81"])
def test_unsupported_ch_types_are_rejected_before_the_body(tmp_path, type_no):
    _require_agilent()
    data = mutate_type_no(build_ch_179([1.0, 2.0, 3.0, 4.0]), type_no)

    # The extension still makes the plugin eligible; the reader is expected to
    # refuse the undocumented type before it decodes the payload.
    path = tmp_path / f"unsupported-{type_no}.ch"
    path.write_bytes(data)
    with pytest.raises(FormatError) as info:
        read_dataset(path)
    message = str(info.value)
    assert type_no in message or "8/81" in message
    lowered = message.lower()
    assert "not supported" in lowered or "csv" in lowered or "jcamp" in lowered


def test_file_detector_uses_content_inside_the_probe_window(tmp_path):
    """A file detector must separate supported types from 8/81 using only bytes
    below ``HEAD_BYTES`` (4096).

    The spec pseudocode in ``§3.1`` guards on ``len(head) < 0x1800`` and reads
    ``0x104C``/``0x1075``, all of which are *larger* than the real probe window
    (``spectra_io.sniff.HEAD_BYTES = 4096``). Implemented literally the detector
    would therefore reject every ``.ch`` file. The fixtures populate the
    in-window vendor fields (notebook/method/instrument) so a corrected
    detector can claim them; this test pins that corrected behaviour.
    """
    plugin = _require_agilent()
    assert plugin.detector is not None

    for type_no in ("179", "181"):
        data = mutate_type_no(build_ch_179([1.0] * 4), type_no)
        assert plugin.detector(data[:PROBE_WINDOW], ".ch") is True, type_no

    for type_no in ("130", "30"):
        data = mutate_type_no(build_ch_segmented([[1, 1]]), type_no)
        assert plugin.detector(data[:PROBE_WINDOW], ".ch") is True, type_no

    for type_no in ("8", "81"):
        data = mutate_type_no(build_ch_179([1.0] * 4), type_no)
        assert plugin.detector(data[:PROBE_WINDOW], ".ch") is False, type_no


# ---------------------------------------------------------------------------
# 4. .uv is a two-dimensional (x, series) signal
# ---------------------------------------------------------------------------


def test_uv_is_two_dimensional(tmp_path):
    _require_agilent()
    path = tmp_path / "DAD1.uv"
    _materialize(_uv_builder(), path)

    assert default_registry().detect(path).name == AGILENT
    dataset = read_dataset(path)
    signal = dataset.signals[0]

    assert signal.dims == ("x", "series")
    assert signal.values.ndim == 2
    assert signal.coords["x"].unit == "nm"
    assert signal.coords["x"].is_increasing()
    assert signal.coords["series"].size == signal.values.shape[1]


# ---------------------------------------------------------------------------
# 5. the 0x127C scaling double is outside the probe window and reader-validated
# ---------------------------------------------------------------------------


def test_scaling_offset_is_outside_the_probe_window():
    assert SCALING_OFFSET >= PROBE_WINDOW


def test_reader_validates_scaling_the_detector_cannot_see(tmp_path):
    _require_agilent()

    good = build_ch_179([1.0, 2.0, 3.0], scaling=2.0)
    good_path = tmp_path / "FID1A.ch"
    good_path.write_bytes(good)
    dataset = read_dataset(good_path)
    assert list(dataset.signals[0].values) == [2.0, 4.0, 6.0]

    # A non-finite scaling at 0x127C is beyond the 4096-byte window, so the two
    # files are byte-identical where the detector looks: detection cannot tell
    # them apart, and only the reader can reject the broken one.
    broken = mutate_scaling(good, float("nan"))
    assert broken[:PROBE_WINDOW] == good[:PROBE_WINDOW]

    broken_path = tmp_path / "BROKEN.ch"
    broken_path.write_bytes(broken)
    with pytest.raises(FormatError):
        read_dataset(broken_path)


# ---------------------------------------------------------------------------
# 6. .D/ directory detection and the supports_files=False counterexample
# ---------------------------------------------------------------------------


def test_dot_D_directory_is_detected(tmp_path):
    _require_agilent()
    folder = tmp_path / "sample.D"
    folder.mkdir()
    (folder / "FID1A.ch").write_bytes(build_ch_179([1.0, 2.0, 3.0, 4.0]))
    (folder / "DAD1A.ch").write_bytes(build_ch_segmented([[10, 10, 10, 10]] * 2))

    assert default_registry().detect(folder).name == AGILENT
    dataset = read_dataset(folder)
    assert dataset.provenance.format_name == AGILENT
    assert len(dataset.signals) >= 2


def test_empty_dot_D_directory_is_unknown(tmp_path):
    _require_agilent()
    folder = tmp_path / "sample.D"
    folder.mkdir()
    with pytest.raises(UnknownFormatError):
        default_registry().detect(folder)


def test_dot_D_directory_with_only_ms_is_not_claimed(tmp_path):
    _require_agilent()
    folder = tmp_path / "sample.D"
    folder.mkdir()
    (folder / "scan.ms").write_bytes(b"\x00" * 16)
    with pytest.raises(UnknownFormatError):
        default_registry().detect(folder)


def test_directory_only_plugin_does_not_claim_regular_file(tmp_path):
    """supports_files=False counterexample: Bruker TopSpin only reads directories."""
    if BRUKER not in _plugin_names():
        pytest.skip("bruker-topspin 尚未集成")
    plugin = _plugin(BRUKER)
    assert plugin.supports_files is False

    path = tmp_path / "regular.d"
    path.write_text("a plain file, not a .d directory", encoding="utf-8")
    with pytest.raises(UnknownFormatError):
        Registry([plugin]).detect(path)
