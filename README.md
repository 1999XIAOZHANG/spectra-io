<p align="center">
  <img src="docs/assets/banner.svg" alt="spectra-io — one API for spectroscopy and instrument data" width="100%">
</p>

# spectra-io

[English](README.md) | [简体中文](README.zh-CN.md)

[![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%E2%80%933.13-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)
[![CI](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml)
[![Formats](https://img.shields.io/badge/formats-70%2B-4c1.svg)](docs/formats/README.md)

**One Python API for 70+ vendor spectroscopy and instrument formats, all read into the same `Dataset`.**

`spectra-io` opens the files that Bruker, Thermo Fisher, PerkinElmer, JASCO, Renishaw, Horiba, Agilent, FOSS, BUCHI, Rigaku, PANalytical and other instruments produce, and returns the same object every time: an axis, one or more series, metadata, and provenance. It also writes the open formats your pipeline already speaks — CSV, JCAMP-DX, NumPy `.npy`, Allotrope ASM and Thermo GRAMS `.spc`.

## Why spectra-io

- **One object, every technique.** FT-IR, Raman, UV-Vis, NIR, XRD, XPS, NMR/EPR, mass spectrometry, hyperspectral imaging and chromatography all come back as the same `Dataset`. No vendor SDK and no per-format branching in your analysis code.
- **Detection by content, not by extension.** Files are identified from their bytes — magic numbers, container type and vendor-specific detectors — so a mislabelled `.txt` does not end up in the wrong reader. Files that genuinely fit more than one reader raise an error instead of being guessed.
- **numpy only, by default.** The core and every vendor plugin depend on `numpy` and the Python standard library. HDF5, NetCDF-4, Parquet and Excel sit behind extras.
- **One format, one package.** Every format is its own distribution (`spectra-io-bruker-opus`, `spectra-io-thermo-omnic`, …) on top of the numpy-only core, so the readers you never open stay out of your dependency tree.
- **MIT and vendor-neutral.** No proprietary runtime, no seat-based dependency, no lock-in. Plugins register through entry points, so a third party can ship a format without forking the core.

## Install

`spectra-io` is not published to PyPI. Install it from a checkout:

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages      # core, CLI and all 72 format plugins
uv run spectra-io formats
```

`uv sync --all-packages` builds the workspace virtualenv from `uv.lock`. To read
files, run commands through `uv run` (`uv run spectra-io info sample.spc`); to use
the library from your own project, add this checkout as a path dependency or
`uv pip install -e packages/core`.

The core distribution carries no reader of its own: installing only
`spectra-io-core` gives you the `Dataset` contract and the registry but zero
format plugins, so `spectra-io formats` prints only the header and
`read_dataset` raises `UnknownFormatError`. Install the plugins for the formats
you open (`uv pip install -e packages/formats/bruker/opus`) or keep
`uv sync --all-packages` for the full set.

`spectra-io` requires Python 3.10 to 3.13.

### Optional dependencies

Extras stay opt-in. A plain `uv sync --all-packages` installs none of them:
`h5py`, `pyarrow` and `openpyxl` stay out of the virtualenv, so the HDF5,
NetCDF-4, Parquet and Excel readers raise the dependency error below until
their extra is installed. `uv sync --all-packages --all-extras` installs every
extra; the table lists what each one adds.

| Extra | Adds | Enables |
|---|---|---|
| `spectra-io-excel[xlsx]` | `openpyxl>=3.1` | Excel `.xlsx` / `.xlsm` |
| `spectra-io-matlab[hdf5]` | `h5py>=3.8` | MATLAB MAT v7.3 |
| `spectra-io-hdf5[hdf5]` | `h5py>=3.8` | Generic HDF5 |
| `spectra-io-nexus[hdf5]` | `h5py>=3.8` | NeXus |
| `spectra-io-allotrope-adf[hdf5]` | `h5py>=3.8` | Allotrope ADF |
| `spectra-io-fgi-hdf5-xml[hdf5]` | `h5py>=3.8` | FGI XML + HDF5 |
| `spectra-io-netcdf[nc4]` | `h5py>=3.8` | NetCDF-4 |
| `spectra-io-parquet[parquet]` | `pyarrow>=14` | Parquet tables |

A missing extra raises a dedicated dependency error with the install command, rather than failing somewhere inside a parser.

## Quick start

Write a deterministic sample file with the bundled fixture generator, then read
it:

```bash
uv run fixtures-gen thermo-grams --out sample.spc
```

```python
from spectra_io import read_dataset, write_dataset

ds = read_dataset("sample.spc")  # identified from content; extension is a hint
print(ds.provenance.format_name)  # thermo-grams
print(ds.x.unit, ds.n_points, ds.n_series)  # cm-1 256 1
print(ds.y.shape)  # (256,)

write_dataset("sample.jdx", ds)  # JCAMP-DX
```

Every reader returns a `Dataset`: one or more `Signal` objects, a dot-path `Metadata` mapping, and `Provenance` filled in by the core. `ds.x`, `ds.y`, `ds.n_points` and `ds.n_series` address the primary signal; multi-signal files keep sample, background, reference and interferogram traces in separate signals with their roles recorded.

## Supported formats

| Technique | Representative formats and vendors | Read | Write | Packages |
|---|---|---|---|---|
| FT-IR | Bruker OPUS (`.0`–`.9`) and DPT, Thermo OMNIC (`.spa`, `.spg`, `.srs`), Thermo GRAMS (`.spc`, `.spn`), PerkinElmer (`.sp`), JASCO (`.jws`) | yes | GRAMS only | `spectra-io-bruker-opus`, `spectra-io-bruker-dpt`, `spectra-io-thermo-omnic`, `spectra-io-thermo-grams`, `spectra-io-perkinelmer-sp`, `spectra-io-jasco-jws` |
| Raman | Renishaw (`.wdf`), Horiba LabSpec (`.txt`, `.dat`, `.l6s`, `.xml`, `.l6m`), Princeton TriVista (`.tvf`), Raman Open Database (`.rod`) | yes | — | `spectra-io-renishaw-wdf`, `spectra-io-horiba-labspec`, `spectra-io-horiba-l6m`, `spectra-io-trivista-tvf`, `spectra-io-raman-open-database` |
| UV-Vis | Varian/Agilent Cary (`.dsw`, `.bsw`), Agilent UV-Probe (`.kin`), Shimadzu UVProbe, Ocean Optics text and `.procspec`, Avantes text and binary, MFR and Microtops sun photometers | yes | — | `spectra-io-agilent-cary`, `spectra-io-agilent-uvprobe`, `spectra-io-shimadzu-uvprobe`, `spectra-io-ocean-optics-text`, `spectra-io-ocean-optics-procspec`, `spectra-io-avantes-ascii`, `spectra-io-avantes-binary`, … |
| Chromatography | Agilent ChemStation / OpenLab (`.ch`, `.uv`, `.D/` directories) | yes | — | `spectra-io-agilent-chemstation` |
| NIR | BUCHI NIRCal, FOSS WinISI and NSAS, ASD FieldSpec, VIAVI MicroNIR (`.sam` and CSV), Si-Ware NeoSpectra, Metrohm Vision, Spectral Evolution (`.sed`), SVC/GER (`.sig`), PP Systems UniSpec, Felix F-750 | yes | — | `spectra-io-buchi-nircal`, `spectra-io-foss-winisi`, `spectra-io-foss-nsas-da`, `spectra-io-asd`, `spectra-io-viavi-micronir-sam`, `spectra-io-siware-neospectra`, `spectra-io-metrohm-vision`, … |
| XRD | Bruker BRML and AXS RAW, Rigaku SmartLab (`.rasx`), PANalytical (`.xrdml`), ASCII exports (`.xy`, `.xye`, `.ras`, `.uxd`) | yes | — | `spectra-io-bruker-brml`, `spectra-io-bruker-xrd-raw`, `spectra-io-rigaku-rasx`, `spectra-io-xrdml`, `spectra-io-xrd-ascii` |
| XPS | SPECS SpecsLab 2 XML, VAMAS / ISO 14976 (`.vms`) | yes | — | `spectra-io-specs-xml`, `spectra-io-vamas-xps` |
| NMR and EPR | Bruker TopSpin (`.d/`) and BES3T/ESP, JEOL Delta (`.jdf`), Agilent/Varian (`fid` + `procpar`) | yes | — | `spectra-io-bruker-topspin`, `spectra-io-bruker-bes3t`, `spectra-io-jeol-jdf`, `spectra-io-agilent-varian-nmr` |
| Imaging | ENVI cubes (`.img`, `.dat`, `.lan` + `.hdr`), ENVI spectral libraries (`.sli`), Hamamatsu (`.img`), DigitalSurf (`.sur`, `.pro`) | yes | — | `spectra-io-envi-cube`, `spectra-io-envi-sli`, `spectra-io-hamamatsu-img`, `spectra-io-digitalsurf` |
| Mass spectrometry | mzML (MS1 spectra) | yes | — | `spectra-io-mzml` |
| Open standards | JCAMP-DX, CSV/TSV, AnIML, Allotrope ASM and ADF, EMSA MSA, NumPy `.npy` | yes, except ASM (write-only) | JCAMP-DX, CSV, ASM, `.npy` | `spectra-io-jcamp-dx`, `spectra-io-csv`, `spectra-io-animl`, `spectra-io-allotrope-asm`, `spectra-io-allotrope-adf`, `spectra-io-emsa-msa`, `spectra-io-npy` |
| Containers | HDF5, NeXus, NetCDF, Parquet, Excel, MATLAB MAT, RData | yes | — | `spectra-io-hdf5`, `spectra-io-nexus`, `spectra-io-netcdf`, `spectra-io-parquet`, `spectra-io-excel`, `spectra-io-matlab` |

The exhaustive inventory — every extension, read/write capability and distribution name — is the [format support matrix](docs/formats/README.md). Per-format scope and known gaps are listed in [capabilities.md](docs/capabilities.md).

Coverage is deliberately uneven, and the docs say where it stops: mzML currently reads MS1 only, MAT v7.3 needs the `hdf5` extra, Allotrope ASM is write-only, and some formats cover one firmware variant while others cover several. Those limits are recorded per format rather than implied away.

## CLI

```bash
spectra-io formats                          # installed plugins, capabilities, extensions
spectra-io info sample.spc                  # format, producer, points, series, axis range
spectra-io inspect sample.spc               # everything known, as JSON
spectra-io read sample.spc --csv            # data as CSV on stdout
spectra-io convert sample.spc sample.jdx    # convert between formats
spectra-io export sample.spc --to json --out sample.json
```

| Command | What it does |
|---|---|
| `spectra-io formats [--json]` | List installed format plugins, their read/write capabilities and extensions |
| `spectra-io info PATH` | Print format, producer, point count, series count, axis range and metadata |
| `spectra-io inspect PATH` | Dump everything known about the file as JSON |
| `spectra-io read PATH [--csv]` | Print a per-series summary, or the data as CSV |
| `spectra-io convert SRC DST` | Convert a file or directory, with optional `--src-format` / `--dst-format` |
| `spectra-io export PATH --to {csv,json} [--out FILE]` | Export the data, to stdout or a file |

`info`, `inspect`, `read` and `export` accept `--format NAME` to force a plugin instead of sniffing.

## Documentation

| Document | What it covers |
|---|---|
| [Documentation index](docs/README.md) | Entry point to all guides and format notes |
| [Format support matrix](docs/formats/README.md) | Every implemented format, extension, capability and package |
| [capabilities.md](docs/capabilities.md) | Per-format scope, variants covered and explicit gaps |
| [architecture/overview.md](docs/architecture/overview.md) | How the packages fit together |
| [data-model.md](docs/architecture/data-model.md) | The `Dataset`, `Signal`, `Metadata` and `Provenance` contract |
| [plugin-model.md](docs/architecture/plugin-model.md) | Plugin registration, detection and rejection |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Contributing

The most useful contribution is a reader for a format that is not covered yet.

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run pytest
```

Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [adding a format](docs/contributing/adding-a-format.md). Bug reports are easiest to act on when they include the format, the vendor software version that produced the file, and a minimal reproduction. Do not attach confidential instrument data to a public issue.

## License

MIT. See [LICENSE](LICENSE). Vendor and product names are trademarks of their respective owners; spectra-io is not affiliated with or endorsed by any vendor.
