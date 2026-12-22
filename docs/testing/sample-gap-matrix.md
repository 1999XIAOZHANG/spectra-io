# 样本缺口矩阵

本文件记录**每个格式当前有没有真实样本、从哪里能拿到、许可风险是什么**。
它只描述证据，不改读取器；格式的验证级别仍以
[formats/evidence.json](../formats/evidence.json) 为唯一真源，级别定义见
[tests/corpus/README.md](../../tests/corpus/README.md)。

数据快照：2026-12-22。72 个已实现格式里，`real-l2` 5 个、`known-gap` 1 个、
`external` 3 个、`synthetic` 63 个（含 1.7 两个尚未实现键的候选族）。

## 1. 1.7 候选族（本轮重点）

| 格式键 / 候选键 | 厂商 | 扩展名 | 当前等级 | 有真实样本？ | 可获取渠道 | 许可风险 | 下一步 |
|---|---|---|---|---|---|---|---|
| `ocean-optics-text` | Ocean Optics / Ocean Insight | `.txt` `.csv` `.jaz` `.jazirrad` `.transmission` | **real-l2** | 是：SpectraSuite 两列文本（USB4000） | Zenodo 4775897（DOI 10.5281/zenodo.4775897，CC-BY-4.0，1805 个文件） | 低：记录级 CC-BY-4.0，需保留署名 | 已入库 `tests/corpus/public/samples/zenodo-4775897-paao/R01342.txt`；补 Jaz/`.jazirrad`/CRAIC 的第二来源 |
| `ocean-optics-text`（QE Pro 变体） | Ocean Optics | 同上 / OceanView `.txt` | **缺样本** | 否 | 需 OceanView 导出或厂商样机；公开库里未检索到 QE Pro 原生或 ASCII 文件 | 未知；厂商示例数据通常没有再分发许可 | 向用户/厂商要一份 QE Pro 的 `>>>>>Begin … Data<<<<<` 导出 + 同次 `.ProcSpec` |
| `ocean-optics-text`（Maya / Apex 变体） | Ocean Optics | 同上 | **缺样本** | 否（仅有处理后两列表，不是 SpectraSuite 导出） | Zenodo 21708841 用 Maya2000 Pro 采集，但 87 个成员只有 55 个 `.txt` 与 7 张图，`.txt` 头部无 banner（本轮逐文件扫过） | 该记录 CC-BY-4.0，可用但不是本格式字节 | 需要 OceanView 原生导出；Maya2000 Pro 用户提供一次反射/透过测量即可 |
| `ocean-optics-procspec` | Ocean Optics | `.procspec` | **external** | 是（GPL 载荷，未入库） | lightr R 包 testdata：`inst/testdata/procspec_files/OceanOptics_Linux.ProcSpec` | 高：包许可 GPL (>=2)，样本无独立数据许可 | 见下方「真实缺口」；等 reader 支持子元素数组后改为 `known-gap`，许可不变则永远不入库 |
| `agilent-openlab-cds`（候选键，未实现） | Agilent | `.dx`（配合 `.rx`、`.rslt`） | **缺插件 + 缺样本** | 否 | OpenLab CDS 把每次进样的原始数据写成 `.dx`；`.dx` 是 ZIP 容器，内含 ACAML XML | 高：厂商原始文件，默认不可再分发；公开数据集里的 OpenLab 都是 CSV 导出，没有 `.dx` 载荷 | 先定 1.7 是否做该键；样本只能来自用户/厂商授权导出 |
| `bruker-xrf-bcf`（候选键，未实现） | Bruker（ESPRIT / Quantax） | `.bcf` | **缺插件（样本已就绪）** | 是：CC-BY-4.0 的 11 个真实 `.bcf` | Zenodo 8403583（5 个，4.7–10.5 MB）、Zenodo 7530292（6 个，29–99 MB） | 低：记录级 CC-BY-4.0；但载荷 4.7 MB 起，进 public 需先确认体积上限 | 插件落地当天即可入 public：最小样本 `FigS3_merrillite_context.bcf`，sha256 见 §3 |
| `agilent-chemstation`（相邻，对照） | Agilent | `.ch` `.uv`；`.D/` 目录 | synthetic | 否 | 与 OpenLab 同源的 `.D` 导出；公开数据集多以 CSV 发布 | 中：`.D` 属厂商原始文件 | 与 `.dx` 一起谈授权，优先要「同一次进样的 `.D` + CSV」用于对拍 |

### 真实缺口：SpectraSuite 1.x 的 `.ProcSpec`

`OceanOptics_Linux.ProcSpec`（160 571 字节，ZIP 成员 `ps_0.xml` 806 KB、
`OOISignatures.xml`、`OOIVersion.txt`）是真实 SpectraSuite 导出，3648 像素、
176.36–893.69 nm。当前读取结果：

```text
FormatError: the .ProcSpec XML holds no channelWavelengths array
```

原因是布局差异，不是许可问题：该文件把数值写成子元素

```xml
<channelWavelengths><double>176.3604183</double>…</channelWavelengths>
```

而读取器只取该元素的空白分隔文本；同一文件里还有两处
`<channelWavelengths reference="…"/>` 空引用。这条缺口已如实写进
[formats/ocean-optics/procspec.md](../formats/ocean-optics/procspec.md)，
本轮**没有**改 reader。

## 2. 全库现状（按厂商）

`real-l2`：`bruker-topspin`、`netcdf`、`ocean-optics-text`、`raman-open-database`、
`spectral-table`。
`known-gap`：`jcamp-dx`（Bruker NTUPLES 导出）。
`external`：`matlab`、`mzml`、`ocean-optics-procspec`。

其余 63 个格式只有合成样本，按厂商归并（渠道未逐条调研，按
[sample-roadmap.md](sample-roadmap.md) 的 Top 10 顺序推进）：

| 厂商 / 标准 | 只有合成样本的格式键 |
|---|---|
| ASD | `asd` |
| ASTM E13 / IUPAC | `animl` |
| Agilent、Agilent/Varian、Varian / Agilent | `agilent-chemstation`、`agilent-uvprobe`、`agilent-varian-nmr`、`agilent-cary` |
| Allotrope Foundation | `allotrope-adf`、`allotrope-asm` |
| Avantes | `avantes-ascii`、`avantes-binary` |
| Bruker、Bruker AXS | `bruker-bes3t`、`bruker-dpt`、`bruker-opus`、`bruker-brml`、`bruker-xrd-raw` |
| BUCHI | `buchi-nircal` |
| CAMO / The Unscrambler | `unscrambler` |
| Consumer Physics | `scio` |
| Digital Surf | `digitalsurf` |
| EMSA / MAS | `emsa-msa` |
| ENVI、ENVI / ERDAS | `envi-sli`、`envi-cube` |
| FGI | `fgi-hdf5-xml` |
| FOSS、FOSS NIRSystems | `foss-nsas-da`、`foss-winisi`、`foss-winisi-text` |
| Felix Instruments | `felix-f750` |
| Hamamatsu | `hamamatsu-img` |
| Horiba | `horiba-l6m`、`horiba-labspec` |
| JASCO | `jasco-jws` |
| JEOL | `jeol-jdf` |
| Metrohm | `metrohm-vision` |
| PANalytical | `xrdml` |
| PerkinElmer | `perkinelmer-sp` |
| OpenSpecy (R) | `openspecy-rds` |
| PP Systems | `pp-systems-unispec` |
| Renishaw | `renishaw-wdf` |
| Rigaku | `rigaku-rasx` |
| SPECS | `specs-xml` |
| Shimadzu | `shimadzu-native`、`shimadzu-uvprobe` |
| Si-Ware | `siware-neospectra`、`siware-api` |
| Solar Light / YES | `mfr-sun-photometer`、`microtops-sun-photometer` |
| Spectra Vista / GER | `svc-ger-sig` |
| Spectral Evolution | `spectral-evolution-sed` |
| Teledyne Princeton Instruments | `trivista-tvf` |
| Thermo Fisher | `thermo-grams`、`thermo-omnic` |
| USGS | `usgs-aref` |
| VAMAS / ISO 14976 | `vamas-xps` |
| VIAVI | `viavi-micronir-csv`、`viavi-micronir-sam` |
| 通用容器 / 开放标准 | `csv`、`excel`、`hdf5`、`nexus`、`npy`、`parquet`、`spectral-matrix`、`xrd-ascii` |

## 3. 已核验、但暂时进不了语料清单的载荷

这些文件许可允许再分发，但对应格式键还不存在；`tests/corpus/public/PROVENANCE.json`
要求 `format` 是已注册键，`tests/corpus/external/manifest.json` 要求该键在
`evidence.json` 里，所以它们先记在这里，插件落地后原样搬进清单。

### Bruker `.bcf`（CC-BY-4.0，可进 public）

| 字段 | 值 |
|---|---|
| 来源 | <https://zenodo.org/records/8403583>（DOI 10.5281/zenodo.8403583） |
| 文件 | `FigS3_merrillite_context.bcf` |
| 大小 | 4 755 736 字节 |
| sha256 | `4212213188f9b67bcd6458cc19d1cd2e59c7616fcc2cc6227a1ad39721980d22` |
| 校验 | 与 Zenodo 记录的 md5 `5a525949caecfeb391246fadd4aef92d` 一致（已本地复算） |
| 许可 / 署名 | CC-BY-4.0；Burgess, Cymes, Stoud 等，Zenodo 8403583 |
| 备注 | BCF 头部 `AAMVHFSS…`，自定义容器；同一记录另有 4 个 `.bcf`（6.9–10.5 MB）。第二来源：Zenodo 7530292（6 个，29–99 MB，同为 CC-BY-4.0） |
| 阻塞 | 无插件键；4.7 MB 远大于现有 public 样本（当前最大 496 KB，NetCDF-4），入库前需确认单文件体积上限，否则先走 external |

BCF 是 Bruker ESPRIT/Quantax 的 hypermap 容器（EDS 谱图立方），micro-XRF 也用同一容器；
1.7 若要把它当「XRF」，需要先明确读的是 EDS 谱图还是 XRF 谱图，否则契约会含糊。

### Agilent OpenLab CDS `.dx`

| 项 | 结论 |
|---|---|
| 结构 | 每次进样一个 `.dx`（原始数据）+ 一个 `.rx`（结果），放在 `.rslt`/`.sirslt` 目录；`.dx` 是 ZIP 容器，内含 ACAML XML |
| 公开载荷 | **未找到**任何许可清晰、可直接下载的 `.dx`；公开数据集（Zenodo 18171885、18219734 等）都是 OpenLab 的 CSV 导出 |
| 许可风险 | 高：厂商原始文件，默认不可再分发 |
| 额外风险 | 扩展名与 `jcamp-dx` 冲突：`jcamp-dx` 已声明 `.dx`，但靠 `##TITLE`/`##XYDATA` 魔数识别，OpenLab `.dx`（ZIP）不会被误认；新增键时仍要在嗅探上把两者分开测 |
| 下一步 | 向用户或厂商索取一份授权 `.dx`（可只留本地，走 `SPECTRA_IO_LOCAL_FIXTURES`）＋ 同次 CSV 用于对拍 |

## 4. 维护约定

- 本表只写**已核验**的来源、许可或明确的「缺样本」；不写「大概有」。
- 新样本入库走 [sample-roadmap.md](sample-roadmap.md) 的流程；`expect` 数值必须来自实际读取。
- 格式键落地或样本状态变化时，同一提交里同步本表、
  [formats/evidence.json](../formats/evidence.json) 与 `tests/corpus/`。
