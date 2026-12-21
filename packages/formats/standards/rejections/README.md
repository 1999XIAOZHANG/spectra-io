# spectra-io-rejections

Known-but-unsupported format declarations for spectra-io.

This package contains no readers. It registers `FormatRejection` entries in the
`spectra_io.rejections` entry-point group, so that files spectra-io recognises
but deliberately does not read fail with a `KnownButRejectedError` that carries
a reason and an export path, instead of a generic `UnknownFormatError`.

## Install

`spectra-io` is not published to PyPI. Install it from a checkout of the
repository — either the whole workspace, or just this plugin:

```bash
uv sync --all-packages   # every plugin in the workspace

uv pip install -e packages/formats/standards/rejections   # this plugin only
```

## Usage

```python
from spectra_io import KnownButRejectedError, read_dataset

try:
    read_dataset("spectrum.wdf")
except KnownButRejectedError as error:
    print(error.reason)
```

The declarations are discovered automatically through the entry point; no
configuration is needed.

## Documentation

- Support matrix and rejection list: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Plugin model: [docs/architecture/plugin-model.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/architecture/plugin-model.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
