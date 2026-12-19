# spectra-io

**All-in-one install for [spectra-io](https://github.com/1999XIAOZHANG/spectra-io).**

`pip install spectra-io` installs:

- `spectra-io-core` — the `Dataset` model, plugin registry, detection and CLI API;
- `spectra-io-cli` — the `spectra-io` command;
- every format plugin, including the optional HDF5/NeXus/Allotrope/FGI/MATLAB,
  Excel and Parquet extras (so `h5py`, `openpyxl` and `pyarrow` are installed too).

The Python import package is still `spectra_io`, provided by `spectra-io-core`.
This distribution only carries a marker module, `spectra_io_meta`, and the
dependency set.

## When to use the smaller install

If you only need the core contracts and want to choose plugins one by one:

```bash
pip install spectra-io-core
pip install spectra-io-csv spectra-io-jcamp-dx
```

## Links

- [Documentation](https://github.com/1999XIAOZHANG/spectra-io/blob/main/docs/formats/README.md)
- [Changelog](https://github.com/1999XIAOZHANG/spectra-io/blob/main/CHANGELOG.md)
- [Issues](https://github.com/1999XIAOZHANG/spectra-io/issues)

MIT licensed.
