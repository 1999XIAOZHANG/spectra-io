"""Every plugin must honour the same contract.

These tests run over the synthetic fixtures of every bundled format, so a new
plugin is automatically held to the same behaviour as the existing ones.
"""

from __future__ import annotations

import numpy as np
import pytest
from fixtures_gen import generate
from spectra_io import (
    PLUGIN_API_VERSION,
    Dataset,
    MissingDependencyError,
    default_registry,
    list_formats,
    read_dataset,
)
from spectra_io_csv import read_table, write_table

#: Every plugin that identifies itself from content must be covered by the
#: shared conformance suite. Plugins that only match an extension (the generic
#: CSV reader) are covered by the registration tests instead.
FORMAT_KEYS = sorted(
    plugin.name
    for plugin in default_registry().all()
    if plugin.magic or plugin.detector or plugin.container or plugin.supports_directories
)

#: The only third party runtime dependency the project is allowed to have.
ALLOWED_THIRD_PARTY = {"numpy"}


def _registry():
    return default_registry()


def _read_or_skip(path, registry):
    try:
        return read_dataset(path, registry=registry)
    except MissingDependencyError as exc:
        pytest.skip(str(exc))


def _generate_or_skip(format_key, path):
    """A fixture for a container format needs the same extra the reader needs."""
    try:
        generate(format_key, path)
    except MissingDependencyError as exc:
        pytest.skip(str(exc))


@pytest.mark.parametrize("format_key", FORMAT_KEYS)
def test_reader_returns_a_valid_dataset(format_key, tmp_path):
    registry = _registry()
    plugin = registry.get(format_key)
    path = tmp_path / ("sample" + plugin.extensions[0])
    _generate_or_skip(format_key, path)

    dataset = _read_or_skip(path, registry)

    assert isinstance(dataset, Dataset)
    assert dataset.n_points > 0
    assert dataset.n_series >= 1
    assert dataset.x.values.dtype == np.float64
    assert dataset.x.is_increasing()
    assert dataset.y.dtype == np.float64
    assert dataset.y.ndim in (1, 2)
    assert dataset.provenance is not None
    assert dataset.provenance.format_name == plugin.name


@pytest.mark.parametrize("format_key", FORMAT_KEYS)
def test_every_format_survives_the_table_format(format_key, tmp_path):
    registry = _registry()
    plugin = registry.get(format_key)
    path = tmp_path / ("sample" + plugin.extensions[0])
    _generate_or_skip(format_key, path)

    dataset = _read_or_skip(path, registry)

    table_path = tmp_path / "table.csv"
    write_table(table_path, dataset)
    back = read_table(table_path)

    assert np.allclose(back.x.values, dataset.x.values)
    assert np.allclose(back.to_2d(), dataset.to_2d(), equal_nan=True)


@pytest.mark.parametrize("format_key", FORMAT_KEYS)
def test_reading_is_deterministic(format_key, tmp_path):
    registry = _registry()
    plugin = registry.get(format_key)
    path = tmp_path / ("sample" + plugin.extensions[0])
    _generate_or_skip(format_key, path)

    first = _read_or_skip(path, registry)
    second = _read_or_skip(path, registry)

    assert np.allclose(first.x.values, second.x.values)
    assert np.allclose(first.y, second.y, equal_nan=True)


def test_every_plugin_declares_a_contract():
    for plugin in list_formats():
        assert plugin.name
        assert plugin.vendor
        assert plugin.extensions
        assert plugin.api_version == PLUGIN_API_VERSION
        assert plugin.can_read or plugin.can_write


def test_plugin_names_are_unique_and_lowercase():
    names = [plugin.name for plugin in list_formats()]
    assert len(names) == len(set(names))
    for name in names:
        assert name == name.lower()
        assert " " not in name


def test_the_project_has_no_unexpected_third_party_dependencies():
    """Only numpy may be required at runtime.

    This keeps the library embeddable in closed source tools and keeps the
    supply chain small. Anything else has to be justified and added to
    ALLOWED_THIRD_PARTY on purpose.
    """
    import importlib.metadata as metadata

    for distribution in metadata.distributions():
        name = distribution.metadata["Name"] or ""
        if not name.startswith("spectra-io"):
            continue
        for requirement in distribution.requires or []:
            if "extra ==" in requirement:
                continue
            dependency = requirement.split(";")[0].strip()
            root = dependency.split("[")[0].split(">")[0].split("<")[0].split("=")[0].strip()
            if root.startswith("spectra-io"):
                continue
            assert root in ALLOWED_THIRD_PARTY, f"{name} requires the third party package {root}"
