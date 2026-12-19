# spectra-io-fixtures-gen

Deterministic synthetic fixture generators for the `spectra-io` test suite.

The package exposes a small Python API (`fixtures_gen.generate`) and the
`fixtures-gen` console command. Every format plugin uses it to build the files
committed under its `tests/fixtures/` directory, so tests do not need vendor
samples.

```bash
uv run fixtures-gen --help
```

MIT licensed.
