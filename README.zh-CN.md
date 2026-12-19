<p align="center">
  <img src="docs/assets/banner.svg" alt="spectra-io — 面向光谱与仪器数据的统一 API" width="100%">
</p>

# spectra-io

[English](README.md) | [简体中文](README.zh-CN.md)

[![PyPI version](https://img.shields.io/pypi/v/spectra-io.svg)](https://pypi.org/project/spectra-io/)
[![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%E2%80%933.13-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)
[![CI](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml)
[![Formats](https://img.shields.io/badge/formats-70%2B-4c1.svg)](docs/formats/README.md)

**一个 Python API，读取 70+ 种厂商光谱与仪器格式，统一成同一个 `Dataset`。**

Bruker、Thermo Fisher、PerkinElmer、JASCO、Renishaw、Horiba、Agilent、FOSS、BUCHI、Rigaku、PANalytical 等仪器产出的文件，`spectra-io` 都能打开，并且每次返回同一个对象：一条轴、一到多条谱线、元数据，以及数据来源。分析流水线已经在用的开放格式也能写：CSV、JCAMP-DX、NumPy `.npy`、Allotrope ASM 与 Thermo GRAMS `.spc`。

## 为什么选 spectra-io

- **一个对象，覆盖各类技术。** FT-IR、Raman、UV-Vis、NIR、XRD、XPS、NMR/EPR、质谱、高光谱成像、色谱，读出来都是同一个 `Dataset`。不需要厂商 SDK，分析代码里也不用按格式分支。
- **按内容识别，不靠扩展名猜。** 文件由字节特征判定——魔数、容器类型、厂商专有 detector——扩展名写错也不会送进错误的 reader。确实同时符合多个 reader 的文件会直接报错，而不是随便挑一个。
- **默认只依赖 numpy。** 核心与全部厂商插件只依赖 `numpy` 和 Python 标准库；HDF5、NetCDF-4、Parquet、Excel 放在 extras 里。
- **一格式一包。** `pip install spectra-io-bruker-opus` 只新增这个 reader 和只依赖 numpy 的核心，不会带上其他厂商。每个格式都是独立发行包，用不到的格式不会进入依赖树。
- **MIT，不绑定厂商。** 没有专有运行时，没有按席位收费的依赖，也没有锁定。插件通过 entry points 注册，第三方不必改核心就能发布新格式。

## 安装

### 全量安装

```bash
pip install spectra-io
```

装上核心、CLI 和全部格式插件，以及容器类格式需要的可选依赖。

### 只装核心

```bash
pip install spectra-io-core
```

运行时只依赖 `numpy`。想直接使用 `Dataset` 契约，或自己写插件时选这个。

### 单格式安装

```bash
pip install spectra-io-bruker-opus     # Bruker OPUS
pip install spectra-io-thermo-omnic    # Thermo OMNIC
pip install spectra-io-renishaw-wdf    # Renishaw WDF
```

每个插件都会自动带上 `spectra-io-core`。厂商合集包可以一次装齐同一厂商的 reader，例如 `pip install spectra-io-thermo` 会装上两个 Thermo 格式。

### CLI

```bash
pip install spectra-io-cli spectra-io-bruker-opus
```

CLI 自带 CSV 与 JCAMP-DX 两个 reader；要打开哪些格式，再补对应的插件。

### 从仓库安装

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run spectra-io formats
```

`spectra-io` 支持 Python 3.10 到 3.13。

### 可选依赖

| Extra | 新增依赖 | 启用能力 |
|---|---|---|
| `spectra-io-excel[xlsx]` | `openpyxl>=3.1` | Excel `.xlsx` / `.xlsm` |
| `spectra-io-matlab[hdf5]` | `h5py>=3.8` | MATLAB MAT v7.3 |
| `spectra-io-hdf5[hdf5]` | `h5py>=3.8` | 通用 HDF5 |
| `spectra-io-nexus[hdf5]` | `h5py>=3.8` | NeXus |
| `spectra-io-allotrope-adf[hdf5]` | `h5py>=3.8` | Allotrope ADF |
| `spectra-io-fgi-hdf5-xml[hdf5]` | `h5py>=3.8` | FGI XML + HDF5 |
| `spectra-io-netcdf[nc4]` | `h5py>=3.8` | NetCDF-4 |
| `spectra-io-parquet[parquet]` | `pyarrow>=14` | Parquet 表格 |

```bash
pip install "spectra-io-matlab[hdf5]"
```

缺少 extra 时，插件会抛出专门的依赖错误并给出安装命令，而不是在解析器深处失败。

## 快速开始

```python
from spectra_io import read_dataset, write_dataset

ds = read_dataset("sample.spc")             # 按内容识别，扩展名只是提示
print(ds.provenance.format_name)            # thermo-grams
print(ds.x.unit, ds.n_points, ds.n_series)  # cm-1 256 1
print(ds.y.shape)                           # (256,)

write_dataset("sample.jdx", ds)             # 写出 JCAMP-DX
```

所有 reader 都返回 `Dataset`：一个或多个 `Signal`、支持点号路径的 `Metadata`，以及由核心填写的 `Provenance`。`ds.x`、`ds.y`、`ds.n_points`、`ds.n_series` 指向主信号；多信号文件会把样品谱、背景谱、参考谱与干涉图分别保留为独立信号，并记录各自的角色。

## 支持的格式

| 技术 | 覆盖的格式与厂商 | 读 | 写 | 发行包 |
|---|---|---|---|---|
| FT-IR | Bruker OPUS（`.0`–`.9`）与 DPT、Thermo OMNIC（`.spa`、`.spg`、`.srs`）、Thermo GRAMS（`.spc`、`.spn`）、PerkinElmer（`.sp`）、JASCO（`.jws`） | 支持 | 仅 GRAMS | `spectra-io-bruker-opus`、`spectra-io-bruker-dpt`、`spectra-io-thermo-omnic`、`spectra-io-thermo-grams`、`spectra-io-perkinelmer-sp`、`spectra-io-jasco-jws` |
| Raman | Renishaw（`.wdf`）、Horiba LabSpec（`.txt`、`.dat`、`.l6s`、`.xml`、`.l6m`）、Princeton TriVista（`.tvf`）、Raman Open Database（`.rod`） | 支持 | — | `spectra-io-renishaw-wdf`、`spectra-io-horiba-labspec`、`spectra-io-horiba-l6m`、`spectra-io-trivista-tvf`、`spectra-io-raman-open-database` |
| UV-Vis | Varian/Agilent Cary（`.dsw`、`.bsw`）、Agilent UV-Probe（`.kin`）、Shimadzu UVProbe、Ocean Optics 文本与 `.procspec`、Avantes 文本与二进制、MFR 与 Microtops 太阳光度计 | 支持 | — | `spectra-io-agilent-cary`、`spectra-io-agilent-uvprobe`、`spectra-io-shimadzu-uvprobe`、`spectra-io-ocean-optics-text`、`spectra-io-ocean-optics-procspec`、`spectra-io-avantes-ascii`、`spectra-io-avantes-binary` 等 |
| 色谱 | Agilent ChemStation / OpenLab（`.ch`、`.uv`、`.D/` 目录） | 支持 | — | `spectra-io-agilent-chemstation` |
| NIR | BUCHI NIRCal、FOSS WinISI 与 NSAS、ASD FieldSpec、VIAVI MicroNIR（`.sam` 与 CSV）、Si-Ware NeoSpectra、Metrohm Vision、Spectral Evolution（`.sed`）、SVC/GER（`.sig`）、PP Systems UniSpec、Felix F-750 | 支持 | — | `spectra-io-buchi-nircal`、`spectra-io-foss-winisi`、`spectra-io-foss-nsas-da`、`spectra-io-asd`、`spectra-io-viavi-micronir-sam`、`spectra-io-siware-neospectra`、`spectra-io-metrohm-vision` 等 |
| XRD | Bruker BRML 与 AXS RAW、Rigaku SmartLab（`.rasx`）、PANalytical（`.xrdml`）、ASCII 导出（`.xy`、`.xye`、`.ras`、`.uxd`） | 支持 | — | `spectra-io-bruker-brml`、`spectra-io-bruker-xrd-raw`、`spectra-io-rigaku-rasx`、`spectra-io-xrdml`、`spectra-io-xrd-ascii` |
| XPS | SPECS SpecsLab 2 XML、VAMAS / ISO 14976（`.vms`） | 支持 | — | `spectra-io-specs-xml`、`spectra-io-vamas-xps` |
| NMR 与 EPR | Bruker TopSpin（`.d/`）与 BES3T/ESP、JEOL Delta（`.jdf`）、Agilent/Varian（`fid` + `procpar`） | 支持 | — | `spectra-io-bruker-topspin`、`spectra-io-bruker-bes3t`、`spectra-io-jeol-jdf`、`spectra-io-agilent-varian-nmr` |
| 成像 | ENVI 立方体（`.img`、`.dat`、`.lan` + `.hdr`）、ENVI 光谱库（`.sli`）、Hamamatsu（`.img`）、DigitalSurf（`.sur`、`.pro`） | 支持 | — | `spectra-io-envi-cube`、`spectra-io-envi-sli`、`spectra-io-hamamatsu-img`、`spectra-io-digitalsurf` |
| 质谱 | mzML（MS1 谱） | 支持 | — | `spectra-io-mzml` |
| 开放标准 | JCAMP-DX、CSV/TSV、AnIML、Allotrope ASM 与 ADF、EMSA MSA、NumPy `.npy` | 支持（ASM 只写） | JCAMP-DX、CSV、ASM、`.npy` | `spectra-io-jcamp-dx`、`spectra-io-csv`、`spectra-io-animl`、`spectra-io-allotrope-asm`、`spectra-io-allotrope-adf`、`spectra-io-emsa-msa`、`spectra-io-npy` |
| 容器 | HDF5、NeXus、NetCDF、Parquet、Excel、MATLAB MAT、RData | 支持 | — | `spectra-io-hdf5`、`spectra-io-nexus`、`spectra-io-netcdf`、`spectra-io-parquet`、`spectra-io-excel`、`spectra-io-matlab` |

完整盘点——每个扩展名、读写能力与发行包名——见[格式支持矩阵](docs/formats/README.md)。逐格式范围与已知缺口见 [capabilities.md](docs/capabilities.md)。

覆盖深度有意不平均，文档也写明边界：mzML 目前只读 MS1，MAT v7.3 需要 `hdf5` extra，Allotrope ASM 只写不读，有的格式覆盖一种固件变体，有的覆盖多种。这些限制按格式记录，不靠含糊表述带过。

## CLI

```bash
spectra-io formats                          # 已安装插件、读写能力、扩展名
spectra-io info sample.spc                  # 格式、生产者、点数、谱线数、轴范围
spectra-io inspect sample.spc               # 已知信息全部以 JSON 输出
spectra-io read sample.spc --csv            # 以 CSV 输出数据
spectra-io convert sample.spc sample.jdx    # 格式转换
spectra-io export sample.spc --to json --out sample.json
```

| 命令 | 作用 |
|---|---|
| `spectra-io formats [--json]` | 列出已安装的格式插件、读写能力与扩展名 |
| `spectra-io info PATH` | 输出格式、生产者、点数、谱线数、轴范围与元数据 |
| `spectra-io inspect PATH` | 以 JSON 输出文件的全部已知信息 |
| `spectra-io read PATH [--csv]` | 输出每条谱线的摘要，或直接输出 CSV |
| `spectra-io convert SRC DST` | 转换文件或目录，可用 `--src-format` / `--dst-format` 指定插件 |
| `spectra-io export PATH --to {csv,json} [--out FILE]` | 导出数据到标准输出或文件 |

`info`、`inspect`、`read`、`export` 都支持 `--format NAME`，跳过嗅探、指定插件。

## 文档

| 文档 | 内容 |
|---|---|
| [文档索引](docs/README.md) | 全部指南与格式说明的入口 |
| [格式支持矩阵](docs/formats/README.md) | 每个已实现格式、扩展名、读写能力与发行包 |
| [capabilities.md](docs/capabilities.md) | 逐格式范围、覆盖的变体与明确缺口 |
| [architecture/overview.md](docs/architecture/overview.md) | 各包之间如何协作 |
| [data-model.md](docs/architecture/data-model.md) | `Dataset`、`Signal`、`Metadata`、`Provenance` 契约 |
| [plugin-model.md](docs/architecture/plugin-model.md) | 插件注册、识别与拒绝机制 |
| [CHANGELOG.md](CHANGELOG.md) | 版本历史 |

## 贡献

最有价值的贡献，是补上一个还没有 reader 的格式。

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run pytest
```

先读 [CONTRIBUTING.md](CONTRIBUTING.md) 与[新增格式](docs/contributing/adding-a-format.md)。报 bug 时请写明格式、产出该文件的厂商软件版本，以及最小复现步骤；不要在公开 issue 里附上保密的仪器数据。

## 许可证

MIT，见 [LICENSE](LICENSE)。厂商与产品名称归各自所有者所有；spectra-io 与任何厂商均无隶属或背书关系。
