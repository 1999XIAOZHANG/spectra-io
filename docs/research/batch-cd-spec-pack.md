# 批次 C / D 规格包与许可审计（1.0.0 规划）

> 日期：2026-12-18。范围：批次 C（容器与标准，7 项 + 2 项拒绝）+ 批次 D（长尾与仪器软件格式，8 项）。
> 约束：**不写代码**；核心按 numpy-only 分析；不引入其他 GitHub 仓库作为依赖；只借鉴设计与规格。
> 标注规则：`已核实` = 直接读到仓库 LICENSE / 规范页面；`待核实` = 未取得一手文件，**不得据此写进对外文档**。
> 工作量用「规模 + 复杂度」表达（模块数 / 预计 LOC / 变体数 / 难点），不用日历时间。

---

## 0. 结论先行

1. **C 批不是「要不要 extras」的选择题，而是三种加载模式**：① 纯标准库可自研（NetCDF classic、MAT v5、RData、OpenSpecy `.rds`、mzML）；② 必须可选依赖（HDF5、MAT v7.3、NetCDF-4、Parquet、ADF）；③ 只做检测+拒绝（ANDI/MS、mzML@1.0）。**只有 HDF5 系与 Parquet 真的躲不开第三方库**。
2. **TriVista TVF 从「二进制」改判为「XML + ASCII 帧」**——nirs4all 的格式页明确写「observed files are XML documents with ASCII frame payloads」。这让它从批次 D 最硬的一行变成**最软的一行**（纯标准库 XML 可解）。上一轮的判断需要修正。
3. **WiTec 原生 `.wip` 明确不做**：nirs4all 也只有一个 Project FIVE map 布局（1/5 变体、3 个 blocked），唯一开源原生路径 `ramantools` 依赖厂商 SDK。我们只做 ASCII/MAT 导出，`.wip` 文件**检测到就明确拒绝并提示导出**。
4. **fixtures 的可行性差异比代码难度更大**：Raman Open DB（CC0）、ASM 示例（MIT）、IUPAC JCAMP 可以直接入库；TriVista 虽难但可自造（XML）；DigitalSurf / Hamamatsu / WiTec 原生**没有可合法入库的真实样本**，只能合成 + 本地验证——这决定了它们的 L2 上限。
5. **许可上有一处真正的坑**：ADF / AnIML / ASM 的**规范文档再分发条款未确认**。代码可以 MIT，但「把规范表格抄进 `docs/formats/*.md`」可能超范围。这类格式的文档必须写成「字段描述 + 出处链接」，**不整段翻译规范**。
6. **依赖审计结论**：需要引入的第三方库只有 3 个——`h5py`（BSD-3）、`netCDF4`（BSD-3）、`pyarrow`（Apache-2.0），全部 permissive，可安全放进 extras。

---

## 1. 批次 C 逐行规格

| # | 格式 | 扩展名 | 变体（nirs4all 口径） | 公开规格来源 | 规格许可 | 可用的 MIT/BSD 参考 | 读取方式 | fixtures 策略 | 工作量 |
|---|---|---|---|---|---|---|---|---|---|
| C1 | **HDF5 通用 NIRS** | `.h5`, `.hdf5` | 4（canonical / aliased / transposed / 1 blocked） | HDF5 File Format Specification v3（HDF Group，公开） | HDF5 Software License（BSD 风格，已核实） | `h5py`（BSD-3，作为可选依赖）；`nexpy`（BSD-3 风格，待核实） | 容器；schema-aware：找 `spectra`+`wavelengths` 类布局，**认不出就拒绝** | **可入库**：自造小 `.h5`（我们生成，无厂商权利）；不引第三方样本 | **L**：约 600–800 行（含 schema 探测与拒绝路径），但**依赖 h5py**，无自研解析 |
| C2 | **NetCDF 通用 NIRS** | `.nc`, `.cdf` | 5（3 验证 / 1 部分 / 1 规划） | NetCDF Classic Format Specification（Unidata，公开）；NetCDF-4 = HDF5 | netCDF-C 为 BSD-3-Clause（已核实） | `netCDF4`（BSD-3）；经典格式可完全自研 | 容器；**两路**：CDF-1/2/5 走标准库自研，NC4 走 h5py | **可入库**：自造 CDF classic（我们手写字节）；NC4 用 h5py 生成 | **M**：classic 约 500 行（标准库）；NC4 仅路由到 C1 |
| C3 | **MAT v7.3** | `.mat`（与 v5 同扩展名） | v7.3 属 C3；v5 已在 0.2.0 | MathWorks *MAT-File Format*（v5 公开 PDF；v7.3 = 「HDF5 容器 + MATLAB 约定」） | 规范文档可读；**再分发条款待核实** | `scipy.io`（BSD-3，仅作行为对照，不引依赖） | 容器；靠**文件头**区分：v5 是 `MATLAB 5.0 MAT-file`，v7.3 是 HDF5 签名 `\x89HDF` | **可入库**：v7.3 用 h5py 自造；**Eigenvector corn 数据集不可入库**（non-commercial research） | **S**：v7.3 只做「识别 + 路由到 HDF5 reader + MATLAB 字段命名」，约 150 行；**没有 h5py 就明确报错** |
| C4 | **FGI HDF5 + XML** | `.xml`（主）+ `.h5/.hdf5`（载荷） | 2（1 验证 / 1 blocked） | **无公开规范**；nirs4all 为「committed synthetic pairing」 | 无 | 无 | 容器 + sidecar：XML 是入口，引用 HDF5 载荷 | **只能合成**：nirs4all 自述「No redistributable real-world sample」 | **S**：约 120 行（XML 解析 + 引用解析 + 交给 C1），但**价值最低**（厂商极窄、无真实样本） |
| C5 | **Parquet** | `.parquet` | 1（1 验证） | Apache Parquet Format Specification（公开） | Apache-2.0（已核实） | `pyarrow`（Apache-2.0）；`fastparquet`（BSD-3） | 容器（列式）；Thrift 元数据 + page 编码 + snappy/zstd | **可入库**：`pyarrow` 自造小表（我们的产物） | **S/M**：约 200 行 + **强依赖 pyarrow**；**零依赖不可行**（snappy/zstd + Thrift） |
| C6 | **OpenSpecy `.rds`** | `.rds` | 3（3 验证，全部） | R *Serialization Formats*（R Internals 手册，公开） | R 为 GPL-2+；**格式文档可读**，实现独立（已核实文档公开） | `rds2rust`（Rust，crates.io 元数据未声明许可 → **待核实**） | 容器（gzip + R 序列化） | **可入库**：用 R `saveRDS()` 自造，或自造字节 | **M**：约 450 行（R 序列化 SEXP 解析），**可纯标准库** |
| C7 | **Allotrope ADF** | `.adf` | 4（0 验证 / 2 部分 / 2 blocked） | Allotrope Framework 技术报告（docs.allotrope.org，公开可读） | **待核实**（Allotrope 的规范再分发条款未确认） | 无独立 MIT 实现（allotropy 只做 ASM，不做 ADF） | 容器（HDF5 + RDF/Turtle） | **只能合成**：自造最小 ADF（HDF5 三个顶层组）；**不引厂商 ADF** | **L**：约 500 行，且**依赖 HDF5**；nirs4all 自己也只有 0 个验证变体 |
| C8 | **ANDI/MS 检测+拒绝** | `.cdf`, `.nc` | 1（拒绝） | ASTM E1947（**付费标准**）；NetCDF 载体公开 | ASTM 标准**不可再分发** | 无（拒绝路径不需要参考实现） | 容器识别 | 不需要 fixtures：用 netCDF 头变量名（`scan_acquisition_time`/`mass_values`）判定 | **XS**：约 40 行（嗅探规则 + 明确错误信息） |
| C9 | **mzML 检测+拒绝** | `.mzML`, `.mzMLb` | 2（1 拒绝 / 1 out of scope） | HUPO PSI mzML 规范（公开）；schema 许可**待核实**（仓库未见 LICENSE） | 待核实 | `pymzml`（MIT，仅作对照） | XML 识别 | 不需要：嗅探 `<mzML` 命名空间即可 | **XS**：约 40 行 |

---

## 2. 批次 D 逐行规格

| # | 格式 | 扩展名 | 变体 | 公开规格来源 | 规格许可 | 可用的 MIT/BSD 参考 | 读取方式 | fixtures 策略 | 工作量 |
|---|---|---|---|---|---|---|---|---|---|
| D1 | **Princeton TriVista TVF** | `.tvf` | 8（8 验证，全部） | **无官方规范**；实测为 XML + ASCII 帧（nirs4all 格式页明确描述） | 无 | `rosettasciio`（GPL-3，仅文档）；**可参考其公开的格式页** | **文本/XML**（不是二进制） | **可入库**：自造 TVF XML（我们生成），真实样本不入库 | **S**：约 250 行（XML + 多帧/时间序列/线扫/地图） |
| D2 | **DigitalSurf SUR/PRO** | `.sur`, `.pro` | 5（5 验证） | 无公开规范（MountainsMap 私有）；仅有 RosettaSciIO 格式页 | 无 | `rosettasciio`（GPL-3，只读文档） | 二进制（含谱 + 高度面） | **只能合成**；真实文件不可再分发 | **L**：约 700 行，变体多、字段密集 |
| D3 | **Hamamatsu HPD-TA IMG** | `.img` | 2（2 验证） | 无公开规范；HPD-TA 商业软件 | 无 | `rosettasciio`（GPL-3，只读文档） | 二进制；2D 时间分辨图像（`x` 波长/像素、`y` 时间/位置） | **只能合成** | **M/L**：约 400 行 + **依赖数据模型支持二维信号**（立方体表达力） |
| D4 | **Raman Open Database `.rod`** | `.rod` | 1（1 验证） | CIF 1.1 / CIF2（IUCr 公开）+ ROD 数据字典（公开） | COD/ROD 数据 **CC0**（已核实：COD 明文声明 public domain / CC0） | 无专用库；CIF 是文本 | 文本（CIF 环） | **可入库真实样本**：ROD 的 CC0 谱可直接入库并署名 | **S**：约 180 行（只读 Raman shift/intensity 环 + 标量字段） |
| D5 | **AnIML XML** | `.animl` | 5（2 验证 / 2 规划 / 1 blocked） | AnIML 规范与 schema（animl.org，公开）；ASTM E2876 付费 | schema 许可**待核实**；ASTM 标准不可再分发 | 无 | XML（`SeriesSet`） | **只能合成**：schema 公开，可自造合规 XML；真实文件稀少 | **M**：约 300 行（命名空间 + SeriesSet 定位 + 拒绝路径） |
| D6 | **ASM JSON** | `.json` | 3（2 验证 / 1 规划） | Allotrope ASM schema（公开）；`allotropy` 的 `SUPPORTED_INSTRUMENT_SOFTWARE` | ASM schema 许可**待核实**；`allotropy` 代码 **MIT**（已核实） | **`allotropy`（MIT）**——唯一可直接读代码的参考 | 文本/JSON | **可入库**：用 allotropy 的 MIT 示例 JSON | **S/M**：约 250 行（读：plate-reader 路径；**同时是写格式候选**） |
| D7 | **WiTec WIP/WID** | `.wip`, `.wid` | 5（1 验证 / 1 部分 / 3 blocked） | 无公开规范；官方 SDK 需授权 | 无 | `ramantools`（MIT，但**调用 WITec SDK**）；`pynxtools-raman`（Apache-2.0，只做 ASCII 导出） | 容器（项目树） | **不能入库原生 `.wip`**；ASCII 导出走 `row-spectral-table` | **XL（原生）/ XS（不做）**：建议**检测 + 拒绝 + 提示导出**，约 60 行 |
| D8 | **mzML MS1** | `.mzML` | 2（1 拒绝 / 1 规划） | HUPO PSI mzML 1.1.0（公开） | 待核实 | `pymzml`（MIT） | XML + base64(zlib) | **可入库**：PSI 官方测试文件（**许可待核实**）；或自造 | **M**：约 400 行（MS1 谱图层），**纯标准库可行** |

---

## 3. C 批 extras 政策（重点）

### 3.1 三级依赖模型

| 层级 | 定义 | 包含 | 对用户的影响 |
|---|---|---|---|
| **Tier 0** | 纯标准库 + numpy，核心包必装即用 | NetCDF classic、MAT v5、RData、OpenSpecy `.rds`、mzML（若做）、ANDI 检测、TVF、ROD、AnIML、ASM | `pip install spectra-io` 即可读 |
| **Tier 1** | 可选 extras，缺依赖时**能嗅探、不能读**，报错带安装提示 | HDF5、MAT v7.3、NetCDF-4、Parquet、ADF、FGI、Hamamatsu（若需 h5） | `pip install spectra-io[hdf5]` |
| **Tier 2** | 不做，只检测并拒绝 | WiTec 原生 `.wip`、ANDI/MS 数据、mzML@1.0、Perten DA | 明确错误 + 引导导出 |

### 3.2 每个格式的依赖与懒加载

| 格式 | 需要什么依赖 | 是否可选 | 懒加载方式 | 缺依赖时的行为 |
|---|---|---|---|---|
| HDF5 | `h5py>=3.8`（BSD-3） | 是（`[hdf5]`） | 插件模块顶层**不 import h5py**；`reader()` 内 `_require_extra("h5py", "hdf5")` | 嗅探仍成功（读文件头 8 字节 `\x89HDF\r\n\x1a\n`），读取抛 `MissingExtraError("需要 spectra-io[hdf5]")` |
| NetCDF（NC4） | 复用 `h5py` | 是 | 同上，按 `\x89HDF` + `_NCProperties` 属性判定为 NC4 | 同 HDF5 |
| NetCDF（classic） | **无** | — | 直接标准库 `struct` | — |
| MAT v7.3 | 复用 `h5py` | 是 | 按文件头 `\x89HDF` + `#refs#`/`#subsystem#` 判定 | 同 HDF5 |
| Parquet | `pyarrow>=14`（Apache-2.0） | 是（`[parquet]`） | 同上 | 嗅探靠尾部 `PAR1` 魔数；读取抛 `MissingExtraError` |
| ADF | `h5py`（+ 自研 Turtle 子集） | 是 | 同 HDF5 | 同 HDF5 |
| FGI | `h5py` + 标准库 XML | 是 | 同 HDF5 | XML 可读，载荷缺依赖时报错 |
| OpenSpecy `.rds` | **无** | — | gzip + 自研 SEXP 解析 | — |
| ANDI / mzML 拒绝 | **无** | — | — | — |

### 3.3 懒加载的硬约束（给架构师）

1. **entry point 只声明，不 import**：`FormatPlugin.reader` 是函数引用，模块内不出现 `import h5py`。这样 `spectra-io formats` 在无 extras 环境下不会崩。
2. **嗅探与读取分离**：`magic` 只是字节，永远可用 → 用户能看到「这个文件我们支持，但你需要装 extras」，而不是「未知格式」。
3. **错误类型要可分辨**：新增 `MissingExtraError(PluginError)`，携带 `extra` 名与 pip 命令；CLI 捕获后打印安装提示而不是 traceback。
4. **契约测试要覆盖「无 extras」路径**：CI 默认 job 只装 numpy，断言「20+ 个插件全部可注册 + 容器类插件读取时抛 MissingExtraError」；extras job 才跑真实解析。这是保住「零依赖」声明的唯一办法。
5. **不把 extras 写进必装**：`pyproject.toml` 的 `dependencies` 永远只有 `numpy`；extras 用 `[project.optional-dependencies]`。
6. **extras 命名对齐格式名**：`[hdf5]`、`[netcdf]`、`[parquet]`、`[containers]`（= h5py + pyarrow），不要造 `[full]` 这种含糊名字。

### 3.4 纯标准库可行性判定（逐项）

| 格式 | 纯 numpy/标准库可行？ | 判断依据 |
|---|---|---|
| NetCDF classic（CDF-1/2/5） | **可行** | 头 + 维度/变量表 + 记录维，无压缩；约 500 行 |
| MAT v5 | **可行**（0.2.0 已定） | `miCOMPRESSED` 用 `zlib`；`miMATRIX` 类型码明确 |
| MAT v7.3 | **不可行** | 就是 HDF5 |
| HDF5 | **不可行（不建议）** | superblock v0–v3 + object header v1/v2 + B-tree v1/v2 + local/global heap + filter pipeline。即使只做未压缩子集也要 2000+ 行，且遇到 gzip/shuffle 数据集直接失败，覆盖不了真实文件 |
| NetCDF-4 | **不可行** | HDF5 |
| Parquet | **不可行** | Thrift Compact 协议 + RLE/字典编码 + snappy/zstd（后者需 C 库） |
| OpenSpecy `.rds` | **可行** | gzip 解压 + R SEXP 结构；约 450 行 |
| ADF | **不可行** | HDF5；RDF 部分倒可用标准库 |
| mzML（MS1） | **可行** | XML + base64 + zlib；但属批次 D，非 1.0 必须 |
| ANDI（拒绝） | **可行** | 只读 CDF 头与变量名 |

> **一句话**：C 批真正的依赖只有 `h5py` 和 `pyarrow`；`netCDF4` 不必引入（classic 自研、NC4 走 h5py）。

---

## 4. fixtures 策略汇总（能否合法入库）

| 类别 | 格式 | 能否入库真实文件 | 说明 |
|---|---|---|---|
| **可入库真实样本** | Raman Open DB `.rod` | ✅ CC0 | 唯一「真实 + 可再分发」的一项，应优先做 |
| | ASM `.json` | ✅（allotropy MIT 示例） | 需署名 |
| | JCAMP（批次外） | ✅ IUPAC 测试套件 MIT | 已在上轮建议 |
| **只能自造（我们的产物）** | HDF5、NetCDF、MAT v5/v7.3、RData、Parquet、`.rds`、TVF、AnIML | ✅ 自造可入库 | 关键：**生成器入库、生成物小样本入库**，与现有 `tools/fixtures-gen` 一致 |
| | ADF、FGI | ⚠️ 自造可入库 | 但「自造」不等于「合规」，规范覆盖率无法自证 |
| **只能合成、真实样本不可分发** | DigitalSurf、Hamamatsu、WiTec 原生 | ❌ | 合成样本只能证明代码路径，不能升 L2 |
| **不可入库 / 不可读** | ANDI（ASTM 付费标准）、Perten DA | — | ANDI 只做拒绝，不需要样本 |
| **不得引用的样本** | Eigenvector corn `.mat` | ❌ | non-commercial research 条款 |
| | RosettaSciIO 测试文件（GPL-3） | ❌ | 传染风险 |

**L2 上限结论**：C/D 批里能到 L2 的只有 **ROD、ASM、以及自造的容器类（HDF5/NetCDF/MAT/Parquet/.rds/TVF/AnIML）**；DigitalSurf、Hamamatsu、WiTec 原生、ADF、FGI 在拿到可分发样本前**永远停在 L1**，必须在支持矩阵里如实标注。

---

## 5. 许可审计

### 5.1 结论表

| 对象 | 许可 | 能否读代码 | 能否抄规范表格进 docs | 风险 |
|---|---|---|---|---|
| HDF5 规范 + `h5py` | HDF5 License（BSD 风格）/ BSD-3 | 可（但我们只作可选依赖） | 可 | 低 |
| NetCDF 规范 + `netCDF4` | 公开规范 / BSD-3 | 可 | 可 | 低 |
| Parquet 规范 + `pyarrow` | Apache-2.0 | 可 | 可 | 低 |
| MAT 规范 | MathWorks 公开 PDF | 可（scipy 仅对照） | **待核实**（MathWorks 版权声明） | 中 |
| R 序列化 | R 文档公开；R 本体 GPL-2+ | 可读文档，实现独立 | 可（描述性引用） | 低 |
| Allotrope ADF | 规范**待核实** | 无参考实现 | **不要整段翻译** | 中 |
| Allotrope ASM + `allotropy` | schema **待核实**；代码 **MIT** | 可（MIT） | 如 schema 许可不明，只写字段名 + 链接 | 中 |
| AnIML | schema **待核实**；ASTM E2876 付费 | 无参考实现 | **不要整段翻译** | 中 |
| mzML | schema **待核实**（仓库无 LICENSE 文件）；`pymzml` MIT | 可读 pymzml | 待核实 | 中 |
| ANDI/MS | **ASTM E1947 付费，不可再分发** | 不适用（只做拒绝） | **不可**引用标准正文 | 低（拒绝路径不依赖正文） |
| TriVista / DigitalSurf / Hamamatsu / WiTec | 无公开规范；RosettaSciIO GPL-3 | **不可读代码**，只读其公开格式页 | 不可 | 中高 |
| ROD / COD | **CC0** | — | 可 | 低 |
| OpenSpecy `.rds` | R 序列化格式 + OpenSpecy 数据（许可待核实） | `rds2rust` 许可**待核实** | 可（格式本身） | 中 |

### 5.2 红线（写给评审用）

1. **ASTM 标准（E1947、E2876）不可再分发**：不能把标准正文、字段表截图或大段翻译放进 `docs/formats/`。只能写「依据 ASTM E1947 的公开描述，变量名如下」并给标准编号。
2. **ADF/AnIML/ASM 的 schema 许可未确认前**，`docs/formats/*.md` 只写字段名与语义，附官方链接；**不复制 schema 片段**。
3. **RosettaSciIO 是 GPL-3**：TriVista / DigitalSurf / Hamamatsu 的字段布局只能通过**自造文件 + 试错**得到，不能读它的 `rsciio/` 源码；可以用它的**文档页**（公开网页）作为「存在性证据」。
4. **`rds2rust` 的 crates.io 元数据没有 license 字段**（已核实：`license=None`）→ 在确认前不读其源码，`.rds` 走 R Internals 文档自研。
5. 每个新插件在 `docs/provenance.md` 增加一行：`读了什么（文档/试错）→ 置信度 → 未验证的部分`。

---

## 6. 排序与决策点

### 6.1 建议顺序（1.0.0 窗口内）

1. **C9 / C8（拒绝路径）**：mzML、ANDI 各约 40 行 → **一天内可完成**，先把「检测并拒绝」的口径立起来。
2. **C3 MAT v7.3**：只做识别 + 路由到 HDF5，等 C1 落地即完成。
3. **C1 HDF5 + extras 机制**：这一项是 C 批的**总开关**（C2 的 NC4、C3、C4、C7 全部依赖它）。必须先把 `MissingExtraError` + 懒加载 + 「无 extras 的 CI job」做出来。
4. **C2 NetCDF classic**（Tier 0，标准库自研）→ 与 C1 并行，互不阻塞。
5. **C6 OpenSpecy `.rds`**（Tier 0，唯一让 NIR/Raman 生态互通的容器）。
6. **C5 Parquet**（`pyarrow` extras，成本低）。
7. **D4 ROD** → **D1 TriVista** → **D6 ASM**（三个都能拿到可入库样本、且成本 S）。
8. **D5 AnIML**、**C7 ADF**（规范重、样本缺）。
9. **D8 mzML MS1**（如需超越 nirs4all）。
10. **D2 DigitalSurf / D3 Hamamatsu / C4 FGI / D7 WiTec**：**1.0.0 之后再排**，理由是无公开规范或无样本，做了也只能是 L1。

### 6.2 需要拍板的三点

| # | 决策 | 选项 | 建议 |
|---|---|---|---|
| 1 | HDF5 是否进 1.0.0 | A 进（带 extras）；B 推到 1.1；C 自研未压缩子集 | **A**。它是 C2/C3/C4/C7 的前置，越晚做后面越堵；自研（C）会掉进「覆盖不了真实文件」的坑 |
| 2 | 是否做「拒绝」清单 | A 只对 mzML/ANDI 拒绝；B 扩展成通用「已知但拒绝」机制 | **B**。一次做对，WiTec 原生、Perten DA 都能复用同一机制与错误文案 |
| 3 | WiTec 原生是否彻底放弃 | A 放弃（检测+拒绝）；B 走厂商 SDK 可选依赖 | **A**。SDK 需授权，与 MIT 分发冲突 |

---

## 7. 待核实（不要写进对外文档）

- Allotrope ADF 规范的许可与再分发条款（docs.allotrope.org 未显示明确许可）。
- Allotrope ASM schema 的许可（`allotrope/asm-schemas` 仓库地址 404，未找到正确路径）。
- AnIML schema 的许可（`AnIML/animl-core` 404）。
- HUPO-PSI mzML 仓库的 LICENSE（页面未显示）。
- `rds2rust` 的许可证（crates.io `license=None`）。
- MathWorks MAT 规范 PDF 的再分发条款。
- FGI 是否存在任何公开规范（目前只见到 nirs4all 的自述）。
- DigitalSurf / Hamamatsu / WiTec 是否有可申请的官方格式说明（厂商文档）。
