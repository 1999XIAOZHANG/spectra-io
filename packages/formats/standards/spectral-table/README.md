# spectra-io-spectral-table

Axis-first spectral text tables (vendor neutral) for spectra-io. Part of [spectra-io](https://github.com/1999XIAOZHANG/spectra-io), a vendor-agnostic I/O layer
for spectroscopy and instrument data.

| | |
|---|---|
| Plugin name | `spectral-table` |
| Entry point | `spectral_table` |
| Vendor | generic |
| Extensions | `.csv` `.tsv` `.txt` `.dat` `.asc` `.spt` `.spu` |
| Capabilities | read only |
| Entry point group | `spectra_io.formats` |
| Optional extras | none |
| Status | experimental |

## Install

`spectra-io` is not published to PyPI. Install it from a checkout of the
repository — either the whole workspace, or just this plugin:

```bash
uv sync --all-packages   # every plugin in the workspace

uv pip install -e packages/formats/standards/spectral-table   # this plugin only
```

## Usage

```python
from spectra_io import list_formats, read_dataset

dataset = read_dataset("scan.csv")
print(dataset.signals[0].values[:5])
print([format.name for format in list_formats()])
```

Installing the package is enough: it registers itself through the
`spectra_io.formats` entry point, so `spectra_io.list_formats()` finds it
without any further configuration.

## Documentation

- Format specification: [docs/formats/standards/spectral-table.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/standards/spectral-table.md)
- Support matrix: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
