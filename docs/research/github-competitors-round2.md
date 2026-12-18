# GitHub 竞品 / 参考项目调研（第二轮，扩大范围）

> 调研日期：2026-12-18。数据来源：GitHub 仓库页 HTML（star / fork / spdx 许可 / commits.atom 最近提交）、PyPI JSON、CRAN `DESCRIPTION`。
> 目的：为 0.2.0（`matlab` / `buchi-nircal` / `excel` / `asd`）与 P1 格式筛选**可借鉴的规格来源**，并划清许可红线。
> 约束：核心按 numpy-only 分析；不引入任何 GitHub 仓库作为依赖；只借鉴设计与格式事实。

---

## 0. 结论先行

1. **NIR 领域最好的规格来源不是 nirs4all，而是 R 生态**：`prospectr`（MIT）同时实现了 **BUCHI NIRCal `.nir`** 和 **ASD**，`pyASDReader`（MIT，2026 年仍活跃）覆盖 ASD v6/v7/v8。这直接把两个 P0 的可行度从「L」降到「M」，而且**许可证是 MIT，不存在 GPL 污染问题**。
2. **「我们没有真实文件」有解**：IUPAC 官方 JCAMP-DX 测试套件（随 `nzhagen/jcamp`，MIT）、NIST WebBook IR（美国政府公有领域）、USGS splib06/07（公有领域）都是**可合法再分发**的真实数据。至少 JCAMP 可以立刻从 L1 升到 L2。
3. **nirs4all 的真实规模被我们低估**：其 README/lib.rs 自述「≥40 native readers / ~58 families / committed fixture corpus」，且**公开征集厂商文件做逆向**（issue 模板）。它的样本策略不是「不入库」，而是**入库 + 逐目录写 provenance**，比我们现在的「只有合成样本」更可信。
4. **我们的空白不在光谱，在色谱与质谱**：`chromConverter`（GPL-3，R）一张表就覆盖 Agilent ChemStation/OpenLab、Shimadzu LabSolutions/GCsolution、Waters MassLynx/Empower、Varian、Thermo Chromeleon、ANDI CDF、ASM 共 25+ 容器。我们 0 覆盖，nirs4all 也薄。这是「全」这个目标里最大、最容易被指出的洞。
5. **Allotrope 不是竞品，是我们的输出格式**：`allotropy`（MIT，101★，活跃）只解析**文本/Excel 导出**并转成 ASM JSON，不碰厂商二进制。建议把 **ASM 导出**列为 0.2.0 的第 5 个写格式——JSON + 标准语义，成本远低于任何厂商二进制写回。
6. **WiTec 原生 `.wip` 应当降级**：唯一可用的原生读取路径 `ramantools` 是**基于厂商 SDK**（闭源、需授权）；开源侧能做的只有 Suite FIVE 的 ASCII 导出或 MATLAB 导出——而 ASCII 导出已被我们的 `spectral-table` 覆盖。catalogue 里 `witec-wip` 的 P1 站不住。

---

## 1. 候选项目表

> star / fork / 最近提交为 2026-12-18 快照。许可取自仓库页 spdx 或包的许可证字段；「待核实」表示我未从一手文件确认。

### 1.1 通用 I/O 框架（与我们的定位正面重叠）

| 项目 | 规模/活跃度 | 许可 | 格式数量与代表 | 架构 | 运行时依赖 |
|---|---|---|---|---|---|
| [nirs4all-formats](https://github.com/GBeurier/nirs4all-formats) | 26★ / 0 fork / 2026-12-10 | **CeCILL-2.1 OR AGPL-3.0-or-later** | 自述 ≥40 readers、~58 families：OPUS、OMNIC、SPC、JASCO、PerkinElmer、BUCHI、JCAMP、ASD、FOSS、mzML、HDF5/NetCDF、Parquet | Rust 单注册表 + Python/R/WASM/C/Java/C#/Julia 绑定；`open_recordset` → records；每 record 保留 per-signal axes、source hash、quality flags | 编译产物（无法 numpy-only 复刻） |
| [RosettaSciIO](https://github.com/hyperspy/rosettasciio) | 79★ / 63 fork / 2026-12-09 | **GPL-3.0** | 实测 40 个格式页：DigitalMicrograph、TVIPS、EMPAD、Bruker EDS、JEOL、TopSpin、**Renishaw .wdf**、**Horiba JobinYvon XML**、**TriVista .tvf**、**DigitalSurf**、**Hamamatsu .img**、**MSA**、NetCDF/NeXus | 每格式一个 `rsciio/<name>/` 模块 + 统一 `file_reader() -> list[dict]`；lazy signal | numpy、dask、h5py、pint 等（重） |
| [SpectroChemPy](https://github.com/spectrochempy/spectrochempy) | 193★ / 39 fork / 2026-12-18（日更） | **CeCILL-B**（GitHub 显示 NOASSERTION） | 十几种：Bruker TopSpin、**OPUS**、**OMNIC spa/spg/srs**、JCAMP-DX、MATLAB、CSV、Excel | N-D `NDDataset` + 坐标轴对象；reader 按格式模块 | numpy、scipy、pandas、matplotlib、jinja2 等 |
| [specio](https://github.com/paris-saclay-cds/specio) | 23★ / 21 fork / **2018-02 停更** | **BSD-3-Clause** | PerkinElmer `.sp`、Bruker OPUS、ASD、NIRSystems、JCAMP、MATLAB 等（清单未逐一核实） | **imageio 式插件注册**：`format.py` 注册 + 可选依赖按格式声明 | 仅 numpy + six |
| [SpectroscoPy](https://github.com/jnsturgis/SpectroscoPy)（PyPI `spectroscopy`） | 未取 star / 活跃 | 待核实 | Bruker `.dpt`、JCAMP-DX、CSV/TSV、宽表与成对多列、自有 `.spy` | 单一 reader + 格式分支 | numpy、scipy、matplotlib |
| [nmrglue](https://github.com/jjhelmus/nmrglue) | 281★ / 108 fork / 2026-12-15 | **BSD-3-Clause** | ~6 容器 / 2 大厂商：Bruker TopSpin、Varian/Agilent、NMRPipe、Sparky、RNMRTK、JCAMP-DX | `bruker/`、`varian/` 模块 + `fileio` 调度（非注册表） | numpy、scipy |

### 1.2 NIR / FT-IR 厂商格式（我们的主战场）

| 项目 | 规模/活跃度 | 许可 | 代表格式 | 对我们最有用的一点 |
|---|---|---|---|---|
| [prospectr](https://github.com/l-ramirez-lopez/prospectr) | 48★ / 20 fork / 2026-08-24 | **MIT**（`DESCRIPTION` 确认） | **BUCHI NIRCal `.nir`**、**ASD**（二进制+文本）、`NIRsoil` | `read_nircal()` 与 `readASD()` 的实际字段布局 |
| [pyASDReader](https://github.com/KaiTastic/pyASDReader) | 8★ / 2026-09-18 | **MIT** | ASD v6 / v7 / v8 | 版本分派与 header 兼容矩阵 |
| [opusreader2](https://github.com/spectral-cockpit/opusreader2) | 22★ / 2026-09-28 | **MIT** | Bruker OPUS 原生 `.0`–`.9` | 块目录、参数块、data-status 配对 |
| [brukeropusreader](https://github.com/qedsoftware/brukeropusreader) | 68★ / **2023-06 停更** | LGPL-3.0 | OPUS | 反面教材：硬编码 504 字节目录（脆弱） |
| [brukeropus](https://github.com/joshduran/brukeropus) | 40★ / 2025-11 | MIT | OPUS + OPUS 自动化 | 文件级 API 设计 |
| [lightr](https://github.com/ropensci/lightr) | 16★ / 2026-09 | GPL-2.0 | Avantes、Ocean Optics、Bruker DPT、Jaz | 多厂商导出格式的字段命名 |
| [cheminfo/spc-parser](https://github.com/cheminfo/spc-parser) | 4★ / 2026-10 | MIT | Galactic SPC、PerkinElmer `.sp`、UV-Probe | 含 Galactic 1997 原版说明 PDF |
| [spc-spectra](https://github.com/bsenkel/spc-spectra) | 0★ / 2026-10 | MIT | SPC 读+写，零依赖 | 对抗式字段填充样本生成 |
| [horiba-raman](https://github.com/ccoverstreet/horiba-raman) | 0★ / 2024-11 | MIT | LabSpec 6 ASCII + **原生 `.l6m`** | 目前唯一公开的 `.l6m` 解析 |
| [spectrolab](https://github.com/meireles/spectrolab) | 17★ / 2025-01 | GPL-3.0 | Spectral Evolution `.sed`、SVC/GER `.sig` | `.sed` / `.sig` 变体 |

### 1.3 Raman / 成像

| 项目 | 规模/活跃度 | 许可 | 代表格式 | 备注 |
|---|---|---|---|---|
| [RamanSPy](https://github.com/barahona-research-group/RamanSPy) | 208★ / 2024-06 | BSD-3-Clause | WITec（MAT 导出）、Renishaw WiRE、OceanView、LabSpec | `load` 层是「厂商 → 光谱容器」的干净先例 |
| [py-wdf-reader](https://github.com/alchem0x2A/py-wdf-reader)（PyPI `renishawWiRE`） | 50★ / 2023-01 | MIT | Renishaw `.wdf` | **仅 numpy**，与我们 WDF 实现可逐字段对照 |
| [ramantools](https://github.com/nemeslab-mfa/ramantools) | 1★ / 2026-11 | MIT | WiTec `.wip`/`.wid` — **依赖 WITec SDK** | 证明原生 `.wip` 无开源解法 |
| [pynxtools](https://github.com/FAIRmat-NFDI/pynxtools) | 25★ / 2026-12-17 | 待核实（子插件多为 Apache-2.0） | WiTec WIP ASCII、NeXus 体系 | 插件注册 + 「读进来映射到标准模型」的范式 |

### 1.4 色谱（我们完全空白）

| 项目 | 规模/活跃度 | 许可 | 代表格式 | 备注 |
|---|---|---|---|---|
| [chromConverter](https://github.com/ethanbass/chromConverter) | 61★ / 2026-11 | **GPL-3.0** | Agilent ChemStation/OpenLab `.uv .ch .ms .dx .acaml .D`、Shimadzu `.lcd .gcd .qgd`、Waters `.raw`/`.arw`、Varian `.SMS`、Thermo Chromeleon、ANDI `.cdf`、ASM | **最全的色谱格式地图**，仅可作规格参考 |
| [rainbow](https://github.com/evanyeyeye/rainbow)（PyPI `rainbow-api`） | 73★ / 2026-12-16 | LGPL-3.0-or-later | Agilent `.D`/`.uv`/`.MSProfile.bin`、Waters `.raw` | Python，只依赖 numpy+lxml；可作可选依赖 |
| [OpenChrom](https://github.com/OpenChrom/openchrom) | 140★ / 2026-12-17 | **EPL-2.0** | 大量厂商：Agilent、Shimadzu、Thermo、Bruker、Waters | Java，文件级 copyleft，代码不可并入 MIT |
| [ChromProcess](https://github.com/will-robin/ChromProcess) | 2★ / 2026-11 | GPL-3.0 | Agilent `.dx`、`.ch` | 小体量参考 |

### 1.5 质谱 / 标准容器

| 项目 | 规模/活跃度 | 许可 | 代表格式 | 备注 |
|---|---|---|---|---|
| [pymzml](https://github.com/pymzml/pymzml) | 197★ / 2026-12-18 | **MIT** | mzML | 只依赖 numpy+regex；mzML 可选依赖首选 |
| [ThermoRawFileParser](https://github.com/compomics/ThermoRawFileParser) | 255★ / 2026-06 | Apache-2.0 | Thermo `.raw` → mzML | C#/Mono **外部可执行**，只能做适配器 |
| [pyteomics](https://github.com/levitsky/pyteomics) | 164★ / 2026-12 | Apache-2.0 | mzML/mzXML/MGF/… | 协议层完整，但不做厂商二进制 |
| [allotropy](https://github.com/Benchling-Open-Source/allotropy) | 101★ / 2026-12-16 | **MIT** | 文本/Excel 仪器导出 → **ASM JSON** | 依赖 olefile/babel/jsonschema；**只做导出后环节** |
| [h5py](https://github.com/h5py/h5py) | 2267★ / 2026-12-13 | BSD-3-Clause | HDF5 | MAT v7.3 / HDF5 / NeXus 的共同底座 |
| [nexpy](https://github.com/nexpy/nexpy) | 52★ / 2026-12-13 | 待核实（BSD-3 风格） | NeXus | HDF5 之上再加一层标准结构 |
| [spec2nexus](https://github.com/prjemian/spec2nexus) | 3★ / 2026-07 | 待核实 | SPEC 衍射仪文件 | 同步辐射场景 |
| [xraylarch](https://github.com/xraypy/xraylarch) | 193★ / 2026-12-15 | 待核实 | XAS/XANES/EXAFS 多厂商 | 同一「多厂商 → 统一结构」范式 |
| [GSAS-II](https://github.com/AdvancedPhotonSource/GSAS-II) | 133★ / 2026-12-18 | 待核实（BSD 风格） | 粉末衍射多厂商 | 大而全，反例 |
| [imzy](https://github.com/vandeplaslab/imzy) | 7★ / 2026-12-11 | BSD-3-Clause | imzML、Bruker/Waters 成像 MS | 成像 MS 长尾 |
| [SNIRF](https://github.com/fNIRS/snirf) | 81★ / 2026-12-16 | 待核实 | fNIRS 标准容器 | 标准即规范 |

---

## 2. 能借鉴什么 / 许可不能做什么

### 2.1 按许可证分档（决定「能读到什么程度」）

| 档 | 项目 | 允许 | 我们实际的做法 |
|---|---|---|---|
| **MIT / BSD-3 / Apache-2.0**（可复用代码，需署名） | prospectr、pyASDReader、opusreader2、brukeropus、jcamp、spc-parser、spc-spectra、horiba-raman、py-wdf-reader、RamanSPy、specio、spectral、pymzml、pyteomics、allotropy、h5py、imzy、ThermoRawFileParser | 可读代码、可借鉴结构、可复制少量代码并署名 | **仍按「只读事实、独立实现」办**：保留 `NOTICE` 的独立实现声明，避免 provenance 审计变复杂；MIT 的价值是**消除顾虑**，不是允许偷懒 |
| **GPL-2.0 / GPL-3.0 / AGPL-3.0**（强 copyleft） | nirs4all-formats（AGPL/CeCILL 双轨）、RosettaSciIO、rohanisaac/spc、lightr、spectrolab、chromConverter、ChromProcess、asdreader | **不读代码**，只读文档/规格/字段布局的事实；不以任何形式链接 | 参考其**文档、格式页、issue、测试用例命名**；代码一律不看 |
| **LGPL-3.0**（弱 copyleft） | rainbow、brukeropusreader、spcfile | 不做静态并入；进程边界外可调用 | 只能作**可选依赖**或外部进程，不能 vendor 进 MIT 包 |
| **EPL-2.0** | OpenChrom | 文件级 copyleft | 完全放弃代码，只读格式清单 |
| **CeCILL-B** | SpectroChemPy、spectrochempy-omnic | 类 BSD 但含 French law 条款，OSI 未认证 | 按 GPL 级别谨慎处理：只用其**公开的格式文档**（如 `.srs` 互操作说明） |
| 无许可证 | asdreader（无 LICENSE 文件）、部分 R 包 | **默认保留一切权利** | **不读、不引用代码**；只用其公开的 README 描述 |

### 2.2 逐个项目的具体借鉴点

**P0 相关（0.2.0 直接受益）**

- **prospectr（MIT）→ `buchi-nircal` + `asd`**
  借鉴：`.nir` 的头部/块结构、通道（样品/参比）如何存放、`readASD()` 如何区分二进制与 ASCII、以及「响应变量 + 光谱 + 元数据」三段式返回结构。边界条件：NIRCal 文件常带 `.cal`/`.nir` 成对与仪器校准信息，需要明确哪些进 metadata。
- **pyASDReader（MIT）→ `asd`**
  借鉴：v6/v7/v8 三代的 header 字段差异、spectrum 与 reference 双通道、GPS/仪器串号写入位置。边界条件：部分 ASD 文件把白板参考放在独立文件里，缺失时如何降级必须写进 capabilities。
- **nzhagen/jcamp（MIT）→ JCAMP 的 L2 验证**
  借鉴：**IUPAC 官方测试套件**（真实、可再分发）+ `XYM`/`XYIR`/`XINCR` 编码的边角处理。我们当前明确「不支持 XYM/XYIR/XINCR」，可用它补齐错误信息质量。
- **MAT 规范 + scipy.io（BSD-3）→ `matlab`**
  边界条件：v5 的 `miCOMPRESSED`（zlib，标准库可解）、`miMATRIX` 的元素类型码、v7.3 = HDF5（政策问题，见 D1）。scipy 只能作**行为对照**，不引依赖。
- **allotropy（MIT）→ ASM 输出**
  借鉴：`technique` / `measurement aggregate document` 的字段命名、单位与设备信息组织方式。我们只写「光谱测量」这一小类，不做其 20+ 仪器类型。

**P1 相关**

- **opusreader2（MIT）+ brukeropus（MIT）→ OPUS 深度**
  借鉴：块目录动态解析（`directory_start` / `max_blocks`）、参数块与 data-status 的配对规则、`sample`/`background`/`igsm` 三类谱的角色标注——**直接对应我们数据模型 v2 的 `role` 需求**。
- **py-wdf-reader（MIT，仅 numpy）→ Renishaw WDF**
  我们已经实现，但可逐字段对照：`WdfFlags` 位域、多谱/图像模式的区分、白光源图像块。
- **horiba-raman（MIT）→ LabSpec 原生 `.l6m`**
  唯一公开的 `.l6m` 结构说明；可作为 `horiba-labspec` 的第二个变体（标 experimental）。
- **RamanSPy（BSD-3）→ loader 分层**
  「厂商 loader → 统一光谱容器」的分层与我们的 plugin 契约同构，可对照其 `SpectralContainer` 的 axis 处理。
- **specio（BSD-3，已停更）→ 架构**
  imageio 式注册（格式声明 + 可选依赖探测 + 读/写能力位）几乎就是我们的 entry-point 契约的前身；它停在 2018 年正是「没有厂商维护 + 没有真实样本」的结果——**是给我们看的警示**。
- **nirs4all-formats（AGPL/CeCILL）→ 口径与测试方法**
  借鉴：`SUPPORTED_FORMATS` 目录结构、`CONFORMANCE.md` 的容差表、「GPL reference readers 在隔离子进程里跑」的做法、按目录写 provenance 的样本政策。

**色谱 / 质谱（1.x）**

- **chromConverter（GPL-3）→ 格式地图**：容器清单、版本号（Agilent `.ch` 的 30/130/8/81/179/181；`.uv` 的 131/31）就是「一个格式有多少变体」的现成答案。
- **rainbow（LGPL-3）→ 可选依赖**：若做 Agilent `.D` / Waters `.raw`，用它而不是自己逆向；进程/包边界外调用。
- **pymzml（MIT）→ mzML**：若允许可选依赖，直接指定；自研的代价是 base64 + zlib + 索引三层。
- **ThermoRawFileParser（Apache-2.0）→ 外部适配器**：`.raw` 永不自己做（厂商 SDK 限制），只做「检测到 .raw → 提示安装外部工具」。

### 2.3 明确不能做的事

- 不复制任何 GPL/AGPL/CeCILL 项目的代码、注释、测试文件；也不能「翻译成 Python」——那是衍生作品。
- 不 vendor 任何 LGPL 代码进 MIT 包；不在 `pyproject.toml` 里放非 numpy 的**必装**依赖。
- 不使用无许可证项目的代码或样本（`asdreader`、部分 R 包）。
- 不引入任何 GitHub 仓库作为依赖；`ThermoRawFileParser`/`Entab` 这类只能作为**用户自行安装的外部工具**被探测和调用。
- 不把竞品的样本文件直接搬进仓库；可用的是：IUPAC 测试套件（MIT）、NIST WebBook（公有领域）、USGS splib（公有领域）、Zenodo CC-BY（需署名）。

---

## 3. 推荐清单（0.2.0 价值 × 可行度）

| # | 项目 | 对 0.2.0 价值 | 可行度 | 建议吸收方式 |
|---|---|---|---|---|
| 1 | **prospectr**（MIT） | 高：同时解锁 `buchi-nircal` 与 `asd` | 高 | **规格参考**（字段布局、通道语义）；真实样本从其 `NIRsoil` 数据集取（MIT，需署名） |
| 2 | **pyASDReader**（MIT） | 高：`asd` 的版本矩阵 | 高 | **规格参考**：v6/v7/v8 header 差异表直接进 `docs/formats/asd.md` |
| 3 | **nzhagen/jcamp**（MIT） | 中高：把 JCAMP 从 L1 推到 L2 | 高 | **测试数据**：IUPAC 官方套件作为首批「真实文件」入 `tests/fixtures`（带 provenance） |
| 4 | **h5py + MAT 规范** | 高：`matlab` 的 v7.3 与 `hdf5` 共同底座 | 中（政策未定） | **可选依赖**（D1-A）；v5 自研（zlib 属标准库） |
| 5 | **allotropy / ASM**（MIT） | 中高：新增「第 5 个写格式」，直通 LIMS/ELN | 高（纯 JSON） | **自研映射**，只做光谱测量子集；字段名对齐 ASM |
| 6 | **specio**（BSD-3） | 中：注册表架构的现成先例 + PerkinElmer/NIRSystems 规格 | 高（已停更，只读） | **设计参照**，不引代码 |
| 7 | **opusreader2**（MIT） | 中：OPUS 深度与 `role`（sample/background/ig）落点 | 高 | **规格参考** + 回归对拍 |
| 8 | **py-wdf-reader**（MIT） | 中：校验我们已有 WDF 实现 | 高 | **逐字段对拍**（仅 numpy 的同类实现，最容易对齐） |
| 9 | **horiba-raman**（MIT） | 中：`.l6m` 变体 | 中 | **规格参考**，标 experimental |
| 10 | **RamanSPy**（BSD-3） | 中：loader 分层 | 高 | **设计参照** |
| 11 | **chromConverter**（GPL-3） | 中（1.x 色谱；0.2.0 无直接价值） | 低（不可抄） | **规格地图**：用于回答「色谱格式有多少变体」 |
| 12 | **rainbow**（LGPL） | 中（1.x） | 中 | **可选依赖 / 外部工具** |
| 13 | **pymzml**（MIT） | 中（0.3.0 mzML） | 中 | **可选依赖** 优先；自研仅做 MS1 子集 |
| 14 | **RosettaSciIO / nirs4all** | 中：对拍 oracle 与口径 | 中 | **隔离子进程对拍**（只跑工具，不读代码） |
| 15 | 放弃 | — | — | OpenChrom（EPL + Java）、OpenMS/MZmine（体量不匹配）、imzy（长尾）、`universal-lab-parser`（来源与质量不明）、`brukeropusreader`（已停更且脆弱） |

---

## 4. 对 catalogue 与路线图的具体调整

| 项 | 现状 | 建议 | 依据 |
|---|---|---|---|
| `witec-wip` | P1 | **P2，并改名为「WiTec ASCII/MAT 导出（`.wip` 原生需厂商 SDK）」** | `ramantools` 依赖 WITec SDK；开源侧只有导出路径，而已被 `spectral-table` 覆盖 |
| `horiba-labspec` | 已实现 | 增加 `.l6m` 变体（experimental） | `ccoverstreet/horiba-raman` 提供结构 |
| `matlab` | P0（单项） | **拆成 `mat-v5`（自研，0.2.0）与 `mat-v7.3`（HDF5，跟 D1 政策）** | 两者成本与政策完全不同，混在一项会让 0.2.0 判定模糊 |
| `excel` | P1 → 我们已提 P0 | 明确**只做 `.xlsx`**，`.xls`（BIFF8）显式拒绝 | 与 `allotropy` 的 Excel 覆盖面一致即可满足需求 |
| **新增** `asm` | — | 作为**写格式**候选（0.2.0 起） | `allotropy` 证明 ASM 生态开放且 MIT |
| **新增** 色谱家族 | 无 | 增补 `agilent-chemstation`、`shimadzu-labsolutions`、`waters-masslynx` 三项到候选池（P2） | 我们与 nirs4all 都薄，是「全」的最大缺口 |
| `openspecy` | P1 | **P2** | 需核对 R 包许可；实际价值低（`.rds` 是 R 内部格式） |
| `animl` / `allotrope-adf` | P1 | **P2** | 规范重、生态在 Java/C#；`allotropy`(ASM) 才是有人用的那一半 |

---

## 5. 与现有文档的冲突 / 待核实项

1. **`docs/research/reference-projects.md` 说 nirs4all「样本不入库」，已过时**：当前其 `samples/` 目录按格式分目录入库，并逐条记录来源与许可；还公开征集厂商文件。事实需要更新，否则我们的「样本策略对比」会站不住。
2. 同一文档称「我们是 8 个格式」，与现状 20 个不符；引用的 `format-coverage-comparison.md` 不存在。
3. **`brukeropusreader` 已被 `opusreader2`（MIT、活跃）超越**：我们现有 docs 把前者当主要参照，建议改指向后者，理由：许可更宽、维护中、动态块目录。
4. 待核实（我未取一手文件）：`xraylarch`、`GSAS-II`、`nexpy`、`spec2nexus`、`SNIRF`、`SpectroscoPy` 的许可证细节；`spectrochempy` 的 CeCILL-B 具体版本；`pynxtools` 主仓许可。
5. **命名冲突风险**：PyPI 上 `spectroscopy`（SpectroscoPy）与我们 `spectra-io` 名称近似且功能重叠（`.dpt`/JCAMP/CSV）。README 的定位段建议加一句区分，避免检索混淆。

---

## 6. 方法说明（可复现）

- star / fork / 许可证：抓 `https://github.com/<owner>/<repo>` 页面中的 `stargazerCount` / `forkCount` / `spdxId` 字段。
- 最近提交：`https://github.com/<owner>/<repo>/commits.atom` 的首条 `<updated>`。
- 格式清单：优先读 README / `SUPPORTED_FORMATS` / 文档目录页；RosettaSciIO 的 40 项来自其 supported_formats 索引页的链接计数。
- R 包许可证：读仓库 `DESCRIPTION` 的 `License:` 行（比 GitHub 的 NOASSERTION 可靠）。
- 未能确认的一律标「待核实」，不臆测。
