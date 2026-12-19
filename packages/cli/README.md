# spectra-io-cli

The `spectra-io` command line interface: sniff, inspect, read, convert and
export spectroscopy files without writing any Python.

```bash
pip install spectra-io-cli
spectra-io formats
spectra-io info run.spc
spectra-io convert run.spc run.jdx
spectra-io export run.spc --to csv --out run.csv
```

The CLI is a thin wrapper around the library. It ships with the `csv` and
`jcamp-dx` plugins and discovers every other installed `spectra-io` plugin
through the `spectra_io.formats` entry point:

```bash
pip install spectra-io-cli spectra-io-bruker-opus spectra-io-thermo-omnic
spectra-io formats
```

## Documentation

- Usage overview: [README.md](https://github.com/1999XIAOZHANG/spectra-io#readme)
- Support matrix: [docs/formats/README.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- Changelog: [CHANGELOG.md](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)

## License

MIT — see [LICENSE](LICENSE).
