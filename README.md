# spectra-io

**厂商无关的光谱/仪器数据读写层。**

一个 API 读懂各仪器厂商的私有二进制格式，读出来都是同一个 `Dataset` 对象。

> 状态：**v0.1.0**，数据接口与插件契约已稳定，API 仍可能小幅演进。
>
> 仓库：<https://github.com/1999XIAOZHANG/spectra-io>（MIT）。

## 独立实现

这是一个**从零实现的独立开源库**，不是任何现有库的整合、封装或再发行。
我们阅读公开的格式说明与开源实现来交叉验证**文件格式的客观事实**（魔数、
字段偏移、类型码、端序），但**不复制任何人的代码**。

- 每条格式断言的出处与置信度都记在 [docs/provenance.md](docs/provenance.md)；
- 写新插件的方法见 [docs/contributing/independent-implementation.md](docs/contributing/independent-implementation.md)；
- 默认运行时第三方依赖只有 **numpy**；可选能力走插件 extras（Excel 的 openpyxl）。

## 设计要点

- **源码树按厂商分组**：找 Bruker 的代码只需要看 `packages/formats/bruker/`。
- **每个格式一个独立发行包**：`pip install spectra-io-thermo-grams`，版本独立演进。
- **厂商合集包**：`pip install spectra-io-thermo` 一次装齐该厂商全部格式。
- **插件发现用 entry points**：第三方可以自己发格式包，核心代码一行不改。
- **core 不含任何厂商知识**：core 只认 `Dataset`、魔数、扩展名。
- **合成样本**：仓库不存放任何厂商原始样本，测试数据由生成器造。

## 安装

```bash
pip install spectra-io                 # 核心：模型 + 注册表 + 嗅探 + API
pip install spectra-io-jcamp-dx        # 单个格式插件
pip install spectra-io-thermo          # 厂商合集（grams + omnic）
```

## 快速上手

```python
from spectra_io import read_dataset, convert

ds = read_dataset("sample.spc")  # 自动识别格式
print(ds.x.unit, ds.x.size)  # 坐标轴单位与点数
print(ds.y.shape)  # (n,) 或 (n, n_series)
print(ds.metadata.get_path("acq.method"))

convert("sample.spc", "sample.jdx")  # 转成 JCAMP-DX
```

## 已支持的格式

| 格式 | 厂商 | 扩展名 | 读 | 写 | 插件 |
|---|---|---|---|---|---|
| JCAMP-DX | 开放标准 | .jdx .dx | ✅ | ✅ | `spectra-io-jcamp-dx` |
| CSV/TSV | 开放标准 | .csv .tsv .txt | ✅ | ✅ | `spectra-io-csv` |
| Bruker OPUS | Bruker | .0 .1 .2 ... | ✅ | — | `spectra-io-bruker-opus` |
| Thermo GRAMS | Thermo Fisher | .spc .spn | ✅ | ✅ | `spectra-io-thermo-grams` |
| Thermo OMNIC | Thermo Fisher | .spa .spg .srs | ✅ | — | `spectra-io-thermo-omnic` |
| PerkinElmer | PerkinElmer | .sp | ✅ | — | `spectra-io-perkinelmer-sp` |
| JASCO | JASCO | .jws | ✅ | — | `spectra-io-jasco-jws` |
| Renishaw WDF | Renishaw | .wdf | ✅ | — | `spectra-io-renishaw-wdf` |
| Agilent UV-Probe | Agilent | .kin | ✅ | — | `spectra-io-agilent-uvprobe` |
| 轴优先光谱表格 | 通用 | .csv .tsv .txt .dat .asc | ✅ | — | `spectra-io-spectral-table` |
| Spectral Evolution | Spectral Evolution | .sed | ✅ | — | `spectra-io-spectral-evolution-sed` |
| Consumer Physics SCiO | Consumer Physics | .csv | ✅ | — | `spectra-io-scio` |
| NumPy | NumPy | .npy | ✅ | ✅ | `spectra-io-npy` |
| Bruker OPUS DPT | Bruker | .dpt | ✅ | — | `spectra-io-bruker-dpt` |
| EMSA/MAS MSA | EMSA/MAS | .msa | ✅ | — | `spectra-io-emsa-msa` |
| Avantes ASCII | Avantes | .ttt .trt .irr .txt | ✅ | — | `spectra-io-avantes-ascii` |
| Horiba LabSpec | Horiba | .txt .dat | ✅ | — | `spectra-io-horiba-labspec` |
| USGS AREF | USGS | .txt .asc | ✅ | — | `spectra-io-usgs-aref` |
| Shimadzu UVProbe | Shimadzu | .txt | ✅ | — | `spectra-io-shimadzu-uvprobe` |
| ENVI 光谱库 | ENVI | .sli | ✅ | — | `spectra-io-envi-sli` |
| MATLAB MAT v5/v7/v7.3 + RData | MathWorks / R | .mat .rdata .rda | ✅ | — | `spectra-io-matlab` |
| HDF5 | HDF Group / vendor-neutral | .h5 .hdf5 .hdf .he5 | ✅ | — | `spectra-io-hdf5` |
| NetCDF classic / NC4 | vendor-neutral | .nc .nc4 .cdf .netcdf | ✅ | — | `spectra-io-netcdf` |
| Parquet | Apache / generic | .parquet .pq | ✅ | — | `spectra-io-parquet` |
| BUCHI NIRCal | BUCHI | .nir | ✅ | — | `spectra-io-buchi-nircal` |
| ASD FieldSpec | ASD / Malvern | .asd | ✅ | — | `spectra-io-asd` |
| Excel XLSX | Microsoft | .xlsx .xlsm | ✅ | — | `spectra-io-excel` |
| Princeton TriVista TVF | Teledyne Princeton Instruments | .tvf | ✅ | — | `spectra-io-trivista-tvf` |
| Raman Open Database | Raman Open Database | .rod .txt | ✅ | — | `spectra-io-raman-open-database` |
| OpenSpecy `.rds` | OpenSpecy (R) | .rds .RDS | ✅ | — | `spectra-io-openspecy-rds` |
| Allotrope ASM JSON | Allotrope Foundation | .asm.json .json | — | ✅ | `spectra-io-allotrope-asm` |
| Allotrope ADF | Allotrope Foundation | .adf | ✅ | — | `spectra-io-allotrope-adf` |
| DigitalSurf SUR / PRO | Digital Surf | .sur .pro | ✅ | — | `spectra-io-digitalsurf` |
| FGI XML + HDF5 | FGI | .xml + .h5/.hdf5 | ✅ | — | `spectra-io-fgi-hdf5-xml` |
| Hamamatsu HPD-TA IMG | Hamamatsu | .img | ✅ | — | `spectra-io-hamamatsu-img` |
| AnIML XML | ASTM E13 / IUPAC | .animl | ✅ | — | `spectra-io-animl` |
| mzML (MS1) | HUPO PSI | .mzml | ✅ | — | `spectra-io-mzml` |
| FOSS WinISI 文本 | FOSS | .txt .csv | ✅ | — | `spectra-io-foss-winisi-text` |
| 光谱矩阵导出 | 通用 / Foss / Metrohm / VIAVI | .csv .txt | ✅ | — | `spectra-io-spectral-matrix` |
| VIAVI MicroNIR CSV | VIAVI | .csv | ✅ | — | `spectra-io-viavi-micronir-csv` |
| SVC / GER SIG | Spectra Vista / GER | .sig | ✅ | — | `spectra-io-svc-ger-sig` |
| Si-Ware NeoSpectra | Si-Ware | .csv | ✅ | — | `spectra-io-siware-neospectra` |
| Metrohm Vision | Metrohm | .csv | ✅ | — | `spectra-io-metrohm-vision` |
| Felix F-750 | Felix Instruments | .csv | ✅ | — | `spectra-io-felix-f750` |
| Si-Ware API | Spectro / Si-Ware | .json .csv | ✅ | — | `spectra-io-siware-api` |
| MFR 太阳光度计 | Solar Light | .out .csv | ✅ | — | `spectra-io-mfr-sun-photometer` |
| Microtops 太阳光度计 | Solar Light | .txt .csv .lev10 .lev15 .lev20 | ✅ | — | `spectra-io-microtops-sun-photometer` |
| Unscrambler CSV | CAMO | .csv | ✅ | — | `spectra-io-unscrambler` |
| Ocean Optics 文本 | Ocean Optics | .txt .csv .jaz .jazirrad .transmission | ✅ | — | `spectra-io-ocean-optics-text` |
| Avantes 二进制 | Avantes | .trm .abs .roh .drk .ref .raw8 .irr8 ... | ✅ | — | `spectra-io-avantes-binary` |
| FOSS WinISI 原生 | FOSS | .nir .cal | ✅ | — | `spectra-io-foss-winisi` |
| FOSS NSAS DA/CN | FOSS | .da (.cn) | ✅ | — | `spectra-io-foss-nsas-da` |
| PP Systems UniSpec | PP Systems | .spt .spu | ✅ | — | `spectra-io-pp-systems-unispec` |
| Ocean Optics ProcSpec | Ocean Optics | .procspec | ✅ | — | `spectra-io-ocean-optics-procspec` |
| Shimadzu UVProbe 原生 | Shimadzu | .spc | ✅ | — | `spectra-io-shimadzu-native` |
| Horiba LabSpec 6 L6M | Horiba | .l6m | ✅ | — | `spectra-io-horiba-l6m` |

Excel 读取需要可选依赖：`pip install "spectra-io-excel[xlsx]"`。
MAT v7.3 需要 `spectra-io-matlab[hdf5]`；HDF5 / NetCDF-4 / ADF / FGI 需要
`hdf5` extra；Parquet 需要 `spectra-io-parquet[parquet]`。
Allotrope ASM 只写不读；mzML 只读 MS1，MS2 及更高等级会被明确拒绝并给出导出建议。

支持矩阵由 `tools/support-matrix/generate.py` 自动生成到
[docs/formats/README.md](docs/formats/README.md)。

**实际能解析到什么程度**（逐格式的变体覆盖、明确不支持的部分、验证程度）见
[docs/capabilities.md](docs/capabilities.md)。每个格式的字节级规格与置信度见
`docs/formats/`，来源见 [docs/provenance.md](docs/provenance.md)，
参考实现调研见 [docs/research/reference-projects.md](docs/research/reference-projects.md)。

## 仓库结构

```
spectra-io/
├─ packages/
│  ├─ core/                      → spectra-io            模型/注册表/嗅探/API
│  ├─ cli/                       → spectra-io-cli        命令行
│  └─ formats/                   厂商 → 格式（56 个独立插件）
│     ├─ standards/{csv,jcamp-dx,npy,spectral-table,excel}/
│     ├─ bruker/{opus,dpt}/
│     ├─ thermo/{grams,omnic}/
│     ├─ perkinelmer/sp/
│     ├─ jasco/jws/
│     ├─ renishaw/wdf/
│     ├─ agilent/uvprobe/
│     ├─ shimadzu/uvprobe/
│     ├─ horiba/labspec/
│     ├─ avantes/ascii/
│     ├─ spectral-evolution/sed/
│     ├─ consumer-physics/scio/
│     ├─ emsa/msa/
│     ├─ envi/sli/
│     ├─ usgs/aref/
│     ├─ mathworks/mat/
│     ├─ buchi/nircal/
│     └─ asd/fieldspec/
├─ packages/bundles/thermo/       → spectra-io-thermo    厂商合集（无代码）
├─ tools/                        → fixtures-gen / new-plugin / support-matrix
├─ tests/                        → conformance 跨插件一致性
└─ docs/                         → 架构 / 格式规格 / 能力清单 / 调研 / 贡献指南
```

## 加一个格式

```bash
python tools/new-plugin.py --vendor acme --format acm
```

脚手架会生成包骨架、合成样本生成器骨架、格式文档骨架和测试骨架，然后你只需要填
`constants.py` 和 `reader.py`。完整流程见
[docs/contributing/adding-a-format.md](docs/contributing/adding-a-format.md)。

## 开发

```bash
uv sync --all-packages
uv run pytest
uv run spectra-io formats
```

## 依赖

**默认安装只依赖 numpy**（核心与全部插件），没有其它第三方包；Excel 通过
`spectra-io-excel[xlsx]` 可选安装 openpyxl。
连 OLE2 复合文档（JASCO .jws 用）都是我们自己实现的，见
§packages/core/src/spectra_io/ole.py§。

这样整个库可以直接嵌进闭源商业工具，供应链也小到可以逐行审。
这条约束由 §tests/conformance/test_plugin_contract.py§ 里的测试守着：
任何新引入的第三方运行时依赖都会让 CI 失败。

开发依赖只有 pytest 与 ruff。

## 合规

各厂商格式均为专有格式。本项目只做**格式互操作**：不分发厂商样本文件、不捆绑厂商
SDK 代码、不模拟厂商软件。样本合规政策见
[docs/contributing/fixtures-policy.md](docs/contributing/fixtures-policy.md)。

## 许可

MIT，见 [LICENSE](LICENSE)；独立实现声明见 [NOTICE](NOTICE)。