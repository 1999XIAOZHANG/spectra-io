# spectra-io v1 产品方案

> 角色：产品经理（只做定义与范围，不改产品代码）
> 基线：`37da027`，20 个格式插件、4 个可写格式、`docs/formats/catalogue.json` 56 项（20 已实现 / 36 待实现）
> 待合入前提：架构师的检测层重构（Probe/Detection 分离、注册单一真源、Agilent/OMNIC 误判修复，199 测试）合并后，v0.1.0 才有发布条件

---

## 0. 结论先行

1. **「最全」必须换口径**：不用「支持多少扩展名」计数，改用 **L0–L4 分级 + 「L2+ 格式家族数」**。按扩展名计，我们永远追不上 nirs4all-formats 的 66 项目录；按「同一 `Dataset` 下、有真实文件验证的厂商私有格式家族数」计，这个第一是可以做到且可被第三方核对的。
2. **v1 不新增任何格式**。v1 = `0.1.0`，内容只有三件事：数据接口 v2 冻结、20 个插件零回归迁移、4 个写格式行为不变。格式扩张的前提是模型装得下，否则每加一个格式就要返工一次。
3. **数据模型 v2 取「最小充分集」**：命名轴 + 测量角色（sample/background/interferogram…）+ 可选 N 维数据块 + 机器可读的验证等级。不做通用 N 维容器、不做流式/惰性加载——这两项会把格式扩张拖死。
4. **格式扩张走「复用优先」**：先吃能复用 `spectral-table` / CSV 的文本导出格式（成本 S），私有二进制（FOSS NSAS、BUCHI NIRCal）成本 L 但用户价值最高，放在 P1 但不阻塞 1.0 的数量口径。
5. **HDF5 / NetCDF / MAT v7.3 / Allotrope 与「仅 numpy」正面冲突，必须现在定政策**；不定，v0.2 就会卡在这里（这是本方案唯一要求立刻拍板的技术—产品边界）。
6. **最大风险不是代码，是验证**：仓库当前 0 个真实仪器文件，「覆盖 56 种」无法被任何人检验。把「真实样本通道」产品化（外部 fixtures + sha256 登记 + opt-in CI）比再加 5 个读取器更值钱。

---

## 1. 产品定义

### 1.1 「最全」拆成三层

| 层 | 含义 | 可测指标 | 现状 |
|---|---|---|---|
| 广度 | 覆盖多少厂商/标准家族 | **格式家族数**（厂商 × 数据模态） | 20 格式 ≈ 17 家族 |
| 深度 | 同一家族内读得全不全（变体、块、元数据） | 每个家族的变体覆盖表 | 单格式深（OPUS 块配对、SPC 0x4B/4C/4D、JWS OLE2），但**全部只有合成样本** |
| 表达力 | 读进来之后能不能「不丢信息地装下」 | 能表达的测量结构种类 | 1 轴 + (n,) / (n, n_series)，装不下样品/背景/干涉图、立方体、变长序列 |

**定义**：一个格式家族算「被覆盖」，当且仅当达到 **L2**。

### 1.2 判定标准（L0–L4）

| 等级 | 名称 | 判据 |
|---|---|---|
| L0 | 未支持 | 不在注册表 |
| L1 | 可读 | 嗅探 + 读出主数据；有合成样本测试；`Dataset` 契约测试通过 |
| L2 | 已覆盖 | L1 + **≥3 个真实仪器文件**验证 + 主要变体 ≥2 种；支持矩阵标注 `real` |
| L3 | 语义完整 | L2 + 关键元数据不丢（厂商字段原名保留）+ 该格式的真实测量结构（样品/背景、多通道、地图）能完整表达 + 可无损转出到 JCAMP/CSV |
| L4 | 交叉验证 | L3 + 与厂商软件导出的数值对齐（容差入 conformance 的 `tolerances`） |

对外只说两个数：**L1+ 家族数**、**L2+ 家族数**。不对外说「支持 N 种格式」而不带等级——这是当前 README 最大的可攻击点。

### 1.3 覆盖单元：家族而不是扩展名

家族 = 厂商 × 数据模态。例如 Thermo 算 2 个家族（FT-IR：SPA/SPG/SRS；GC-IR/Raman：SPC），Bruker 算 1 个家族（FT-IR/NIR：OPUS + DPT 导出同族）。这样计数不会被「一个厂商十个导出后缀」虚增，也能直接回应用户的问题「你们支持 Bruker 吗」。

### 1.4 v1（0.1.0）目标范围

**包含**

- 数据接口 v2：见 §3.1 的 8 条需求，含向后兼容层
- 现有 20 个插件在新模型上迁移，**外部行为零变化**
- 写能力维持 4 个（JCAMP-DX / CSV / NPY / GRAMS），不扩
- 验证等级进入数据结构与支持矩阵（`verification` 字段），对外诚实标注 `synthetic`
- 文档：`data-model.md`、`capabilities.md`、支持矩阵、CHANGELOG、README 表格同步

**不包含**

- 任何新格式（含 P0）
- 降序轴的原生支持（v1 只记录原始顺序，规范仍是升序）
- 大文件流式/内存映射、并行读取
- 厂商二进制写回（永久 out of scope，见 D3）
- 质谱完整语义（mzML 只在 v0.3 做 MS1 谱图层，见 D6）

### 1.5 明确不做

- 不做数据处理/预处理算法（基线校正、SNV、PCA）——那是 nirs4all / SpectroChemPy 的领域，我们只做「进得来、出得去」
- 不做仪器控制/采集
- 不捆绑任何厂商 SDK 或样本文件

---

## 2. 格式优先级清单

### 2.1 排序方法

每项按四维打分后排序：**V** 用户价值（1–5，看 NIR/FT-IR 用户群规模与请求热度）、**C** 实现成本（S ≤1 周 / M / L）、**R** 许可与 provenance 风险（0–3）、**U** 复用度（能否直接用 `spectral-table`/`ole2`/xlsx 等已有解析器）。

> 与现有 catalogue 的核心差异：catalogue 的 P1 有 20 项，等于没有优先级。本方案把 P1 收敛到 10 项，其余降级（见 §2.5）。

### 2.2 P0（0.2.0 必须完成，4 项）

| 格式 | V | C | R | U | 理由 |
|---|---|---|---|---|---|
| `matlab` MAT v5/v7 | 5 | M | 0 | 中 | 化学计量/NIR 事实上的交换格式；zlib 在标准库，不引入依赖；v7.3 是 HDF5，见 D1 |
| `buchi-nircal` | 5 | L | 1 | 中 | BUCHI NIR 在食品/制药 NIR 装机量大，且竞品只有 scoped 支持；是「深度差异化」最好的展示位 |
| `excel`（仅 `.xlsx`） | 5 | S | 0 | 高 | 实验室最常见的交付格式；xlsx = zip + XML，标准库即可；`.xls`(BIFF8) 本就该拒 |
| `asd`（Malvern ASD） | 4 | M | 1 | 中 | 野外/农业 NIR 与遥感的事实标准，用户群与现有 NIR 用户高度重叠 |

**为什么把 `excel`、`asd` 从 P1 提到 P0**：两项都是「用户第一次试用就会撞上」的格式，成本远低于 `buchi-nircal`，却能把 0.2.0 的可用性从「能读仪器私有文件」变成「能读用户手头所有文件」。

### 2.3 P1（0.3.0–0.4.0，10 项，分三批）

**批次 A：文本/导出类（成本 S，复用 `spectral-table`，一个迭代可完成 5 个）**

| 格式 | V | 理由 |
|---|---|---|
| `ocean-optics` | 4 | 微型光谱仪保有量最大，导出以文本为主 |
| `spectral-matrix` | 3 | 通用表格，复用度高，顺带覆盖 Foss/Metrohm/VIAVI 的导出 |
| `viavi-micronir` | 3 | 手持 NIR，`.sam` + CSV 导出，export 路径可复用 |
| `svc-ger-sig` | 3 | 遥感/地物光谱，文本导出 |
| `unscrambler` | 3 | CAMO 用户群稳定，CSV 导出即通 |

**批次 B：NIR 私有二进制（成本 L，价值最高）**

| 格式 | V | 理由 |
|---|---|---|
| `foss-winisi` | 5 | FOSS 是全球 NIR 装机量最大的厂商之一；先做文本/导出路径 |
| `foss-nsas-da` | 4 | 与 WinISI 同源知识，做完 WinISI 后边际成本下降 |

**批次 C：结构复杂、依赖模型 v2**

| 格式 | V | 理由 |
|---|---|---|
| `witec-wip` | 4 | Raman 成像，是检验立方体表达力的第一个真实用例 |
| `mzml` | 3 | 质谱入口；只在 MS1 谱图层做，避免把模型拖进 scan/chromatogram 层级 |
| `metrohm-vision` | 3 | 滴定/光谱一体机，工业用户 |

**条件项（政策决定后立刻进 P1）**：`hdf5`、`netcdf`、`allotrope-asm`、`allotrope-adf`、`openspecy`、`animl`。这 6 项不是优先级问题，是 D1 的政策问题。

### 2.4 P2 / P3

- **P2（1.x，按需求驱动）**：`trivista-tvf`、`felix-f750`、`pp-systems-unispec`、`siware-api`、`erdas-lan`、`fgi-hdf5-xml`、`hamamatsu-img`、`digitalsurf`、`raman-open-database`、`sun-photometers`、`parquet`、`foss-nsas-binary-research`、`foss-nsas-workflow`
- **P3（观望/仅记录）**：`andi-ms`、`siware-neospectra`、`unscrambler-reverse-engineering`
- **不进路线图**：依赖厂商 SDK 才能读的格式、需要厂商授权的加密容器

### 2.5 对 catalogue 的具体调整

| 项 | 现状 | 建议 | 理由 |
|---|---|---|---|
| `excel` | P1 | **P0** | 成本 S、需求最高 |
| `asd` | P1 | **P0** | 与 NIR 主用户群重叠 |
| `hdf5` / `netcdf` | P2 | **条件 P1** | 现有 P2 是被「零依赖」政策挤下去的，不是价值低 |
| `allotrope-adf` / `allotrope-asm` / `animl` / `openspecy` | P1 | **条件 P1 / P2** | 规范复杂、用户极少、生态在 R/Java；等模型 v2 + 可选依赖政策 |
| `trivista-tvf` / `felix-f750` / `pp-systems` / `siware-api` / `erdas-lan` | P1 | **P2** | 长尾装机量，先看请求数 |
| `parquet` | P2 | **P2（保持）** | 不是仪器格式，是我们自己的分发格式，需求来自数据科学用户 |

---

## 3. 版本路线

### 3.1 数据接口 v2 的需求（产品口径，不含实现）

| # | 需求 | 要解决的现实问题 |
|---|---|---|
| DM1 | **命名轴列表**：一个数据集可有多个轴（wavenumber、time、detector、x、y），每轴带 name/unit/label | 样品谱与背景谱的 x 不同、立方体有 3 个轴 |
| DM2 | **测量角色 `role`**：`sample` / `background` / `reference` / `interferogram` / `dark` / `white` / `derivative` / `unknown` | OPUS 一个文件里同时有样品谱、背景谱、干涉图；现在只能混成 `n_series`，语义丢失 |
| DM3 | **数据块可为 N 维**（1–3 维即可，上界写进契约） | 高光谱立方体 (ny, nx, nλ)、Raman map |
| DM4 | **变长序列的显式表达**：NaN 填充 + `valid_length`，或 block 列表 | 动力学/kinetics 每条谱点数不同；现在只能截断 |
| DM5 | **向后兼容**：`x` / `y` / `z` / `n_series` / `to_2d()` / `series()` / `select()` / `mean()` 语义不变，`Dataset(x=..., y=...)` 仍可构造 | 已有 199 个测试与 README 的 5 行示例不能破 |
| DM6 | **验证等级进结构**：`Provenance.verification ∈ {synthetic, real, cross-checked}`，由插件/维护者声明 | 支持矩阵要自动生成 L0–L4，不能靠手写文档 |
| DM7 | **降序轴的元信息**：`Axis.direction` 只做记录，规范仍是升序 | FT-IR 原始数据 4000→400，用户在导出时经常要求还原 |
| DM8 | **降维/导出规则**：多维 `to_table()` 的列命名与索引列规则写进契约 | `convert` 现在假设 1D/2D，多维会静默出错 |

### 3.2 版本表

| 版本 | 主题 | 内容 | 出口条件 |
|---|---|---|---|
| **v0.1.0** | 接口冻结 | §1.4 全部；20 插件迁移；4 写格式不变 | §3.3 八条验收全绿 + 合并到 main + tag |
| **v0.2.0** | P0 四格式 | `matlab` / `buchi-nircal` / `excel(xlsx)` / `asd`；L1+ 家族 17→21 | 每格式 L1 + 至少 1 个 L2（若 D5 通过） |
| **v0.3.0** | NIR 深化 | `foss-winisi`、`foss-nsas-da`、`ocean-optics` + 批次 A 的 5 个文本格式；L1+ 家族 ~27 | 文本类格式全部 L2 |
| **v0.4.0** | 成像/质谱 | `witec-wip`、`mzml(MS1)`、`metrohm-vision`；立方体端到端（读→转出→可视化表格） | 立方体与 map 各有 1 个 L3 |
| **v1.0.0** | 对外承诺 | **L1+ ≥ 40 格式 / ≈30 家族；L2 ≥ 25 格式 / ≈20 家族**；写能力加 MAT + XLSX；API 稳定性承诺 | 连续两个 minor 无破坏性变更；支持矩阵公开等级 |

### 3.3 v0.1.0 验收标准（可直接当 DoD）

| # | 验收项 | 判据 |
|---|---|---|
| AC1 | 回归 | 合并后 199 个测试零失败、零新增 skip；`ruff` clean |
| AC2 | 新表达能力 | 四类结构各有 ≥1 合成样本 + 往返测试：①样品/背景/干涉图同文件 ②2D map ③3D 立方体 ④变长 kinetics |
| AC3 | 跨插件契约 | conformance 对 20 个插件参数化断言轴/角色/形状/验证等级，全部通过 |
| AC4 | 依赖纪律 | 运行时仍仅 numpy（契约测试守），`uv.lock` 无新增运行时依赖 |
| AC5 | 兼容 | README「快速上手」5 行代码不改可跑；`n_series` / `to_2d()` 结果与旧版一致 |
| AC6 | 文档 | `data-model.md`、`capabilities.md`、支持矩阵、CHANGELOG、README 表格全部同步；catalogue 增 `verification` 字段 |
| AC7 | 发布 | 20 包版本一致为 0.1.0；`pip install spectra-io` + 单个格式包可跑通 read/convert |
| AC8 | 可回滚 | 合并前 main 绿，合并后 CI 绿；不使用 `--no-verify` 绕过 |

### 3.4 每个格式的完成定义（Quality Gate）

一个格式只有同时满足以下才算「完成」，否则不进支持矩阵：

1. 有 `constants.py` 单一结构真源，字段偏移有出处（`docs/provenance.md` 记录置信度）
2. 合成样本生成器 + 至少 1 个「每个字段赋不同值」的对抗样本（防字段串位）
3. 嗅探有正向用例与至少 1 个**同类格式的负向用例**（Agilent/OMNIC 误判就是缺这个）
4. L1 契约测试通过；声明 `verification` 等级
5. `docs/capabilities.md` 写明「明确不支持的部分」
6. 不新增运行时依赖、不复制参考项目代码

### 3.5 里程碑（按门禁，不按日期）

- **M1 接口评审**：§3.1 八条需求冻结，架构师方案对齐，DM1–DM8 各有一条测试对应
- **M2 迁移完成**：20 插件在新模型上跑通，外部行为零变化
- **M3 契约加固**：conformance 覆盖新能力；误判负向用例库建立
- **M4 文档与发布物**：支持矩阵重生成、catalogue 加 `verification`、CHANGELOG
- **M5 合并 main**：AC1–AC8 全绿，tag 0.1.0

---

## 4. 竞品对比与差异化

### 4.1 对比表

| 维度 | spectra-io | nirs4all-formats | RosettaSciIO | SpectroChemPy |
|---|---|---|---|---|
| 目录规模 | 20 格式 / 17 家族（56 项目录） | 66 项目录 / ≈58 家族 / 40+ readers | 42 种 | 十余种 |
| 语言/绑定 | 纯 Python | Rust 核心 + Py/R/WASM | Python | Python |
| 许可 | **MIT** | CeCILL-2.1 OR AGPL-3.0 | GPL-3.0 | CeCILL-B（混合） |
| 运行时依赖 | **仅 numpy** | 编译产物 | 重（h5py/dask 等） | 中（scipy/pandas 等） |
| 闭源商用可嵌入 | **可以** | 否（AGPL 分支） | 否（GPL） | 受限 |
| 数据模型 | `Dataset`：轴 + 数组（v2 加角色/多维） | 统一 records 模型 | 各家对象 + 信号层 | N-D 数据集（强） |
| 真实文件验证 | 0（全合成） | 有 golden | 有 | 有 |
| 写能力 | 4 种 | 部分 | 部分 | 部分 |
| 扩展方式 | entry points，第三方可发独立包 | 需改核心 | 需改核心 | 需改核心 |
| 生态 | 无 | 与 nirs4all 流程绑定 | HyperSpy 生态 | 自带分析套件 |

### 4.2 差异化（护城河）

1. **MIT + 零依赖核心**：可嵌进闭源商业软件、可逐行审计供应链。这是 AGPL/GPL 竞品结构上做不到的，也是我们唯一无法被「多写几个 reader」追平的优势。
2. **一格式一发行包 + entry points**：厂商/第三方可以自己发 `spectra-io-<vendor>`，核心一行不改。竞品都要改核心才能加格式。
3. **模型显式表达「测量结构」而非「数组 + 元数据」**：role/轴/立方体进契约，竞品的 records 模型在语义上更松。
4. **合成样本 + provenance 政策**：仓库不含厂商文件、每个字节断言有出处与置信度。这在合规敏感的企业采购里是加分项。
5. **catalogue 单一真源驱动路线图**：56 项候选池 + 优先级 + 验证等级机器可读，进度可被外部核对。

### 4.3 短板（必须承认，别在 README 里硬吹）

- 数量落后：20 vs 40+/42/66
- 真实文件验证 0：所有「支持」目前只是「按规格实现对」
- 表达力刚补：立方体/样品-背景在 v2 之前装不下
- 无生态：没有分析流程、没有可视化、没有 HyperSpy/dask 互操作

### 4.4 借鉴清单（只借鉴设计，不引依赖、不抄代码）

| 来源 | 借鉴什么 | 明确不做 |
|---|---|---|
| nirs4all-formats | 目录/家族的组织方式、conformance + `tolerances` + `known_skips` 的门禁思路 | 不引 Rust 核心、不抄代码、不引其样本 |
| RosettaSciIO | 「一种格式一个 reader + 统一信号层」的接口分层、测试矩阵组织 | 不学其 GPL 许可与重依赖 |
| SpectroChemPy | N-D 数据集与坐标轴的表达方式（DM1/DM3 的参考） | 不做分析算法，不引 scipy |
| cheminfo/spc-parser | 逐文件 `PROVENANCE`（sha256 + 来源 + 许可）的样本合规范式 | 不复制其样本 |
| bsenkel/spc-spectra | 「每个字段赋不同值」的对抗样本生成思路 | — |

许可红线：AGPL/GPL/LGPL 项目（nirs4all-formats、rohanisaac/spc、brukeropusreader、spectrochempy-omnic）**只读格式事实，不读代码**；每个新插件的 `docs/provenance.md` 条目必须写明「读了什么、写了什么置信度」。

---

## 5. 风险与需要确认的决策点

### 5.1 风险

| # | 风险 | 影响 | 应对 |
|---|---|---|---|
| R1 | 模型 v2 过度设计，拖慢格式扩张 | 高 | 最小充分集（DM1–DM8 之外的字段一律不进 v0.1）；每加一个维度必须有真实样本证明 |
| R2 | 真实文件为 0，「全」不可验证 | 高 | 把「真实样本通道」产品化（D5）；对外只用 L2 口径 |
| R3 | HDF5/NetCDF 政策悬空 | 高 | D1 立刻拍板，否则 v0.2 卡死 |
| R4 | 竞品数量压制舆论 | 中 | 换口径（家族 + 等级），用「单格式深度 + MIT + 零依赖」叙事 |
| R5 | 许可污染 | 高 | provenance 逐条记录 + review checklist；参考项目只读事实 |
| R6 | FOSS/BUCHI 二进制无稳定公开规格，反复返工 | 中 | 先做文本/导出路径，二进制标 `experimental`，用真实样本回归 |
| R7 | pre-alpha 期破坏性变更伤早期用户 | 中 | 0.1.0 一次性破坏完；之后 semver + deprecation 周期 |
| R8 | 20→40 个独立包的维护成本（CI、版本矩阵） | 中 | bundle 包 + 生成式 pyproject；单包只保证 read 路径 |
| R9 | 嗅探误判回归（Agilent/OMNIC 已出过一次） | 中 | 负向用例库进 conformance，任何新 detector 必须带同类负例 |
| R10 | 文档漂移（见附录，已存在 3 处） | 低 | catalogue 与支持矩阵生成化，PR 检查一致性 |

### 5.2 需要用户拍板的决策点

| # | 决策 | 选项 | 产品建议 |
|---|---|---|---|
| D1 | 「仅 numpy」的边界 | A 核心永久 numpy-only，HDF5/NetCDF/MAT v7.3/Allotrope 走可选 extras 包；B 绝对零依赖，这些格式全部不做；C 直接引入 h5py 等 | **A**。B 会让 56 项目录里 6 项永久失效，C 会毁掉最大卖点；A 保住「核心零依赖」故事又能覆盖 |
| D2 | 降序轴 | A 保持升序规范，只记录原始方向；B v1 就原生支持降序 | **A**（v0.1）；B 放到 v1.0 前评估 |
| D3 | 写能力范围 | A 只做交换格式（JCAMP/CSV/NPY/GRAMS + 后续 MAT/XLSX）；B 也做厂商二进制写回 | **A**。二进制写回成本高、易产出厂商软件打不开的文件，收益极低 |
| D4 | 是否全盘对标 66 项 | A 不全追，catalogue 转为「候选池」，加 `demand` 字段；B 逐项追平 | **A**。追平 P2/P3 长尾换不来用户，只会拖慢 P0 |
| D5 | 真实样本策略 | A 社区样本通道（不入库、sha256 登记、opt-in CI）；B 只靠合成样本；C 向厂商申请样例授权 | **A + C**。没有 L2，「最全」不可验证 |
| D6 | 质谱是否进 1.0 | A 只做 mzML MS1 谱图；B 做完整 MS 语义（scan/chromatogram）；C 不做 | **A**。完整 MS 会把模型拖成通用容器，与 R1 冲突 |
| D7 | 版本号 | A 0.1.0 作为首个公开版本，1.0 才承诺稳定；B 继续 0.0.x 直到格式够了 | **A**。接口冻结这件事本身值得一个版本号 |
| D8 | 是否把验证等级公开到 README 主表 | A 公开（`synthetic` / `real` / `cross-checked` 列）；B 只写在 capabilities | **A**。诚实标注是差异化的一部分，也能逼出 D5 |

---

## 附录：事实核对与文档缺陷（顺带发现）

- `docs/research/reference-projects.md` 写「我们在格式数量上不是最多的（nirs4all 56 个…我们是 8 个）」，与现状 20 个不符，且链接的 `format-coverage-comparison.md` **文件不存在**。
- `README.md` 的仓库结构树只列了 7 个格式包，实际 20 个。
- `pyproject.toml` 的 pytest `pythonpath` 缺 `packages/formats/agilent/uvprobe/src`，本地 `uv run pytest` 直接收集失败（`No module named 'spectra_io_agilent_uvprobe'`）——这正是架构师「注册单一真源」要修的问题，也说明注册表之外不能再有第二份格式清单。
- `catalogue.json` 的 `openspecy` 条目 `extensions` / `vendor` / `reference_doc` 字段被整段 markdown 污染（`Supported (scoped) | **Extensions:** ...`），会让支持矩阵生成出错。
- 写能力核实：仅 `csv` / `jcamp-dx` / `npy` / `thermo-grams` 声明了真实 `writer`，其余 16 个为 `writer=None`——与「写仅 4 种」一致，可作为 AC5 的基线。
