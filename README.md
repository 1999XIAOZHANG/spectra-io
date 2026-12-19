<p align="center">
  <img src="docs/assets/banner.svg" alt="spectra-io — one API for spectroscopy and instrument data" width="100%">
</p>

# spectra-io

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Status: 1.5.0](https://img.shields.io/badge/status-1.5.0-2ea44f.svg)](CHANGELOG.md)

**Vendor-agnostic I/O for spectroscopy and instrument data.** Read Bruker, Thermo Fisher, PerkinElmer, JASCO, Renishaw, Agilent, FOSS, BUCHI and other proprietary files into a single `Dataset`; write the open formats your analysis pipeline already speaks.

`spectra-io` is an independent, from-scratch implementation. Published format documentation and open-source readers are used only to verify objective file-format facts — magic numbers, field offsets, type codes, byte order. No code is copied, translated, vendored, or linked from those projects. See [NOTICE](NOTICE) and [docs/provenance.md](docs/provenance.md).

> **Status:** 1.5.0. The `Dataset` and plugin contracts are stable. The packages are **not yet published on PyPI** — install from a checkout.

## Why spectra-io

- **MIT, with no vendor strings attached.** No SDK, no proprietary runtime, no per-seat dependency. Use it in open tools, internal pipelines, or closed-source products.
- **numpy-only by default.** The core and every default plugin depend on `numpy` and the Python standard library. Heavy containers (Excel, HDF5, NetCDF-4, Parquet) sit behind plugin extras, so the default install stays small and auditable.
- **One format, one package.** `spectra-io-bruker-opus`, `spectra-io-thermo-omnic`, `spectra-io-renishaw-wdf`: install only what you need, version each plugin independently, and keep one failing reader from blocking the rest.
- **Plugins are found through entry points.** A third party can publish a format package without changing core code. The core never imports a plugin, and plugins never import each other.
- **Format claims are auditable.** Each plugin's `constants.py` is the single source of truth for its file layout, `docs/provenance.md` records where every fact came from, and a conformance suite enforces the shared contract.

## Install

The project is 1.5.0 and not yet on PyPI. Install from a checkout.

### With uv

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io

# Every workspace package, including all format plugins and the CLI.
uv sync --all-packages

uv run spectra-io formats
```

### With pip

Choose the install path that matches your job. Installing a single format is the normal path.

**1. One format (most users).** Every format is its own distribution and pulls `spectra-io-core` automatically:

```bash
pip install spectra-io-bruker-opus
# add only the formats you need
pip install spectra-io-csv spectra-io-jcamp-dx
```

**2. CLI plus the formats you use.** The CLI does not install every format:

```bash
pip install spectra-io-cli spectra-io-csv spectra-io-jcamp-dx
```

**3. Core only.** For writing your own plugin or using the `Dataset`/registry contract directly:

```bash
pip install spectra-io-core
```

**4. Everything (optional).** One command installs core, CLI and all 73 format plugins, including the HDF5/NeXus/Allotrope/FGI/MATLAB, Excel and Parquet extras:

```bash
pip install spectra-io
```

From a checkout, the meta package installs the same full set:

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
python -m pip install -e packages/meta/spectra-io
```

Vendor bundles collect a vendor's plugins: `python -m pip install -e packages/bundles/thermo` installs both Thermo readers.

Each plugin is a normal distribution. Its import name is namespaced (`spectra_io_thermo_grams`), its distribution name is stable (`spectra-io-thermo-grams`), and it registers itself in the `spectra_io.formats` entry-point group.

### Optional extras

The `spectra-io` meta package enables the heavy container extras by default. The core stays lean: `pip install spectra-io-core` keeps `numpy` as the only runtime dependency, and extras remain opt-in:

| Extra | Enables | Adds |
|---|---|---|
| `spectra-io-excel[xlsx]` | Excel `.xlsx` / `.xlsm` tables | `openpyxl>=3.1` |
| `spectra-io-matlab[hdf5]` | MATLAB MAT v7.3 (HDF5) | `h5py>=3.8` |
| `spectra-io-hdf5[hdf5]` | Generic HDF5 | `h5py>=3.8` |
| `spectra-io-netcdf[nc4]` | NetCDF-4 | `h5py>=3.8` |
| `spectra-io-parquet[parquet]` | Parquet tables | `pyarrow>=14` |

```bash
python -m pip install -e "packages/formats/standards/excel[xlsx]"
python -m pip install -e "packages/formats/mathworks/mat[hdf5]"
```

If an extra is missing, the plugin raises a dedicated dependency error (`MissingExtraError`, or `MissingDependencyError` for Excel's `openpyxl`) with the exact install hint, instead of failing deep inside a parser.

## Quick start

```python
from spectra_io import read_dataset, write_dataset

ds = read_dataset("sample.spc")  # content sniffing; extension is only a hint
print(ds.provenance.format_name)  # "thermo-grams"
print(ds.x.unit, ds.n_points, ds.n_series)  # "cm-1" 256 1
print(ds.y.shape)  # (256,)

write_dataset("sample.jdx", ds)  # write JCAMP-DX
```

The same operations from the command line:

```bash
spectra-io formats
spectra-io info sample.spc
spectra-io export sample.spc --to csv --out sample.csv
spectra-io convert sample.spc sample.jdx
```

Every reader returns the same `Dataset`: one or more `Signal` objects, a dot-path `Metadata` mapping, and `Provenance` filled in by the core. `dataset.x`, `dataset.y`, `dataset.n_points`, and `dataset.n_series` address the primary signal; multi-signal files keep sample, background, reference, and interferogram traces separately. The contract is documented in [docs/architecture/data-model.md](docs/architecture/data-model.md).

## Supported vendors and formats

The format catalogue is the source of truth for coverage and priority: [docs/formats/catalogue.json](docs/formats/catalogue.json). The human-readable support matrix is generated from the installed plugins and that catalogue by `tools/support-matrix/generate.py` — never edited by hand — at [docs/formats/README.md](docs/formats/README.md). That page lists every implemented plugin, its extensions, read/write capability, package name, and the remaining roadmap.

| Family | What is covered | Representative formats and vendors |
|---|---|---|
| **FT-IR** | Transmission, ATR, kinetics, and instrument exports | Bruker OPUS / DPT, Thermo OMNIC and GRAMS SPC, PerkinElmer Spectrum, JASCO JWS |
| **Raman** | Dispersive and FT-Raman, mapping, instrument exports | Renishaw WDF, Horiba LabSpec / L6M, Princeton TriVista TVF, Raman Open Database |
| **UV-Vis** | Spectrophotometer kinetics, diode-array and binary exports, sun photometers | Agilent UV-Probe, Varian/Agilent Cary DSW/BSW, Shimadzu UVProbe, Ocean Optics, Avantes, Solar Light |
| **Chromatography** | Chromatograms and diode-array spectra, single files and data directories | Agilent ChemStation / OpenLab (`.ch`, `.uv`, `.D/`) |
| **NIR** | Benchtop and handheld NIR, calibration packages, field spectroscopy | BUCHI NIRCal, FOSS WinISI / NSAS, ASD FieldSpec, VIAVI MicroNIR `.sam` / CSV, Si-Ware NeoSpectra CSV, Metrohm Vision CSV |
| **XRD** | Powder patterns from diffractometer exports | Bruker BRML, Bruker AXS RAW v4 (`.raw`, single-axis θ–2θ), Rigaku SmartLab `.rasx`, PANalytical `.xrdml`, ASCII exports (`.xy`, `.xye`, `.ras`, `.uxd`) |
| **XPS** | Surface-analysis depth of information | SPECS SpecsLab 2 XML, VAMAS / ISO 14976 (`.vms`) |
| **NMR and EPR** | Time-domain and processed spectra, directories included | Bruker TopSpin (`.d/`), JEOL Delta JDF (`.jdf`, 1D FID), Agilent/Varian (`fid` + `procpar`), Bruker BES3T / ESP |
| **Imaging** | Hyperspectral cubes and scenes as a single 3-D signal | ENVI cubes (`.img`/`.dat` + `.hdr`), ERDAS LAN |
| **Mass spectrometry** | Open mass-spec data | mzML (MS1); ANDI/MS is recognized but rejected |
| **Containers and standards** | Scientific containers, open standards, tabular fallbacks | MATLAB MAT / RData, HDF5, NeXus (NXentry / NXdata), NetCDF, Parquet, Excel, CSV/TSV, JCAMP-DX, AnIML, Allotrope ASM |

This is a map, not an exhaustive list. The matrix is the exact inventory.

Coverage is deliberately uneven, and the documentation says so. Allotrope ASM is write-only; mzML currently covers MS1; MAT v7.3 needs the `hdf5` extra; some formats have several firmware variants while others have one. Per-format scope, explicit gaps, and validation level live in [docs/capabilities.md](docs/capabilities.md), with byte-level notes under [docs/formats/](docs/formats/).

## Architecture

```mermaid
flowchart TB
    CLIENT["Your code<br/>Python API or CLI"]
    API["core: read_dataset<br/>write_dataset<br/>convert"]
    SNIFF["core: probe + sniff<br/>container, magic,<br/>detector, extension"]
    REG["core: registry<br/>entry points: spectra_io.formats"]
    STD["plugin: open standards<br/>JCAMP-DX, CSV,<br/>AnIML, ASM"]
    VENDOR["plugin: vendor readers<br/>Bruker, Thermo,<br/>Renishaw, ..."]
    HEAVY["plugin: heavy containers<br/>HDF5, NetCDF,<br/>Parquet, Excel"]
    MODEL["Dataset contract<br/>Signal, Metadata, Provenance"]

    CLIENT --> API --> SNIFF --> REG
    REG --> STD
    REG --> VENDOR
    REG --> HEAVY
    STD --> MODEL
    VENDOR --> MODEL
    HEAVY --> MODEL

    classDef core fill:#eef2ff,stroke:#6366f1,color:#1e1b4b
    classDef plugin fill:#ecfdf5,stroke:#10b981,color:#064e3b
    classDef contract fill:#fff7ed,stroke:#f59e0b,color:#78350f
    class API,SNIFF,REG core
    class STD,VENDOR,HEAVY plugin
    class MODEL contract
```

The dependency direction is strict: `spectra-io → spectra-io-cli → plugin → spectra-io-core → numpy`. The meta package only aggregates; the core knows nothing about vendors; plugins never import each other; shared parsing code lives in core. OLE2 compound documents — used by JASCO, Agilent, Shimadzu, and others — are parsed by the core's own reader, not by a third-party dependency.

The core keeps the source tree readable by vendor (`packages/formats/bruker/opus`) while the package boundary stays per format (`spectra-io-bruker-opus`). The directory tree is for humans; the distribution boundary is for pip.

## Plugin model

A plugin is a `FormatPlugin` value exported as `plugin` from its package:

```python
from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin
from .constants import SIGNATURE_SPA, SIGNATURE_SRS
from .reader import read_omnic

plugin = FormatPlugin(
    name="thermo-omnic",
    vendor="Thermo Fisher",
    extensions=(".spa", ".spg", ".srs"),
    magic=(SIGNATURE_SPA, SIGNATURE_SRS),
    reader=read_omnic,
    description="OMNIC single spectra, groups and series (.spa, .spg, .srs)",
    priority=PRIORITY_FORMAT_MAGIC,
)
```

The package declares its entry point, and that is all the core needs:

```toml
[project.entry-points."spectra_io.formats"]
spectra_io_thermo_omnic = "spectra_io_thermo_omnic:plugin"
```

Detection is evidence-based, not extension guessing:

- `magic` is a format-specific signature. A generic container signature never belongs here.
- `container` is a precondition, such as `"ole2"`. It is never sufficient on its own, because many vendors share the same container.
- `detector` inspects content and suffix for formats that share `.csv` or `.txt`.
- `priority` is a tie-breaker only; it never overrides stronger content evidence. Ambiguous content raises `AmbiguousFormatError` instead of silently picking a reader.

Formats that are recognized but intentionally unsupported use a separate `spectra_io.rejections` entry-point group. They raise `KnownButRejectedError` with a reason and an export suggestion — for example WiTec `.wip`, ANDI/MS NetCDF, and mzML documents above MS1. They do not pretend to be plugins and do not appear in the support matrix.

The full contract, including registration tests and the `PRIORITY_*` constants, is in [docs/architecture/plugin-model.md](docs/architecture/plugin-model.md).

## Validation and sample policy

No vendor sample files are committed to this repository. Validation rests on three layers plus an optional local layer:

| Layer | Location | Committed | Purpose |
|---|---|---|---|
| Synthetic fixtures | `tools/fixtures-gen/` → `tests/fixtures/` | yes | Byte-exact files built from the format specification; deterministic and reproducible |
| Public corpus | `tests/corpus/public/` | yes, with `PROVENANCE.json` | Real or public samples whose licenses permit redistribution |
| External manifest | `tests/corpus/external/` | manifest only | Samples that cannot be redistributed; records source, license, and SHA-256 |
| Local vendor files | `tests/fixtures/local/` (gitignored) | no | Your own instrument files, exercised through `SPECTRA_IO_LOCAL_FIXTURES` |

Public corpus files are checked against a per-file SHA-256, and the external directory is checked to contain no payload. The [fixtures policy](docs/contributing/fixtures-policy.md) states the rules, including the distinction between a code license and a sample license.

CI runs the conformance suite on Python 3.10–3.13, lints and format-checks with Ruff, exercises the plugin scaffolder, and fails if the generated support matrix is out of date. The conformance suite checks the plugin contract, entry-point registration, and corpus provenance.

Be precise about what that proves. The current validation baseline is synthetic fixtures generated from the same specification notes as the reader; [docs/capabilities.md](docs/capabilities.md) records the validation level for every format. A passing synthetic fixture shows internal consistency and code-path coverage, not independent proof against real instrument files or every firmware and software revision. Real instrument files stay local unless their license explicitly allows redistribution.

## Contributing

The most useful contribution is a new format plugin.

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run pytest

uv run python tools/new-plugin.py --vendor acme --format acm
```

The scaffolder creates the plugin package, a fixture generator, a format document, and a test skeleton. Then you fill in `constants.py` and `reader.py`; the workspace wildcard installs the package and the entry point makes it discoverable.

Ground rules: MIT or Apache-2.0 code only; no vendor sample files; every non-obvious offset recorded with its source and confidence; the core stays vendor-neutral; new plugins ship with a synthetic fixture, assertions, and a support-matrix row. Start with [CONTRIBUTING.md](CONTRIBUTING.md), then [docs/contributing/adding-a-format.md](docs/contributing/adding-a-format.md), [docs/contributing/independent-implementation.md](docs/contributing/independent-implementation.md), and [docs/provenance.md](docs/provenance.md).

Bug reports are most useful with the format, the vendor software version that produced the file, and a minimal reproduction. Do not attach confidential vendor data to a public issue.

## License

MIT. See [LICENSE](LICENSE). [NOTICE](NOTICE) records the independent-implementation statement. Vendor and product names are trademarks of their respective owners; spectra-io is not affiliated with or endorsed by any vendor.

## Citation

If you use spectra-io in academic work, cite the repository. No DOI has been assigned yet; pin the `version` field to the release you used.

```bibtex
@misc{spectra_io,
  title        = {spectra-io: vendor-agnostic I/O for spectroscopy and instrument data},
  author       = {{spectra-io contributors}},
  year         = {2026},
  version      = {1.5.0},
  url          = {https://github.com/1999XIAOZHANG/spectra-io},
  note         = {No DOI assigned}
}
```
