# nirs4all-formats 基线对齐方案

> 调研日期：2026-12-18。基线仓库 `main` 分支（PyPI 0.5.0，2026-12-10 发布）。
> 方法：直接读仓库 `docs/SUPPORTED_FORMATS.md`（不是二手目录）、`CITATION.cff`、PyPI JSON、GitHub 仓库页与 commits.atom、Crossref。
> 目的：把「它支持的我们先全部支持」变成可核对的清单与顺序。**不改代码**。

---

## 0. 结论先行

1. **基线不是「66 项」，是 63 行 / 251 个变体 / 158 个已验证变体**。其中只有 **19 行**做到了「全部变体已验证」，其余是部分变体、规划中或阻塞。用「行」对齐会漏掉 60% 的工作量，**对齐口径必须是「已验证变体」**。
2. **它真正能读出数据的只有 54 行**：56 行有已验证变体，但要减去 2 行「检测并拒绝」（ANDI/MS、mzML），另有 1 行 fNIRS 它自己标 out of scope、6 行 Sourcing（没有可用 reader：Perten DA、ASD calibration、PP Systems DC/SC、Allotrope ADF、MODTRAN）。**这 6 行我们可以直接做到超越它**。
3. **我们现状：完整 11 行、部分 11 行、完全未覆盖 32 行**（按它 54 行可读基线算）。也就是说，按扩展名我们已覆盖 22 行，但按变体只完整覆盖 11 行——`avantes` 两个二进制行我们其实**一行都没覆盖**（我们只有 ASCII）。
4. **它自己也把重格式放在可选特性后面**：HDF5 / MATLAB / Parquet / OpenSpecy 分别由 `fmt-hdf5`、`fmt-matlab`、`fmt-parquet`、`fmt-openspecy` 开关控制，默认 Rust 全开、WASM 只开前三个。这是我们 D1「核心 numpy-only + 可选 extras」最有力的外部先例。
5. **单点依赖风险很高**：近 20 次提交 17 次来自 GBeurier、3 次 dependabot；27 个版本、7 个月从 0.1.0 到 0.5.0。它的覆盖面是「一人 + 快速迭代」堆出来的，**变体深度不等于稳定性**，这正是我们「单格式深度 + 真实样本验证」的切入点。
6. 它是 2026-05-20 创建的新项目，**没有 formats 专属论文**；引用要求指向 `CITATION.cff`，生态论文是 nirs4all 主包的 Chemolab 2026（作者 Beurier、Rouan、Cornet）。

---

## 1. 发起者与来源核实

| 项 | 结论 | 可核查来源 | 置信度 |
|---|---|---|---|
| GitHub owner | `GBeurier`（个人账号，非组织） | https://github.com/GBeurier/nirs4all-formats | 已核实 |
| 主要作者 / 维护者 | **Gregory Beurier**（近 20 次提交中 17 次；其余 3 次为 dependabot） | `commits.atom` 作者统计 | 已核实 |
| 邮箱 | `gregory.beurier@cirad.fr`（PyPI `author_email`）；`CITATION.cff` 写作 `beurier@cirad.fr` | PyPI JSON；`CITATION.cff` | 已核实，两处不一致（可忽略） |
| 所属机构 | **CIRAD**（法国农业研究国际合作中心），**UMR AGAP** 研究所，**PHENOMEN** 团队；项目联系邮箱 `nirs4all@cirad.fr` | https://nirs4all.org/（页脚署名 + 团队链接）；`CITATION.cff` 的 `affiliation: CIRAD` | 已核实 |
| 仓库创建时间 | **2026-05-20T00:16:04Z** | 仓库页 `createdAt` | 已核实 |
| 首次 PyPI 发布 | **0.1.0，2026-06-11** | https://pypi.org/pypi/nirs4all-formats/json（releases upload_time） | 已核实 |
| 当前版本 / 发布节奏 | 0.5.0（2026-12-10），**27 个版本 / 约 7 个月** | 同上 | 已核实 |
| 仓库热度 | 26★ / 0 fork / 最近提交 2026-12-10 | 仓库页 | 已核实 |
| PyPI 元数据 | `requires_python >=3.10`；必装仅 `numpy>=1.24,<2.5`；extras：`pandas`、`sklearn`、`torch`、`dev` | PyPI JSON | 已核实 |
| 许可证 | **CeCILL-2.1 OR AGPL-3.0-or-later**（双许可）；PyPI 的 `license` 字段为空、`classifiers` 为空 | `CITATION.cff`；README「License」段 | 已核实（PyPI 元数据缺许可字段，是它的疏漏） |
| 引用 | `CITATION.cff`：标题 `nirs4all-formats`，作者 Gregory Beurier（CIRAD），version 字段停在 `0.3.1`（已落后于 0.5.0），授权要求引用软件本身 | `CITATION.cff` | 已核实 |
| 关联论文 | **formats 无独立论文**。生态论文：*nirs4all: Canonical, content-addressed workflows for reproducible near-infrared calibration*，Chemometrics and Intelligent Laboratory Systems，2026-12，作者 Gregory Beurier、Lauriane Rouan、Denis Cornet，DOI `10.1016/j.chemolab.2026.105880` | Crossref `api.crossref.org/works/10.1016/j.chemolab.2026.105880` | 已核实（该论文讲工作流，**不涵盖格式解析**） |
| 生态仓库 | `nirs4all`（预测/建模）、`nirs4all-studio`（桌面端，AGPL-3.0）、`nirs4all-r`（R 包）、CRAN `nirs4alldatasets` | https://nirs4all.org/ | 已核实 |

**不确定项（不猜）**：
- 是否有 CIRAD 之外的机构或企业参与资助/维护：未找到公开说明。
- `nirs4all-formats` 是否已被 `nirs4all` 主包作为默认 I/O 依赖：未核实（两者版本线独立）。
- 26★ 的统计是否包含迁移前历史仓库（若有）：未核实。

---

## 2. nirs4all 的实际支持面（来自 `docs/SUPPORTED_FORMATS.md`）

| 指标 | 数值 |
|---|---|
| 目录行数（families/profiles） | **63** |
| 追踪的变体总数 | **251** |
| 已验证变体（validated） | **158** |
| 部分验证（partial） | 19 |
| 规划中（planned） | 18 |
| 阻塞（blocked） | 56 |
| 至少有 1 个已验证变体的行 | **56** |
| 全部变体均验证的行 | **19** |
| 按成熟度分行 | Supported 27 / Scoped 16 / Adjacent 10 / Sourcing 6 / Partial 3 / Out of scope 1 |
| 真正能读出数据的行 | **54**（56 − 2 行「检测并拒绝」） |
| 可选特性开关 | `fmt-hdf5`、`fmt-matlab`、`fmt-parquet`、`fmt-openspecy` |

> 注意「Adjacent」不等于支持：ANDI/MS 与 mzML 是**检测到就明确拒绝**；Horiba / WiTec / Renishaw / DigitalSurf / TriVista / Hamamatsu / Raman Open Database 是「邻近格式、限定范围内解码」。

---

## 3. 逐行映射（63 行 → 我们的 catalogue）

图例：**✅ 完整**（我们覆盖该行的已验证变体）｜**◐ 部分**（扩展名覆盖，变体/模式缺失）｜**○ 未覆盖**｜**—** 不在我们的目录。

| # | nirs4all 行 | 读取方式 | 它的成熟度 | 变体(已验证/总) | 我们 | catalogue 键 / 缺口 |
|---|---|---|---|---|---|---|
| 1 | Foss NIRSystems / WinISI native | 二进制 | Supported | 3✅/4 | ○ | `foss-winisi` 仅文本导出，缺二进制 |
| 2 | Rapitec / FOSS NSAS DA | 二进制 | Scoped | 2✅/2 | ○ | `foss-nsas-da` |
| 3 | Perten DA / Inframatic | 二进制+文本 | Sourcing | 0✅/2 | — | 不在目录（它也没有 reader） |
| 4 | ASD calibration | 二进制 | Sourcing | 0✅/3 | ○ | `asd` 的 `.ILL/.REF/.RAW` 伴随文件 |
| 5 | PP Systems UniSpec DC | 二进制 | Sourcing | 0✅/1 | ○ | `pp-systems-unispec`（它只有合成证据） |
| 6 | PP Systems UniSpec SC | 二进制 | Sourcing | 0✅/1 | ○ | 同上 |
| 7 | Avantes AvaSoft 8 binary | 二进制 | Scoped | 1✅/9 | ○ | **我们只有 ASCII**：`.Raw8/.IRR8/...` 全缺 |
| 8 | Metrohm Vision / Vision Air | 文本/表格 | Scoped | 1✅/3 | ○ | `metrohm-vision` |
| 9 | Spectro Inc. SiWare API | JSON/文本 | Partial | 2✅/3 | ○ | `siware-api` |
| 10 | ASD FieldSpec | 二进制 | Supported | 4✅/8 | ○ | `asd`（rev 1/6/7/8） |
| 11 | Avantes AvaSoft 6/7 binary | 二进制 | Scoped | 4✅/5 | ○ | 同 #7 |
| 12 | BUCHI NIRCal | 二进制 | Scoped | 1✅/4 | ○ | `buchi-nircal`（P0） |
| 13 | JCAMP-DX | 文本 | Supported | 5✅/6 | ◐ | `jcamp-dx`：缺 `ASDF`、`NTUPLES`、`XYM/XYIR` |
| 14 | HDF5 NIRS generic | 容器(HDF5) | Scoped | 3✅/4 | ○ | `hdf5`（需 extras） |
| 15 | Si-Ware NeoSpectra | 文本/表格 | Supported | 2✅/3 | ○ | `siware-neospectra` |
| 16 | Spectral Evolution / PSR | 文本 | Supported | 3✅/4 | ✅ | `spectral-evolution-sed` |
| 17 | SVC / GER SIG | 二进制+文本 | Supported | 5✅/6 | ○ | `svc-ger-sig` |
| 18 | VIAVI MicroNIR | 文本+二进制 | Supported | 3✅/4 | ○ | `viavi-micronir`（`.sam` 二进制 + CSV/XLSX） |
| 19 | Allotrope ADF | 容器(HDF5+RDF) | Sourcing | 0✅/4 | ○ | `allotrope-adf`（它也没读通） |
| 20 | Horiba LabSpec / JobinYvon | XML/文本/二进制 | Adjacent | 2✅/5 | ◐ | 我们只有 `.txt/.dat`，缺 XML 与 `.l6m/.l6s` |
| 21 | WiTec WIP/WID | 容器/文本 | Adjacent | 1✅/5 | ○ | `witec-wip`（`.wip` 原生需厂商 SDK） |
| 22 | AnIML | XML | Partial | 2✅/5 | ○ | `animl` |
| 23 | FGI HDF5 + XML | 容器(HDF5)+XML | Scoped | 1✅/2 | ○ | `fgi-hdf5-xml`（需 extras） |
| 24 | Bruker OPUS native | 二进制 | Supported | 2✅/5 | ◐ | 缺 imaging / legacy 变体 |
| 25 | Ocean Optics SpectraSuite/OceanView/Jaz/CRAIC | 文本+二进制 | Supported | 8✅/11 | ○ | `ocean-optics`（11 个变体，最大的单行缺口） |
| 26 | Thermo / Galactic GRAMS SPC | 二进制 | Supported | 3✅/6 | ◐ | 我们 0x4B/4C/4D，缺其余布局 |
| 27 | Thermo Nicolet OMNIC | 二进制(OLE2) | Supported | 3✅/5 | ◐ | 缺 `.srsx` 与部分 `.srs` |
| 28 | Bruker Tango / MPA / Matrix | 二进制 | Scoped | 1✅/3 | ◐ | 走通用 OPUS，缺 Tango/Matrix 专有块 |
| 29 | ENVI / hyperspectral cubes | 二进制+头文件 | Scoped | 3✅/7 | ◐ | 我们有 `.sli` 库，缺 `.dat/.img` 立方体与 `.lan` |
| 30 | JASCO JWS | 二进制(OLE2) | Supported | 4✅/7 | ◐ | 缺 NIR/Raman 布局 |
| 31 | MATLAB MAT/RData | 容器 | Supported | 6✅/7 | ○ | `matlab`（P0；`.RData` 也要） |
| 32 | Unscrambler non-design data | 二进制 | Partial | 1✅/1 | ○ | `unscrambler`（`.00D` rev 35） |
| 33 | OpenSpecy Raman/(FT)IR | 容器(R `.rds`) | Supported | 3✅/3 | ○ | `openspecy`（需 R 序列化解析，非 HDF5） |
| 34 | Perkin Elmer Spectrum / IR | 二进制 | Scoped | 1✅/2 | ◐ | 缺 `.fsm` 成像 |
| 35 | Renishaw WDF | 二进制 | Adjacent | 9✅/12 | ◐ | 单谱/序列可用，缺 map 布局 |
| 36 | Shimadzu UVProbe | 文本 | Scoped | 1✅/2 | ◐ | 文本可用，缺原生 `.spc` |
| 37 | Felix Instruments F-750 | 文本 | Scoped | 1✅/4 | ○ | `felix-f750` |
| 38 | ASM allotrope | JSON | Scoped | 2✅/3 | ○ | `allotrope-asm`（也是我们建议的**写**格式） |
| 39 | Generic NetCDF NIRS | 容器(NetCDF) | Scoped | 3✅/5 | ○ | `netcdf`（需 extras） |
| 40 | MFR Sun Photometer | 文本/NetCDF | Scoped | 2✅/3 | ○ | `sun-photometers` |
| 41 | Microtops Sun Photometer | 文本/NetCDF | Scoped | 2✅/4 | ○ | 同上 |
| 42 | Excel spectral | 表格(XLSX) | Supported | 2✅/3 | ○ | `excel`（P0；只做 XLSX/XLSM） |
| 43 | USGS SPECPR / PRISM / ECOSTRESS text | 文本 | Supported | 3✅/4 | ✅ | `usgs-speclib` |
| 44 | ENVI Spectral Library | 二进制+头文件 | Supported | 2✅/3 | ✅ | `envi-sli` |
| 45 | DigitalSurf MountainsMap | 二进制 | Adjacent | 5✅/5 | ○ | `digitalsurf` |
| 46 | Princeton TriVista TVF | 二进制 | Adjacent | 8✅/8 | ○ | `trivista-tvf` |
| 47 | Foss / WinISI / DS exports | 文本 | Supported | 2✅/2 | ○ | `foss-winisi` 文本部分（低成本先做） |
| 48 | Axis-first tables | 文本 | Supported | 8✅/8 | ✅ | `row-spectral-table` |
| 49 | Delimited spectral tables | 文本 | Supported | 3✅/3 | ✅ | `text-readers-001` |
| 50 | Avantes ASCII | 文本 | Supported | 6✅/6 | ✅ | `avantes`（ASCII 部分） |
| 51 | Bruker OPUS DPT | 文本 | Supported | 1✅/1 | ✅ | `bruker-opus`（DPT） |
| 52 | Consumer Physics SCiO | 文本 | Supported | 3✅/3 | ✅ | `scio-csv` |
| 53 | Spectral matrices | 文本 | Supported | 3✅/3 | ○ | `spectral-matrix`（与 48 相邻，易混） |
| 54 | NumPy | 容器(NPY/NPZ) | Supported | 2✅/2 | ✅ | `numpy`（缺 `.npz`？待核） |
| 55 | Parquet | 容器(Parquet) | Supported | 1✅/1 | ○ | `parquet`（需 extras） |
| 56 | IDL / ENVI text | 文本 | Supported | 1✅/1 | ✅ | `row-spectral-table` |
| 57 | EMSA/MAS MSA | 文本 | Adjacent | 3✅/3 | ✅ | `msa-iso22029` |
| 58 | Hamamatsu HPD-TA IMG | 二进制 | Adjacent | 2✅/2 | ○ | `hamamatsu-img` |
| 59 | MODTRAN albedo | 文本 | Sourcing | 0✅/1 | — | 不在目录（它也没有 reader） |
| 60 | ANDI / NetCDF MS | 容器(NetCDF) | Adjacent | 1✅/1 | ○ | `andi-ms`；它**明确拒绝**，我们做就是超越 |
| 61 | mzML / mzMLb | XML | Adjacent | 1✅/2 | ○ | `mzml`；它**明确拒绝** |
| 62 | fNIRS neuroscience | 容器(HDF5) | Out of scope | 0✅/5 | — | 它划出范围；我们不跟进（无光谱意义） |
| 63 | Raman Open Database | 文本(CIF) | Adjacent | 1✅/1 | ○ | `raman-open-database` |

### 3.1 缺口统计

| 类别 | 行数 | 说明 |
|---|---|---|
| ✅ 完整 | **11** | 全是文本/表格/简单容器：SED、USGS、ENVI SLI、axis-first、delimited、Avantes ASCII、DPT、SCiO、NPY、IDL text、MSA |
| ◐ 部分 | **11** | JCAMP、Horiba、OPUS、SPC、OMNIC、Bruker MPA、ENVI cubes、JASCO、PerkinElmer、Renishaw、Shimadzu |
| ○ 未覆盖但**它能读** | **32** | 真正的缺口 |
| ○ 未覆盖且**它也读不了** | 4 | ASD calibration、PP DC/SC、Allotrope ADF |
| ○ 它「检测并拒绝」 | 2 | ANDI/MS、mzML（对齐=检测+明确拒绝，成本极低） |
| — 不在目录 | 3 | Perten DA、MODTRAN（它也无 reader）、fNIRS（out of scope） |

**对齐工作量 = 11 行变体补齐 + 32 行新建**；另有 6 行（Perten、MODTRAN、ASD cal、PP×2、ADF）它读不了，做了就是**净超越**。

### 3.2 需要修正我们自己的判断（重要）

- `avantes` 标为「已实现」只对 ASCII 成立；nirs4all 的 #7/#11 是**二进制**（`.Raw8/.IRR8/.TRM/.ABS/.ROH/.DRK/.REF`），我们一行都没覆盖。支持矩阵应改为「ASCII ✅ / 二进制 —」。
- `envi-sli` 行同理：我们覆盖**光谱库 `.sli`**，未覆盖**立方体 `.dat/.img`**，Catalogue 的 `erdas-lan` 与立方体是两件事。
- `jcamp-dx` 的「不支持 XYM/XYIR/XINCR」在 nirs4all 是已支持项（它还支持 ASDF、NTUPLES）→ 变体差距是**明确的、可枚举的**。

---

## 4. 对齐清单（按批次，先易后难，先 P0）

### 批次 0：0.2.0 既有 P0（4 行，全部新建）

| 行 | 格式 | 成本 | 参考 | extras |
|---|---|---|---|---|
| 31 | MATLAB MAT v5 + `.RData` | M | MAT 规范；prospectr 的 RData 读取 | v7.3 需 HDF5 |
| 12 | BUCHI NIRCal | M | prospectr `read_nircal()`（MIT） | — |
| 10/4 | ASD FieldSpec rev 1/6/7/8 + calibration | M | pyASDReader（MIT） | — |
| 42 | Excel（XLSX/XLSM） | S | 标准库 zip+xml | — |

### 批次 A：文本/表格类（12 行，成本 S，复用 `spectral-table`/CSV）

顺序：`foss-winisi`(47 文本) → `spectral-matrix`(53) → `viavi-micronir`(18 CSV/XLSX) → `svc-ger-sig`(17) → `siware-neospectra`(15) → `metrohm-vision`(8) → `felix-f750`(37) → `siware-api`(9) → `sun-photometers`(40/41) → `unscrambler`(32) → `ocean-optics`(25 的文本变体)。

理由：这一批全部能落在现有 `spectral-table` + `csv` + 嗅探层上，**不碰数据模型**；做完 12 行，缺口从 32 降到 20。注意 `spectral-matrix` 与 `row-spectral-table` 容易互相抢判，需要负向用例。

### 批次 B：有 MIT 参考的厂商二进制（7 行，成本 M）

`avantes` 二进制（7/11）→ `foss-winisi` 原生（1）→ `foss-nsas-da`(2) → `pp-systems`(5/6) → `ocean-optics` 二进制变体（Jaz/ProcSpec）→ `shimadzu` 原生 `.spc`(36) → `horiba` `.l6m`(20)。

理由：每一行都有 MIT 参照实现（prospectr / pyASDReader / lightr / ccoverstreet/horiba-raman），是「可行度最高的一批私有二进制」。

### 批次 C：容器与标准（7 行，**必须 extras**）

`hdf5`(14) → `netcdf`(39) → `matlab` v7.3 → `fgi-hdf5-xml`(23) → `parquet`(55) → `openspecy`(33) → `allotrope-adf`(19) → `andi-ms`/`mzml` 的检测+拒绝（60/61）。

理由：nirs4all 自己就用 `fmt-hdf5`/`fmt-matlab`/`fmt-parquet`/`fmt-openspecy` 开关控制这一层，**说明「重容器不进核心」是行业共识**，我们的 extras 政策有先例可引。

### 批次 D：长尾二进制与仪器软件格式（8 行，成本 M–L）

`trivista-tvf`(46) → `digitalsurf`(45) → `hamamatsu-img`(58) → `raman-open-database`(63) → `animl`(22) → `allotrope-asm`(38) → `witec-wip`(21，仅 ASCII/MAT 导出) → `mzml`(61，MS1 子集)。

理由：nirs4all 在这一层也大量是 Adjacent/Scoped（TriVista 8/8 但样本少、WiTec 1/5、Hamamatsu 实验性），**投入产出比最低，放到最后**。

### 批次 E（并行）：11 行变体补齐

JCAMP（ASDF/NTUPLES/XYM）→ SPC（6 布局）→ OMNIC（`.srsx`）→ OPUS（imaging/legacy）→ Bruker Tango/Matrix → JASCO（NIR/Raman）→ Renishaw（map）→ ENVI（`.dat/.img` 立方体）→ PerkinElmer（`.fsm`）→ SED（SR 固件）→ Avantes ASCII 边角。

建议与 A/B 批次并行：每做一个新格式，顺手把它相邻的变体补齐，**变体口径才能真正追上 158**。

### 顺序总表

```
0.2.0  → 批次 0（4 行）            → 行覆盖 15/54，变体 ~30/158
0.3.0  → 批次 A（12 行）           → 行覆盖 27/54
0.4.0  → 批次 B（7 行）            → 行覆盖 34/54
0.5.0  → 批次 C（5 行 + 2 拒绝）    → 行覆盖 41/54
1.0.0  → 批次 D（8 行）+ E 变体补齐 → 行覆盖 49/54，并覆盖 6 行它读不了的
```

---

## 5. 许可证与样本风险（按行分级）

| 风险 | 涉及行 | 说明 |
|---|---|---|
| **低**（MIT/BSD 参考存在） | ASD、BUCHI、FOSS 文本、Avantes、OPUS、SPC、JCAMP、Excel、MAT | prospectr(MIT)、pyASDReader(MIT)、opusreader2(MIT)、spc-parser(MIT)、jcamp(MIT) |
| **中**（GPL 参考，只能读文档/规格） | FOSS 二进制、SVC/GER、SED 固件、JASCO、Horiba `.l6m`、Renishaw map、PerkinElmer `.fsm` | lightr(GPL-2)、spectrolab(GPL-3)、RosettaSciIO(GPL-3) |
| **中**（规范公开但实现重） | HDF5、NetCDF、MAT v7.3、Parquet、AnIML、ADF、mzML | 需要 extras；不能 fudge |
| **高**（无公开样本/需厂商件） | WiTec `.wip` 原生、Hamamatsu `.img`、Perten DA、MODTRAN、Allotrope ADF、CriAIC | nirs4all 自己也卡在 blocked/sourcing |
| **低但需署名** | OpenSpecy `.rds`、Raman Open Database、sun photometers | `.rds` 是 R 序列化（解析可自研），样本多为 CC-BY |

**样本策略建议**：nirs4all 的做法是「样本入库 + 每目录写 provenance + 公开征集厂商文件」。我们可以照搬流程（不照搬样本）：先用 IUPAC JCAMP 套件、NIST WebBook、USGS splib、Zenodo CC-BY 数据集把 4–6 行推到 L2，再谈其余。

---

## 6. 与上一轮结论的差异

1. 上一轮说「它 63 行目录」，数字对，但**没说清 158/251 的变体结构**——这是本轮最重要的修正。
2. 上一轮把 `witec-wip` 建议降 P2：现在有更硬的依据——nirs4all 自己只有 1/5 变体、3 个 blocked，且原生路径依赖厂商 SDK。**建议降到 P3，只做 ASCII/MAT 导出**。
3. 上一轮建议 `asm` 作为写格式：nirs4all 的 #38 是 **读** ASM。两者不冲突，但优先级应下调（它 2/3 变体、Scoped）。
4. 新增：`andi-ms` 与 `mzml` 在 nirs4all 是**拒绝**而不是支持。我们要「对齐」只需检测并给出明确错误，成本一天；要做成支持则是**超越**，应单独决策。

---

## 7. 待核实

- nirs4all 的 `docs/formats/*.md` 共 54 份（我们 catalogue 的来源），与其 63 行目录的差异（9 行来自额外 profile 或有合并）未逐一比对。
- `NumPy` 行含 `.npz`（我们是否支持 `.npz` 待核，`spectra-io-npy` 目前看是 `.npy`）。
- `MATLAB` 行含 `.RData`，nirs4all 注明依赖 `fmt-matlab`；R 序列化解析成本未评估。
- 其 `blocked` 56 个变体的具体清单（决定「我们能超越多少」的量化基线）未逐条提取。
