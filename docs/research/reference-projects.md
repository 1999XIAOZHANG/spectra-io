# 参考实现调研

本文记录我们为了实现各厂商格式而阅读的 34 个开源项目：它们解析了什么、方法是什么、
有没有样本数据、以及在许可上我们能带走什么。

**前提**：我们只依据这些项目描述的**格式事实**重新实现，不复制它们的代码；
格式结构是可观察的事实，不受版权保护，代码则受。下表的许可证以各仓库
`LICENSE` / `DESCRIPTION` 为准，新增引用前必须复核；本表不构成法律意见。

## 总览（34 个项目）

| # | 项目 | 语言 | 许可 | 解析/覆盖 | 样本数据 |
|---|---|---|---|---|---|
| 1 | GBeurier/nirs4all-formats | Rust + Py/R/WASM 绑定 | AGPL-3.0 | ≥40 个 native reader、约 58 个格式族；含 OPUS、OMNIC、SPC、JASCO、PerkinElmer、BUCHI、JCAMP | **有 committed fixture corpus**；逐文件许可与来源需确认 |
| 2 | l-ramirez-lopez/prospectr | R | MIT | BUCHI NIRCal `.nir`、ASD `.asd` | `NIRsoil` 光谱数据集；需署名并确认再分发条款 |
| 3 | KaiTastic/pyASDReader | Python | MIT | ASD v1–v8 | 自带测试数据；未复制入库 |
| 4 | rohanisaac/spc | Python 2 | GPL-3.0 | SPC（.spc） | **入库 30+ 个真实文件**，来源未声明 |
| 5 | m-ad/spc | Python | GPL-3.0 | 同上（fork） | 随上游 |
| 6 | kogens/spcfile | Python | LGPL-3.0 | SPC 0x4B/0x4C | **无真实样本**，自带合成生成器 |
| 7 | bsenkel/spc-spectra | Rust | MIT | SPC 读写 | **故意留空**，真实样本走环境变量 |
| 8 | cheminfo/spc-parser | TypeScript | MIT | Galactic SPC、PerkinElmer .sp、UV-Probe | 入库 48 个，逐文件 PROVENANCE |
| 9 | spectrochempy | Python | CeCILL-B | OMNIC .spa/.spg/.srs、JCAMP-DX | 随主仓 |
| 10 | qedsoftware/brukeropusreader | Python | LGPL-3.0 | OPUS .0 | 无 |
| 11 | joshduran/brukeropus | Python | MIT | OPUS .0 | examples/file.0 是真实仪器文件 |
| 12 | mzmine/ThermoRawFileParser | C# | Apache-2.0 | Thermo .raw 质谱 → mzML/MGF | 无 |
| 13 | nzhagen/jcamp | Java | MIT | JCAMP-DX 读写 | 测试用公开/合成样本 |
| 14 | allotropy | Java/Python | Apache-2.0 | Allotrope ADF / ASM 参考实现与 schema | 有测试数据；厂商样本需逐项确认 |
| 15 | specio | R | MIT | ASD、OPUS、SPC、JCAMP-DX、MATLAB 等统一读写 | 随包示例数据，许可需逐文件确认 |
| 16 | opusreader2 | Python | MIT | OPUS .0–.9 块解析 | 测试以构造样本为主，来源需复核 |
| 17 | py-wdf-reader | Python | MIT | Renishaw WDF | 测试含 WDF 样本，来源需复核 |
| 18 | horiba-raman | Python | MIT | Horiba LabSpec 文本导出 | 以文本样本为主 |
| 19 | pymzML | Python | MIT | mzML 读写 | 有公开测试数据 |
| 20 | pyteomics | Python | Apache-2.0 | mzML/mzXML 等质谱格式 | 公开测试数据 |
| 21 | pyOpenMS | Python/C++ | BSD-3-Clause | mzML/mzXML 等 | 公开测试数据 |
| 22 | nmrglue | Python | BSD-3-Clause | Bruker/Varian NMR | 有测试数据，来源需复核 |
| 23 | brukerapi | Python | MIT | Bruker ParaVision | 少量样例，来源需复核 |
| 24 | specutils | Python | BSD-3-Clause | FITS/ASDF 光谱容器 | 无厂商样本 |
| 25 | astropy | Python | BSD-3-Clause | FITS | 公开测试数据 |
| 26 | h5py | Python/C | BSD-3-Clause | HDF5（MAT v7.3 容器） | 无 |
| 27 | netCDF4-python | Python/C | MIT | NetCDF | 无 |
| 28 | xarray | Python | Apache-2.0 | NetCDF/HDF5/Zarr 后端 | 无 |
| 29 | openpyxl | Python | MIT | XLSX | 无 |
| 30 | pandas | Python | BSD-3-Clause | Excel/CSV | 无 |
| 31 | hyperSpec | R | GPL-3.0 | 光谱对象与文本导入 | 随包数据，GPL 覆盖存疑 |
| 32 | OpenChrom / ChemClipse | Java | EPL-1.0/2.0 | 厂商格式浏览器（Agilent、Shimadzu 等） | 无 |
| 33 | pyarrow | Python/C++ | Apache-2.0 | Parquet/Arrow | 无 |
| 34 | mne-python | Python | BSD-3-Clause | FIF/EDF/BrainVision 等 reader registry | 公开测试数据 |

## 逐项要点

### nirs4all-formats（最强竞品）

- **方法**：Rust 核心 + Python/R/WASM 三套绑定；每种格式一个模块；统一的 records 模型；
  有 conformance 测试套件（`tests/conformance/`，含 `tolerances.toml` 与 `known_skips.toml`）。
- **规模**：≥40 个 native reader、约 58 个格式族，覆盖范围与本项目当前的 43 个插件接近。
- **样本**：仓库确实提交了 fixture corpus，规模与覆盖范围超过早期判断；但 AGPL 只覆盖代码，
  厂商样本的版权与再分发权仍需逐文件确认，不能直接批量搬入本仓库。
- **许可**：AGPL-3.0，不能拷贝代码；商用闭源无法链接。这也是我们的机会点。
- **可借鉴**：合成样本脚本、conformance、`PROVENANCE.json` 标注上游、公开征集厂商文件的做法；
  我们只吸收“公开语料 + 逐文件许可登记”的机制，不复制其代码或样本。

### prospectr / pyASDReader

- **prospectr（MIT）**：R 包，`read_nircal` 与 `readASD` 是 NIRCal/ASD 的结构参考；
  自带的 `NIRsoil` 数据集是数据许可问题，不是代码许可问题。
- **pyASDReader（MIT）**：ASD v1–v8 头字段与校准链参考；测试数据未进入本仓库。
- 我们据此实现 `spectra-io-buchi-nircal` 与 `spectra-io-asd`，只吸收字段布局。

### SPC 家族（spc / spcfile / spc-spectra / spc-parser）

- **rohanisaac/spc**：Python 2 的 struct 解析，把 header 拆成逐字段成员；支持多 subfile、
  显式 X / 隐式 X。`test_data/` 有 30+ 个真实 `.spc`，README 未声明来源与授权，不能随我们再分发。
- **kogens/spcfile**：现代 Python API；`tests/fixtures_synthetic.py` 用字段表 + `struct.pack`
  拼出完整 512 字节头；没有真实样本。我们借鉴字段表思路写了 Thermo GRAMS 生成器。
- **bsenkel/spc-spectra**：零依赖 Rust，读 + 写；`SpcBuilder` 逐字节拼装合法文件，
  并明确写明“真实仪器文件不能进仓库”，靠 `SPC_SAMPLE_DIR` 外部引入。
- **cheminfo/spc-parser**：`docs/spc_format.pdf` 收录 Galactic 1997 原版说明；
  `PROVENANCE.md` 为每个文件记录 sha256 + 来源 URL + 许可 + 署名，是公开语料的合规范式。

### cheminfo/spc-parser（最有价值的规范来源）

- **方法**：TypeScript；`docs/spc_format.pdf` 收录 Galactic 1997 年原版格式说明（含 SPC.H 头文件全文），
  `docs/galactic-spec.md` 是作者整理的逐字段规范。
- **样本**：`PROVENANCE.md` 为每个文件记录 sha256 + 来源 URL + 许可 + 署名要求，
  这是我们 `tests/corpus/public/` 的直接参照。
- **许可**：MIT。

### spectrochempy-omnic

- **方法**：`read_omnic.py`（CeCILL-B）逐块走 `.spa` 的 16 字节目录，公开了 `.srs` 的互操作说明。
- **我们做了什么**：据此实现了 `spectra-io-thermo-omnic` 的 .spa 读取器；
  `.spg`/`.srs` 的完整序列布局仍标记为 reported。

### brukeropus / brukeropusreader

- **方法**：joshduran 版动态读目录（`directory_start`/`max_blocks`）并做数据块与 data-status
  块的类型配对；qed 版硬编码 504 字节目录，脆弱。
- **样本**：`examples/file.0` 是真实仪器文件（VERTEX 80V / OPUS 8.1），内含样品名、
  采集路径、许可证号与 UID，**不建议再分发**。
- **opusreader2**：Python 的另一种 OPUS 块解析，覆盖 `.0–.9`；测试以构造样本为主，
  可作为交叉核对，不作为代码来源。

### nzhagen/jcamp（MIT）

- **方法**：Java 的 JCAMP-DX 读写库，覆盖 `XYDATA`/`XYPOINTS`/`RADATA` 等块类型，
  对 `##` 头的处理比多数脚本实现完整。
- **用途**：我们只对照它公开的块语义与边界行为；`spectra-io-jcamp-dx` 的读写仍由我们自己实现。
- **样本**：测试使用公开/合成 JCAMP 文件，未复制其测试资源。

### allotropy（Apache-2.0）

- **方法**：Allotrope Foundation 的参考实现，提供 ADF/ASM 的 schema、序列化与验证工具。
- **用途**：未来接 Allotrope ADF/ASM（P1）时，用它核对 `Technique`/`Result` 结构；
  不把 Java/Python 实现嵌进核心。
- **许可**：Apache-2.0，复用代码需保留 NOTICE 与专利条款；我们仍优先按 schema 独立实现。

### specio（MIT）

- **方法**：R 的谱学数据读写工具箱，统一处理 ASD、OPUS、SPC、JCAMP-DX、MATLAB 等，
  返回统一的光谱对象。
- **用途**：作为“多格式统一 API”的接口设计参照，尤其是缺失值、单位与多列导出的处理。
- **样本**：随包示例数据必须逐文件确认许可，不能因为包是 MIT 就整体搬走。

### py-wdf-reader / horiba-raman（MIT）

- **py-wdf-reader**：Python 的 Renishaw WDF 读取器，覆盖 WDF1 头与 XLST/DATA 块；
  与 `nirs4all-formats` 的 Rust 实现互相印证 ORGN/XLST 的布局差异。
- **horiba-raman**：面向 Horiba LabSpec 文本导出的读取器，处理多列/逐谱行布局；
  没有二进制 LabSpec 规格，适合作为文本变体的行为参考。
- 两者都只提供结构事实，样本来源需逐文件复核。

### 质谱与容器栈（pymzML / pyteomics / pyOpenMS / h5py / netCDF4 / xarray / pyarrow）

- 这些项目不是 NIR 厂商格式，但决定了 1.0.0 的重容器边界：
  mzML/mzXML 走 XML + 二进制数组，HDF5/NetCDF/Parquet 走各自的可选依赖。
- 我们只把它们当作**容器 API 的行为参考**；默认安装仍然只有 numpy，重容器能力走
  插件 extras（见 [architecture/plugin-model.md](../architecture/plugin-model.md)）。
- 许可以 BSD/Apache/MIT 为主，但仍不把代码复制进 core。

### mne-python（BSD-3-Clause）

- **方法**：大量仪器格式的 reader registry、按内容/扩展名分派、公开测试数据组织方式。
- **用途**：作为“多 reader 注册 + 每个 reader 独立测试”的架构参照；
  与我们的 entry-point 插件模型互相独立，不引入其代码或依赖。

## 格式覆盖对比

我们在格式**数量**上不是最多的（nirs4all-formats 有约 58 个格式族，
我们当前实现 43 个），但在**单格式深度、插件化架构、许可与默认零第三方依赖**上领先。
完整覆盖对比见 [支持矩阵](../formats/README.md)，逐格式能力见
[能力清单](../capabilities.md)。

## 许可红线

| 类别 | 代表项目 | 可以做什么 | 不可以做什么 |
|---|---|---|---|
| MIT | brukeropus、spc-spectra、spc-parser、jcamp、specio、opusreader2、py-wdf-reader、horiba-raman、openpyxl、pymzML、brukerapi | 读代码、参考结构；复用代码时保留版权与许可声明 | 不能用作者名背书；不能把样本当代码许可一并搬走 |
| BSD-2/3-Clause | nmrglue、specutils、astropy、h5py、pyOpenMS、mne-python、pandas | 同 MIT，保留版权、许可与免责声明 | 不能用作者/机构名背书 |
| Apache-2.0 | allotropy、ThermoRawFileParser、pyteomics、xarray、pyarrow | 可复用，保留 NOTICE、许可与专利条款 | 不能绕过 NOTICE；不能暗示担保 |
| GPL-3.0 | rohanisaac/spc、m-ad/spc、hyperSpec | 只读结构与行为，独立重写 | 不复制代码、不链接、不把其样本当授权 |
| AGPL-3.0 | nirs4all-formats | 同上；网络分发也会触发 | 不复制代码/样本；不把其 corpus 批量搬入 |
| LGPL-3.0 | kogens/spcfile、brukeropusreader | 可作为独立进程 oracle，动态隔离 | 不静态链接、不并入包依赖 |
| EPL-1.0/2.0 | OpenChrom / ChemClipse | 只读行为与格式事实 | 不复制代码、不引入依赖 |

## 代码许可 ≠ 样本许可

| 例子 | 代码许可 | 样本情况 | 结论 |
|---|---|---|---|
| nirs4all-formats | AGPL-3.0 | 仓库有 committed fixture corpus，逐文件来源未完全声明 | 代码不能抄；样本不能批量搬 |
| rohanisaac/spc | GPL-3.0 | 30+ 真实 `.spc`，README 未声明来源 | 代码不能抄；样本不能入库 |
| cheminfo/spc-parser | MIT | 每个文件有 sha256、来源、许可、署名 | 样本可按登记入库 |
| joshduran/brukeropus | MIT | `examples/file.0` 是真实仪器文件，含 UID/路径 | 代码可参考；样本不建议再分发 |
| openpyxl | MIT | 无样本，只有代码 | 只能作为可选运行时依赖 |

因此，公开语料只看**样本自身许可**；GPL/AGPL/EPL 只说明代码怎么用，不说明样本能不能分发。
逐文件登记（来源、许可、sha256、署名）是唯一可审计的做法，落地在
`tests/corpus/public/PROVENANCE.json` 与 `tests/corpus/external/manifest.json`。

## 我们采用的策略

1. 默认测试样本**自己合成**，生成器放在 `tools/fixtures-gen/`，可复现、可校验。
2. 真实公开样本走 `tests/corpus/public/`，逐文件 `PROVENANCE.json` 登记来源、许可、sha256、署名。
3. 不能入库的样本只写 `tests/corpus/external/manifest.json`，载荷不入库。
4. 自己拥有的厂商文件走 `SPECTRA_IO_LOCAL_FIXTURES`，本地跑、不入库。
5. 格式知识全部写进 `docs/formats/` 与 `docs/provenance.md`，注明出处与置信度。
6. GPL/AGPL/LGPL/EPL 实现只做 `tools/oracles/` 隔离对照，不进依赖、不进默认测试。
7. 项目代码许可一律 MIT；样本许可按文件登记，两者分开审计。
