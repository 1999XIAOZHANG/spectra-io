# spectra-io-cli

The `spectra-io` command line interface: sniff, inspect, read, convert and
export spectroscopy files without writing any Python.

`spectra-io` is not published to PyPI. Install it from a checkout of the
repository:

```bash
uv sync --all-packages   # core, the CLI and every plugin in the workspace
uv run spectra-io formats
uv run spectra-io info run.spc
uv run spectra-io convert run.spc run.jdx
uv run spectra-io export run.spc --to csv --out run.csv
```

The CLI is a thin wrapper around the library. It ships with the `csv` and
`jcamp-dx` plugins and discovers every other installed `spectra-io` plugin
through the `spectra_io.formats` entry point:

```bash
uv pip install -e packages/cli -e packages/formats/bruker/opus -e packages/formats/thermo/omnic
uv run spectra-io formats
```

## Documentation

- Usage overview: [README.md](https://github.com/1999XIAOZHANG/spectra-io#readme)
- Support matrix: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
