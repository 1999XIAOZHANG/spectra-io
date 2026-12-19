<p align="center">
  <img src="docs/assets/banner.svg" alt="spectra-io — 面向厂商光谱与仪器数据的统一 API" width="100%">
</p>

# spectra-io

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](pyproject.toml)
[![Status: 1.5.0](https://img.shields.io/badge/status-1.5.0-2ea44f.svg)](CHANGELOG.md)

**面向光谱与仪器数据的厂商无关 I/O 层。** 把 Bruker、Thermo Fisher、PerkinElmer、JASCO、Renishaw、Agilent、FOSS、BUCHI 等厂商的私有文件读成同一个 `Dataset`，并写出分析流水线可直接使用的开放格式。

`spectra-io` 是从零实现的独立项目。我们只用公开的格式文档与开源实现核对客观的文件格式事实——魔数、字段偏移、类型码、字节序；不复制、翻译、内置或链接这些项目的代码。见 [NOTICE](NOTICE) 与 [docs/provenance.md](docs/provenance.md)。

> **状态：** 1.5.0。`Dataset` 与插件契约已稳定。各发行包**尚未发布到 PyPI**，请从仓库安装。

## 为什么选 spectra-io

- **MIT，不绑定厂商。** 不需要厂商 SDK，不引入专有运行时，也没有按席位收费的依赖。开源工具、内部流水线和闭源产品都可以使用。
- **默认只依赖 numpy。** 核心与全部默认插件只依赖 `numpy` 和 Python 标准库。Excel、HDF5、NetCDF-4、Parquet 等重容器放在插件 extras 里，默认安装因此保持小而可审计。
- **一格式一包。** `spectra-io-bruker-opus`、`spectra-io-thermo-omnic`、`spectra-io-renishaw-wdf`：需要哪个装哪个，各插件独立演进，一个 reader 出问题不会拖住整个项目。
- **entry points 发现插件。** 第三方可以自行发布格式包，不必修改核心代码。核心不 import 任何插件，插件之间也互不 import。
- **格式事实可核查。** 每个插件的 `constants.py` 是该格式结构的唯一真源，`docs/provenance.md` 记录每条事实的来源，conformance 测试守住统一契约。

## 安装

项目版本 1.5.0，尚未发布到 PyPI。请从仓库安装。

### 使用 uv

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io

# 安装 workspace 内全部包，包括所有格式插件与 CLI。
uv sync --all-packages

uv run spectra-io formats
```

### 使用 pip

按用途选择安装方式。单格式是按需安装的主路径。

**1. 只装一个格式（大多数用户）。** 每个格式都是独立发行包，会自动带上 `spectra-io-core`：

```bash
pip install spectra-io-bruker-opus
# 再按需补其他格式
pip install spectra-io-csv spectra-io-jcamp-dx
```

**2. CLI 加所需格式。** CLI 不会自动装全部格式：

```bash
pip install spectra-io-cli spectra-io-csv spectra-io-jcamp-dx
```

**3. 只要核心。** 自己写插件，或直接使用 `Dataset`/registry 契约：

```bash
pip install spectra-io-core
```

**4. 一次装全（可选）。** 一条命令装 core、CLI 与全部 73 个格式插件，并自动装上 HDF5/NeXus/Allotrope/FGI/MATLAB、Excel 与 Parquet 的 extras：

```bash
pip install spectra-io
```

从仓库安装时，元包会装齐同一组：

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
python -m pip install -e packages/meta/spectra-io
```

厂商合集包可以一次装齐该厂商的插件：`python -m pip install -e packages/bundles/thermo` 会安装两个 Thermo reader。

每个插件都是独立发行包：import 名带命名空间（`spectra_io_thermo_grams`），发行名保持稳定（`spectra-io-thermo-grams`），并通过 `spectra_io.formats` entry-point 组注册自己。

### 可选 extras

`spectra-io` 元包默认启用重容器 extras；核心仍然精简：`pip install spectra-io-core` 只依赖 `numpy`，extras 按需开启：

| Extra | 启用能力 | 新增依赖 |
|---|---|---|
| `spectra-io-excel[xlsx]` | Excel `.xlsx` / `.xlsm` 表格 | `openpyxl>=3.1` |
| `spectra-io-matlab[hdf5]` | MATLAB MAT v7.3（HDF5） | `h5py>=3.8` |
| `spectra-io-hdf5[hdf5]` | 通用 HDF5 | `h5py>=3.8` |
| `spectra-io-netcdf[nc4]` | NetCDF-4 | `h5py>=3.8` |
| `spectra-io-parquet[parquet]` | Parquet 表格 | `pyarrow>=14` |

```bash
python -m pip install -e "packages/formats/standards/excel[xlsx]"
python -m pip install -e "packages/formats/mathworks/mat[hdf5]"
```

缺少 extra 时，插件会抛出专门的依赖错误（`MissingExtraError`；Excel 的 `openpyxl` 为 `MissingDependencyError`）并给出准确的安装提示，而不是在解析器深处失败。

## 快速开始

```python
from spectra_io import read_dataset, write_dataset

ds = read_dataset("sample.spc")  # 按内容嗅探；扩展名只是提示
print(ds.provenance.format_name)  # "thermo-grams"
print(ds.x.unit, ds.n_points, ds.n_series)  # "cm-1" 256 1
print(ds.y.shape)  # (256,)

write_dataset("sample.jdx", ds)  # 写出 JCAMP-DX
```

同样的操作也可以通过命令行完成：

```bash
spectra-io formats
spectra-io info sample.spc
spectra-io export sample.spc --to csv --out sample.csv
spectra-io convert sample.spc sample.jdx
```

所有 reader 都返回同一个 `Dataset`：一个或多个 `Signal`、支持点号路径的 `Metadata`，以及由核心填写的 `Provenance`。`dataset.x`、`dataset.y`、`dataset.n_points`、`dataset.n_series` 指向主信号；多信号文件会把样品谱、背景谱、参考谱和干涉图分开保留。完整契约见 [docs/architecture/data-model.md](docs/architecture/data-model.md)。

## 支持的厂商与格式

格式目录是覆盖范围与优先级的唯一真源：[docs/formats/catalogue.json](docs/formats/catalogue.json)。给人看的支持矩阵由已安装插件与该目录共同生成（`tools/support-matrix/generate.py`），不手工编辑，位于 [docs/formats/README.md](docs/formats/README.md)。矩阵逐项列出已实现的插件、扩展名、读写能力、发行包名和剩余路线图。

| 类别 | 覆盖范围 | 代表格式与厂商 |
|---|---|---|
| **FT-IR** | 透射、ATR、动力学与仪器导出 | Bruker OPUS / DPT、Thermo OMNIC 与 GRAMS SPC、PerkinElmer Spectrum、JASCO JWS |
| **Raman** | 色散与 FT-Raman、mapping、仪器导出 | Renishaw WDF、Horiba LabSpec / L6M、Princeton TriVista TVF、Raman Open Database |
| **UV-Vis** | 分光光度计动力学、二极管阵列与二进制导出、太阳光度计 | Agilent UV-Probe、Varian/Agilent Cary DSW/BSW、Shimadzu UVProbe、Ocean Optics、Avantes、Solar Light |
| **色谱** | 色谱信号与二极管阵列光谱，单文件与数据目录 | Agilent ChemStation / OpenLab（`.ch`、`.uv`、`.D/`） |
| **NIR** | 台式与手持 NIR、定标包、地物光谱 | BUCHI NIRCal、FOSS WinISI / NSAS、ASD FieldSpec、VIAVI MicroNIR `.sam` / CSV、Si-Ware NeoSpectra CSV、Metrohm Vision CSV |
| **XRD** | 衍射仪导出的粉末图谱 | Bruker BRML、Bruker AXS RAW v4（`.raw`，单轴 θ–2θ）、Rigaku SmartLab `.rasx`、PANalytical `.xrdml`、ASCII 导出（`.xy`、`.xye`、`.ras`、`.uxd`） |
| **XPS** | 表面分析 | SPECS SpecsLab 2 XML、VAMAS / ISO 14976（`.vms`） |
| **NMR 与 EPR** | 时域与处理后谱，含目录型数据集 | Bruker TopSpin（`.d/`）、JEOL Delta JDF（`.jdf`，1D FID）、Agilent/Varian（`fid` + `procpar`）、Bruker BES3T / ESP |
| **成像** | 高光谱立方体与整景，读成单条 3 维信号 | ENVI 立方体（`.img`/`.dat` + `.hdr`）、ERDAS LAN |
| **质谱** | 开放质谱数据 | mzML（MS1）；ANDI/MS 已识别但拒绝 |
| **容器与通用标准** | 科学容器、开放标准、表格兜底 | MATLAB MAT / RData、HDF5、NeXus（NXentry / NXdata）、NetCDF、Parquet、Excel、CSV/TSV、JCAMP-DX、AnIML、Allotrope ASM |

这是一张地图，不是完整清单；精确盘点以支持矩阵为准。

覆盖深度有意不平均，文档也如实说明：Allotrope ASM 只写不读；mzML 目前只覆盖 MS1；MAT v7.3 需要 `hdf5` extra；有的格式覆盖多个固件变体，有的只有一种。逐格式范围、明确缺口与验证程度见 [docs/capabilities.md](docs/capabilities.md)，字节级说明在 [docs/formats/](docs/formats/)。

## 架构

```mermaid
flowchart TB
    CLIENT["你的代码<br/>Python API 或 CLI"]
    API["core: read_dataset<br/>write_dataset<br/>convert"]
    SNIFF["core: probe + sniff<br/>容器、魔数、<br/>detector、扩展名"]
    REG["core: 注册表<br/>entry points: spectra_io.formats"]
    STD["plugin: 开放标准<br/>JCAMP-DX、CSV、<br/>AnIML、ASM"]
    VENDOR["plugin: 厂商 reader<br/>Bruker、Thermo、<br/>Renishaw 等"]
    HEAVY["plugin: 重容器<br/>HDF5、NetCDF、<br/>Parquet、Excel"]
    MODEL["Dataset 契约<br/>Signal、Metadata、Provenance"]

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

依赖方向是硬约束：`spectra-io → spectra-io-cli → 插件 → spectra-io-core → numpy`。元包只做聚合；核心不认识任何厂商；插件之间不互相 import；共用解析代码上移到 core。JASCO、Agilent、Shimadzu 等共用的 OLE2 复合文档由 core 自带的 reader 解析，不引入第三方依赖。

源码树按厂商组织，便于查找（`packages/formats/bruker/opus`）；发行边界按格式拆分（`spectra-io-bruker-opus`）。目录树服务于人，包边界服务于 pip。

## 插件模型

插件就是一个从包中导出的 `FormatPlugin`：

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

包声明 entry point，核心只需要知道这些：

```toml
[project.entry-points."spectra_io.formats"]
spectra_io_thermo_omnic = "spectra_io_thermo_omnic:plugin"
```

检测基于证据，而不是猜扩展名：

- `magic` 是格式特有的签名；通用容器签名绝不能放在这里。
- `container` 是前提，例如 `"ole2"`。很多厂商共用同一种容器，所以容器本身不足以认领格式。
- `detector` 检查文件内容与后缀，用于区分共享 `.csv` 或 `.txt` 扩展名的格式。
- `priority` 只在证据分数相同时决胜，不会压过更强的内容证据。证据确实并列时抛 `AmbiguousFormatError`，而不是悄悄选一个 reader。

认得出但有意不支持的格式走独立的 `spectra_io.rejections` entry-point 组，抛出带原因和导出建议的 `KnownButRejectedError`——例如 WiTec `.wip`、ANDI/MS NetCDF，以及 MS1 以上的 mzML。它们不伪装成插件，也不会出现在支持矩阵里。

完整契约、注册测试和 `PRIORITY_*` 常量见 [docs/architecture/plugin-model.md](docs/architecture/plugin-model.md)。

## 验证与样本策略

仓库不提交任何厂商样本文件。验证由三层组成，另有一层可选本地样本：

| 层 | 位置 | 是否入库 | 用途 |
|---|---|---|---|
| 合成样本 | `tools/fixtures-gen/` → `tests/fixtures/` | 是 | 按格式规格逐字节构造，确定、可复现 |
| 公开语料 | `tests/corpus/public/` | 是，附 `PROVENANCE.json` | 许可允许再分发的真实/公开样本 |
| 外部清单 | `tests/corpus/external/` | 只提交清单 | 不能入库的样本，记录来源、许可与 SHA-256 |
| 本地厂商文件 | `tests/fixtures/local/`（已 gitignore） | 否 | 你自己的仪器文件，通过 `SPECTRA_IO_LOCAL_FIXTURES` 运行 |

公开语料逐文件校验 SHA-256，外部清单目录会被检查不得夹带载荷。[样本政策](docs/contributing/fixtures-policy.md)写明规则，包括“代码许可 ≠ 样本许可”这一条。

CI 在 Python 3.10–3.13 上运行 conformance 测试，用 Ruff 做 lint 与格式检查，验证插件脚手架，并在生成的支持矩阵过期时失败。conformance 测试覆盖插件契约、entry-point 注册与语料 provenance。

需要准确理解这些测试证明了什么：当前验证基线是依据同一份规格说明生成的合成样本，[docs/capabilities.md](docs/capabilities.md) 标注了每种格式的验证程度。reader 通过合成样本，说明实现与生成器内部一致、代码路径被覆盖，不等于已用真实仪器文件独立验证，也不等于对所有固件与软件版本都成立。真实仪器文件除非许可明确允许再分发，否则只留在本地。

## 贡献

最有价值的贡献是新增一个格式插件。

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run pytest

uv run python tools/new-plugin.py --vendor acme --format acm
```

脚手架会生成插件包、样本生成器、格式文档和测试骨架；之后只需填写 `constants.py` 与 `reader.py`。workspace 通配符会安装新包，entry point 会让核心自动发现它。

底线规则：代码只用 MIT 或 Apache-2.0；不提交厂商样本；每个非显然的偏移都记录来源与置信度；核心保持厂商中立；新插件必须带合成样本、断言测试和支持矩阵一行。先读 [CONTRIBUTING.md](CONTRIBUTING.md)，再读 [docs/contributing/adding-a-format.md](docs/contributing/adding-a-format.md)、[docs/contributing/independent-implementation.md](docs/contributing/independent-implementation.md) 与 [docs/provenance.md](docs/provenance.md)。

报 bug 时请写明格式、产出该文件的厂商软件版本，以及最小复现步骤。不要在公开 issue 中附上保密的厂商数据。

## 许可证

MIT，见 [LICENSE](LICENSE)。独立实现声明见 [NOTICE](NOTICE)。厂商与产品名称归各自所有者所有；spectra-io 与任何厂商均无隶属或背书关系。

## 引用

如果在学术工作中使用 spectra-io，请引用本仓库。目前尚未分配 DOI；`version` 字段请写实际使用的版本。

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
