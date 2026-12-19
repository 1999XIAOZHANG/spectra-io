# spectra-io-viavi-micronir-sam

VIAVI MicroNIR .sam container reader (experimental) for spectra-io. Part of [spectra-io](https://github.com/1999XIAOZHANG/spectra-io), a vendor-agnostic I/O layer
for spectroscopy and instrument data.

| | |
|---|---|
| Plugin name | `viavi-micronir-sam` |
| Entry point | `viavi_micronir_sam` |
| Vendor | VIAVI Solutions (MicroNIR) |
| Extensions | `.sam` |
| Capabilities | read only |
| Entry point group | `spectra_io.formats` |
| Optional extras | none |
| Status | experimental (synthetic samples only) |

## Install

```bash
pip install spectra-io-viavi-micronir-sam
```

## Usage

```python
from spectra_io import list_formats, read_dataset

dataset = read_dataset("scan.sam")
print(dataset.signals[0].values[:5])
print([format.name for format in list_formats()])
```

Installing the package is enough: it registers itself through the
`spectra_io.formats` entry point, so `spectra_io.list_formats()` finds it
without any further configuration.

## Documentation

- Format specification: [docs/formats/viavi/micronir-sam.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/viavi/micronir-sam.md)
- Support matrix: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
