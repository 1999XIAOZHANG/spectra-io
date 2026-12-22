# spectra-io 1.7 范围与验收标准

> 状态：产品草案，供架构、格式、测试、发布评审。
> 基线：`1.6.0`，main `c995136`，2026-12-21。
> 性质：产品规划产出；未修改仓库代码，未提交。

## 0. 一页结论

1.7 的主题不是再加多少个格式键，而是把「覆盖」从格式级推进到**变体级**：每个对外声称
支持的变体，必须有可复核的真实样本，或者明确写清缺口。

| 决策 | 内容 |
|---|---|
| 1.7.0 | 只收**样本已准入**的项：Ocean Optics ASCII 变体（至少 2 个家族）、`JCAMP-DX` NTUPLES 真实缺口、1.6 文档/验证状态遗留；Agilent `.dx` 在样本准入后可进 1.7.0 |
| 1.7.x | 样本未准入或只能外部登记的项：Bruker `.bcf`（EDS 先行，XRF 等样本）、Ocean Optics ProcSpec 多谱/签名变体、QE Pro/Maya/Apex 设备样本行、`.dx` 多通道/序列，以及其余 P2/P3 |
| 不纳入 | Ocean Optics `.spc` 二进制、非 ZIP 旧 ProcSpec、Agilent `.ms`/MassHunter、Bruker EBSD BCF、所有厂商 SDK 与新运行时依赖 |
| 硬约束 | 运行时仍只有 numpy；不改 `Dataset`/`FormatPlugin`/entry-point 契约；不发布 PyPI；公开语料单文件 ≤ 1 MiB |
| 产品风险 | 三个优先格式都没有入库 A 样本；`.bcf` 只有 EDS 外部样本，规格研究风险最高；`.dx` 容器简单但真实样本常超过 1 MiB；Ocean Optics 的「变体」必须按文件/软件版本定义，不能按仪器型号定义 |

## 1. 1.6.0 基线

| 事实 | 数值/状态 | 依据 |
|---|---|---|
| 版本 | 1.6.0 | `pyproject.toml:3`、`packages/core/pyproject.toml:7` |
| 已实现格式 | 72 | `docs/formats/README.md`、`docs/formats/catalogue.json` |
| 格式发行包 | 73（72 个插件 + rejections） | `README.md` 的 support-summary |
| catalogue 条目 | 79：72 implemented、3 covered、2 rejected、1 research、1 archived | `docs/formats/catalogue.json` |
| 真实样本 L2 | 4 个格式 | `docs/formats/evidence.json`、`tests/corpus/public/PROVENANCE.json` |
| 真实但读不了 | 1 个 known-gap（JCAMP-DX Bruker NTUPLES） | `tests/corpus/public/PROVENANCE.json:154-166` |
| 仅合成样本 | 65 个格式；其中 35 个插件未声明 `experimental` | `docs/formats/README.md`、各插件 `__init__.py` |
| 发布渠道 | 仅 GitHub；1.6.0 起停发 PyPI | `CHANGELOG.md` 1.6.0 Removed |
| 运行时依赖 | numpy（重容器走插件 extras） | `README.md`、`docs/architecture/plugin-model.md` |

Roadmap 现状（catalogue 的 `priority`）：

- P0：已清空。MATLAB/RData、BUCHI NIRCal 等早期 P0 已 implemented。
- P1：仅 `ocean-optics`，状态 `covered`，备注「QE Pro/Maya/Apex 等变体没有样本」。
- P2：仅 `sun-photometers`，状态 `covered`，厂商专有 `.nc` 变体没有样本。
- P3：5 项，均为 rejected / covered / research / archived，不需要在 1.7 新开 reader。

因此 1.7 的增量必须来自三处：**把 P1 的 Ocean Optics 变体做实、把 Agilent `.dx` 和
Bruker `.bcf` 新登记为格式键、清理 1.6 审查留下的 P2/P3 质量债**。

## 2. 「全」的产品定义与 1.7 完成标准

### 2.1 三层覆盖

| 层 | 定义 | 1.7 的判断标准 |
|---|---|---|
| 格式键 | 一个厂商/格式家族有一个插件或一个明确拒绝 | 新增 `.dx`、`.bcf` 后，catalogue 无「认得出但不处理」的空白 |
| 变体行 | 同一格式键下，每个「软件版本 × 导出路径 × 容器」组合单独记账 | Ocean Optics、`.dx`、`.bcf` 都建立变体矩阵；每行有样本或明确缺口 |
| 证据 | 每个格式键在 `evidence.json` 有唯一验证级别 | 不允许 `not declared`；`stable` 只允许 real-l2；其余一律 experimental 并写来源 |

### 2.2 1.7 的目标

- G1：Ocean Optics 从「两个包、仅合成样本、未声明 experimental」变为「变体矩阵 + 至少
  2 个真实样本家族 + 缺口清单」。
- G2：Agilent `.dx` 进入 ChemStation/OpenLab 家族，读成与 `.ch`/`.uv` 相同的 Dataset。
- G3：Bruker `.bcf` 成为第一个 X 射线面扫描模态；**EDS 先行**，XRF 在拿到真实样本后
  作为同一容器的第二变体扩展；至少支持 sum spectrum 与小型 hypermap。
- G4：清掉 1.6 审查债：`.uv` 文档漂移、35 个未声明验证状态的插件、JCAMP-DX NTUPLES
  known-gap。
- G5：发布纪律不变：GitHub tag + Release，不发布 wheel，不加新依赖。

### 2.3 「全」不等于「都读」

每个变体行允许三种诚实结局：

1. **读**：有真实样本，进入 L2；
2. **明确拒绝**：认得出但不在范围，抛 `KnownButRejectedError` 并给导出建议；
3. **明确缺口**：有真实文件但当前读不了，登记 `known-gap`，不计入 L2。

不允许第四种结局：插件按扩展名认领、读出错值或半截数据。

## 3. 1.7.0 / 1.7.x 的样本准入拆分规则

### 3.1 样本状态

| 状态 | 判据 | 去向 |
|---|---|---|
| A | 已进 `tests/corpus/public/`：许可白名单、单文件 ≤ 1 MiB、sha256、`format`/`kind`/`expect` 齐全 | 1.7.0 |
| B | 公开可获取、许可可核验，但尚未入库，或文件 > 1 MiB 只能进 `external/manifest.json` | 1.7.x；可发 experimental，不能称 real-l2 |
| C | 没有样本，只有公开结构描述或厂商口头说明 | 只做 research；不写 reader、不登记「已实现」 |

### 3.2 拆分规则

1. **1.7.0 的格式读取项只发 A**。任何在功能冻结前没拿到 A 的读取项，整体移到
   1.7.x，不拆半成品。纯文档、检测反例、明确拒绝路径、以及已有 A 样本的项不受此限。
2. **B 可以发 experimental**，但必须在格式文档写清「样本未入库」和原因；不得把插件的
   `experimental` 设为 `False`。
3. **C 不进入排期**，只在 catalogue 里保留 research/blocked 状态。
4. **单文件 1 MiB 是硬限制**（`tools/release/check_clean.py:77`）。`.dx`/`.bcf` 的真实文件
   通常超过该值；超过时只能：
   - 找更小的真实样本；
   - 登记 `external/manifest.json` + 本地 `SPECTRA_IO_LOCAL_FIXTURES` 验证；
   - 不为了入库而裁剪/篡改厂商容器。
   1.7 **不修改**该限制；如业务上必须入库大文件，单独立项由发布工程师评估。
5. **A 的准入以 `tests/conformance/test_corpus_provenance.py` 全绿为准**，不是「文件已下载」。

### 3.3 1.7.0 的最小可发布集合

即使三个优先格式都没有 A 样本，1.7.0 仍应能发布以下无样本依赖的项：

- LEG-01 `.uv` 文档漂移修正；
- LEG-02 验证状态审计（零 `not declared`）；
- LEG-03 JCAMP-DX NTUPLES（样本已在库）；
- LEG-12 OpenSpecy 证据口径统一；
- LEG-13 lazy 加载限制文档复核；
- LEG-15 catalogue 优先级/计数语义统一。

若 Ocean Optics 在功能冻结前没有任何 A 样本，1.7.0 只发上述项，Ocean Optics 整体
移入 1.7.x，并在 Release note 明说；不把「仅合成样本」包装成变体覆盖。

## 4. 1.7.0 范围

### 4.0 1.7.0 范围总表

| 项 | 内容 | 是否 1.7.0 必发 | 说明 |
|---|---|---|---|
| LEG-01 | `.uv` 文档漂移修正 | 是 | 无样本依赖 |
| LEG-02 | 验证状态审计，零 `not declared` | 是 | 无样本依赖 |
| LEG-03 | JCAMP-DX Bruker NTUPLES | 是 | 样本已在库（A） |
| LEG-12 | OpenSpecy 证据口径统一 | 是 | 文档/证据，无新代码 |
| LEG-15 | catalogue priority 语义统一 | 是 | 文档/计数 |
| OO-01..OO-06 | Ocean Optics ASCII/ProcSpec 基础变体 | 目标必发；无 A 样本则整体移 1.7.x | 至少 2 个变体行需 A |
| DX-01..DX-03、DX-05、DX-06 | Agilent `.dx` 基础读取 + MS-only 拒绝 | 条件必发：样本 A 才进 1.7.0 | 否则整体移 1.7.x |
| OO-07、OO-08、DX-04 | ProcSpec 多谱/签名、设备行、多通道 `.dx` | 否 | 1.7.x |
| BCF-01..BCF-06 | Bruker `.bcf`（EDS-first） | 否 | 1.7.x 首批 |

### 4.1 Ocean Optics 变体

#### 4.1.1 范围口径

- 格式键保持两个：`ocean-optics-text`、`ocean-optics-procspec`；不按仪器型号拆包。
- 「变体」定义为 **软件/导出路径/容器** 的组合；QE Pro、Maya、Apex 只是样本覆盖维度。
- 读：ASCII 文本、ZIP 形式 `.ProcSpec`。
- 不读：Ocean Optics `.spc` 二进制、非 ZIP 旧 ProcSpec（无公开规格与样本）。
- `.jdx` 仍由 JCAMP-DX 插件处理；`.spc` 不认领，避免与 GRAMS/Shimadzu 冲突。

#### 4.1.2 变体矩阵与验收

| ID | 变体 | 现状/缺口 | 真实样本（最低） | 验收入口 | 依赖 |
|---|---|---|---|---|---|
| OO-01 | CRAIC `.Master.Transmission` 无头两列 | 后缀 `.transmission` 已在 `EXTENSIONS`/`HEADERLESS_SUFFIXES` 中，但检测先看后缀；改名为 `.bin` 的真实 CRAIC 文件不会被认领 | 1 个 CRAIC 导出（原名 + 改名各一次），≤ 1 MiB | `text/tests/test_variants.py::test_craic_headerless`、`test_craic_renamed`；PROVENANCE `expect` | OO-03 |
| OO-02 | OceanView 多列导出（非 Jaz） | 当前 `width >= 5` 一律按 Jaz 五列解释，可能把多采集列误标成 dark/ref/sample/processed | 1 个 OceanView 多列 `.txt`/`.csv` | `test_variants.py::test_multicolumn_not_jaz`；断言 `ocean.variant` 与列元数据 | OO-03 |
| OO-03 | 内容优先检测与反例 | `detect` 对含 `ocean optics`/`oceanview` 的任意文本返回 True，reader 随后才报缺数据块；无头分支只看前 10 行是否有两列 | 无需真实样本；合成反例即可 | `test_variants.py::test_detect_requires_data_block`、`test_detect_rejects_generic_text` | 无 |
| OO-04 | 无头两列数值守卫 | `.jaz`/`.jazirrad`/`.transmission` 的前 10 行两列即认领，可能抢通用文本 | 1 个真实无头导出 + 合成反例 | 同上；轴必须严格递增、数值有限 | OO-03 |
| OO-05 | 轴方向策略 | text 对递减波长直接 `FormatError`；ProcSpec 会反转并写 `ocean_optics.x_reversed` | 1 个递减轴真实样本（任一包） | `test_variants.py::test_descending_axis_policy`；两包行为一致 | 无 |
| OO-06 | ProcSpec 内容检测 | `detect` 要求后缀 `.procspec`；改名为 `.bin` 的真实档案不会被认领 | 1 个 ProcSpec 改名为 `.bin` | `procspec/tests/test_variants.py::test_detect_without_extension` | 无 |
| OO-07 | ProcSpec 多谱/签名变体 | 只读第一个 `ps_*.xml`；多谱档案、`OOIVersion` 1.x/2.x、签名算法差异未覆盖 | 2 个档案：1 个单谱、1 个多谱/带签名 | `test_variants.py::test_multiple_spectra`、`test_signature_statuses` | OO-06 |
| OO-08 | QE Pro / Maya / Apex 设备行 | 无真实样本；reader 轴驱动，预计不改代码，只需证据 | 每个设备家族 1 个导出（可为 B/C） | PROVENANCE `expect`；矩阵不新增格式键 | OO-01..OO-07 |
| OO-09 | Ocean `.spc` 二进制 | 明确不在范围；无公开规格与样本 | 不要求 | 文档写「不支持」；不认领 | 无 |

#### 4.1.3 验收标准（OO）

OO-03/OO-04 是检测要求，用合成反例即可；其余变体行只有同时满足以下条件才算完成：

1. **样本**：A 状态；`PROVENANCE.json` 有 `format`、`kind=standalone`、`license`、
   `sha256`、`attribution`、`expect`。
2. **结构**：`expect` 至少包含 `n_signals`、`dims`、`points`、`n_series`、`axis_unit`、
   `axis_first`、`axis_last`、`y_sum`；多信号行加 `roles`。
3. **映射**：文本两列 → 1 条 `sample`；Jaz 五列 → 4 条（processed/sample/white_reference/
   dark_reference，role 分别为 sample/sample/reference/reference）；ProcSpec → processed 主信号
   + 可选 sample/white/dark。
4. **检测**：内容优先；改名为 `.bin` 的同一文件仍被认领；通用 `.txt`/`.csv` 不被抢；
   反例测试覆盖。
5. **轴**：单位 `nm`；升序；递减样本按 OO-05 的策略处理并在 metadata 标记，不静默重排。
6. **错误**：缺数据块、非数值行、列宽不一致、ZIP 损坏、缺 `ps_*.xml`、数组短于轴，
   全部抛 `FormatError`，消息带 member/行号/偏移。
7. **状态**：只有 real-l2 才能 `experimental=False`；否则保持 `experimental=True`，
   矩阵显示 `synthetic samples (experimental)`。
8. **文档**：`docs/formats/ocean-optics/text.md`、`procspec.md` 更新变体表、已知缺口、
   样本来源。

#### 4.1.4 明确不做

- 不按 QE Pro/Maya/Apex 建新插件或新格式键。
- 不做 `.spc` 二进制，除非 1.7 周期内同时拿到公开规格 + 可再分发样本；即使拿到，
  也只作为 1.7.x research，不阻塞 1.7.0。
- 不做波形校正、暗/参考重算、厂商 SDK 调用。

### 4.2 Agilent OpenLab CDS `.dx`

#### 4.2.1 范围与事实

- `.dx` 是 OpenLab CDS 2.x 的原始数据容器；公开第三方文档说明 `.dx` 解压后会走
  ChemStation `.ch` 读取路径（该文档来自 GPL-3.0 项目，只取事实，不复制代码）。
- 因此 1.7 的产品选择是：**扩展现有 `agilent-chemstation` 插件**，不新建插件包。
  理由：`.dx` 是同一格式家族的容器分支，复用 `.ch`/`.uv` 解码器，避免跨插件 import
  和重复实现。
- 范围：`.dx` 中至少包含的色谱信号（`.ch` 等价）；若同一 `.dx` 也含 `.uv` 等价的
  DAD 光谱，则一并读成二维信号；不含 DAD 时登记为变体缺口，不用 `.ch` 伪造。
- 不做：`.dx` 中的 MS（`.ms`/MassHunter）数据；MS 单独走未来格式键。
- 这会替换 `docs/formats/agilent/chemstation.md:298` 中「`.dx` 作为将来的独立 rejection」
  的旧计划；1.7 改为读，MS-only 仍明确拒绝。

#### 4.2.2 需求与验收

| ID | 需求 | 目标 | 真实样本（最低） | 验收入口 | 依赖 |
|---|---|---|---|---|---|
| DX-01 | `.dx` 检测：ZIP 容器 + 至少一个 `.ch`/`.uv` 成员；扩展名 `.dx` 只作提示 | 1.7.0（A） | 1 个 OpenLab CDS 2.x `.dx`，至少含 1 条色谱；含 DAD 更佳 | `chemstation/tests/test_dx.py::test_detect_dx`；反例：普通 ZIP/Excel 不认领 | 无 |
| DX-02 | 成员枚举：递归、大小写不敏感、忽略 `..` 路径；每个成员交给现有 `read_ch`/`read_uv` | 1.7.0（A） | 同上 | `test_dx.py::test_nested_members`、`test_zip_slip_ignored` | DX-01 |
| DX-03 | 轴/元数据/主信号：保留时间 min；有 `.uv` 时波长 nm、二维；主信号第一条 `.ch`；`dx.container`/`dx.members` | 1.7.0（A） | 同上 + 厂商 CSV 导出对照 | `test_dx.py::test_dataset_mapping`；数值与 CSV 对拍 | DX-02 |
| DX-04 | 多通道/序列 `.dx`：每通道一条 Signal，顺序稳定 | 1.7.x（B） | 1 个多通道 `.dx` | `test_dx.py::test_multichannel` | DX-03 |
| DX-05 | MS-only `.dx`：不能静默落到 `UnknownFormatError`；明确拒绝并提示导出 CSV/JCAMP，不返回空 Dataset | 1.7.0（可用合成） | 1 个 MS-only `.dx`（可为 B） | `test_dx.py::test_ms_only_rejected` | DX-01 |
| DX-06 | 真实样本 L2 与状态：数值与 CSV 对拍；只有 L2 才能 `experimental=False` | 1.7.0（A） | 同 DX-01/03 | `test_corpus_l2.py` + PROVENANCE `expect` | DX-03 |

#### 4.2.3 验收标准（DX）

1. **检测**：ZIP 本地头 + 成员名证据；改名为 `.bin` 的 `.dx` 仍被认领；普通 ZIP、
   Excel、`.asm.json` 不被抢。
2. **读取**：不把 ZIP 解压到磁盘；只读需要的成员；成员路径大小写不敏感；单成员损坏
   抛 `FormatError` 并带成员名。
3. **数值**：`.ch` 轴 `min`、`.uv` 轴 `nm`/`min`；与厂商 CSV 对照，相对误差 ≤ 1e-6
   （色谱强度）或 ≤ 0.01 nm/0.1%（DAD，按样本实际情况定，数值写入 `expect`）。
4. **元数据**：`dx.container`、`dx.members`、每通道 `file`/`name`/`units`/`type`；
   方法/仪器/日期沿用现有 `.ch` 头部字段。
5. **错误**：空 ZIP、无 `.ch`/`.uv`、MS-only、加密 ZIP、截断成员，全部明确报错。
6. **兼容**：现有 `.ch`、`.uv`、`.D/` 行为不变；检测冲突矩阵新增 `.dx` 行。
7. **文档**：`chemstation.md` 增加 `.dx` 容器结构、成员发现规则、样本策略；
   catalogue 的 `agilent-chemstation` 名称/扩展名/备注更新（不新增格式键，计数不变）。

### 4.3 1.7.0 纳入的 1.6 审查遗留

| ID | 遗留项 | 证据 | 优先级 | 1.7 处置 | 真实样本 | 验收入口 |
|---|---|---|---|---|---|---|
| LEG-01 | `capabilities.md` 仍写 `.uv` 时间单位未核实，与 1.6 修复和 `chemstation.md` 不一致 | `docs/capabilities.md:149`、`docs/formats/agilent/chemstation.md:127-144` | P2 | 1.7.0 文档修正 | 无 | 人工核对 + 链接检查 |
| LEG-02 | 35 个仅合成样本插件未声明 `experimental`，矩阵显示 `not declared` | `docs/formats/README.md:7-85` | P2 | 1.7.0 全量审计：有 real-l2 才可 false，其余 true | 无 | 新增 `tests/conformance/test_evidence_status.py`；矩阵零 `not declared` |
| LEG-03 | JCAMP-DX 真实 Bruker NTUPLES 导出被拒，known-gap 未关闭 | `tests/corpus/public/PROVENANCE.json:154-166`、`docs/formats/standards/jcamp-dx.md:37-42` | P2 | 1.7.0 支持 `##DATA TABLE= (X++(R..R)), XYDATA`；证据升 real-l2 | 已有（A） | `test_corpus_l2.py`；known-gap 改 `standalone` + `expect` |
| LEG-12 | OpenSpecy 文档写「1 个真实文件」，evidence 仍为 synthetic | `docs/capabilities.md:58`、`docs/formats/evidence.json` | P3 | 1.7.0 统一：要么入库该文件，要么改文档 | 可选 | `test_corpus_evidence.py` |
| LEG-15 | catalogue 的 `priority` 语义混杂（covered 仍 P1/P2，P3 含已关闭项） | `docs/formats/catalogue.json` | P3 | 1.7.0 明确「priority 只表示待办顺序；closed 不占 P0-P3」 | 无 | 文档 + `test_merge_catalogue.py` 语义说明 |

## 5. 1.7.x 范围

### 5.0 1.7.x 范围总表

| 批次 | 内容 | 触发条件 | 目标 |
|---|---|---|---|
| 1.7.x-A | Bruker `.bcf`（EDS-first，BCF-01..06） | 拿到 EDS `.bcf` 样本；BCF-01 事实表评审通过；XRF 样本不阻塞 | 首个 BCF 读取（EDS） |
| 1.7.x-B | Ocean Optics ProcSpec 多谱/签名（OO-07）、QE Pro/Maya/Apex 设备行（OO-08）、`.dx` 多通道（DX-04） | 对应样本进 A/B | 变体补齐 |
| 1.7.x-C | LEG-04..LEG-10 中样本到位的项 | 每项单独 A/B | 逐个补丁 |
| 不排期 | LEG-11（`.pri`/Metrohm DB/`.00D`/`.l6s`）、OO-09（`.spc`） | 无样本/无规格 | 保持 blocked/research |

批次编号只表示顺序，不承诺具体 patch 号；每个 patch 只做一个格式/一个变体家族。

BCF 默认在 1.7.x 首批。样本已确认是 EDS（Zenodo 8403583 / 7530292，CC-BY-4.0，
4.7–99 MB），因此按 **EDS-first** 排期；XRF 样本到位后再加同一容器的 XRF 变体，
不阻塞 EDS。只有在 M0 就拿到 ≤ 1 MiB 的 A 样本、且 M1 事实表评审通过时，才允许
由发布评审决定是否搭 1.7.0 末班车；否则不为了「三个优先格式都进 1.7.0」而降低
样本标准。

### 5.1 Bruker `.bcf`（EDS-first）

#### 5.1.1 定位与决策

- `.bcf` 是 Bruker 的 composite/hybrid 容器：虚拟文件系统，XML 元数据 + 二进制数组，
  可选压缩。公开资料（RosettaSciIO 文档）只提供高层描述；具体成员名、索引和压缩方式
  必须由 1.7 的 research spike 用真实 EDS 文件确认。
- 样本采集结论：Zenodo 8403583（https://zenodo.org/records/8403583）与 7530292
  （https://zenodo.org/records/7530292）的 `.bcf` 都是 **EDS**（不是 XRF），
  许可均为 CC-BY-4.0，单文件 4.7–99 MB，只能进 `external/manifest.json` + 本地
  `SPECTRA_IO_LOCAL_FIXTURES`，不能进公开语料 L2。
- **1.7 的产品目标改为 B：`bruker-bcf` 容器读取，EDS 先行，XRF 等样本。**
  理由：
  1. 目前唯一可复核、许可允许使用的真实 `.bcf` 是 EDS；坚持 XRF-only 会让 BCF
     无样本可验证，等于无限期 blocked。
  2. 容器解析、压缩、索引、能量轴、三维 cube 是 EDS/XRF 共用成本；先做 EDS 能把
     最高风险（容器）验证掉，XRF 后续只是同一容器的技术分支。
  3. EDS 是合法的 X 射线光谱模态（空间 × 能量），符合项目「同一 Dataset」的定位；
     拒绝它只是因为最初标签写了 XRF，不是技术理由。
  4. 数据模型已支持 `(x, y, energy)` 三维 Signal 与 sum spectrum，不需要改核心契约。
- 产品边界：只读**原始 EDS 谱图/面扫描与 sum spectrum**；不做峰识别、定量、
  Cliff-Lorimer、无标样定量、漂移校正。XRF 在拿到真实 XRF 样本前不对外声称支持。
- 1.7 新增格式键 `bruker-bcf`，发行包 `spectra-io-bruker-bcf`；catalogue 总条目
  79 → 80，implemented 72 → 73，格式发行包 73 → 74，workspace 包 75 → 76
  （其余项不变）。若 `.dx` 最终另立格式键，再各 +1。

#### 5.1.2 需求与验收

| ID | 需求 | 目标 | 真实样本（最低） | 验收入口 | 依赖 |
|---|---|---|---|---|---|
| BCF-01 | Research spike：确认容器签名、虚拟文件系统索引、XML 字段、二进制数组编码、压缩方式；用 EDS 样本产出事实表与来源 | 1.7.x 首批 | Zenodo 8403583 的 1 个 EDS `.bcf`（如 `Fig4b_EDSmap_Bruker.bcf`，9.1 MB） | `docs/formats/bruker/bcf.md` 评审通过；`external/manifest.json` 登记 | 无 |
| BCF-02 | 检测：内容签名 + 成员/索引证据；`.bcf` 只作提示；普通 ZIP 不认领 | 1.7.x | 同上 + 合成反例 | `bcf/tests/test_bcf.py::test_detect`、反例 | BCF-01 |
| BCF-03 | 读取 EDS：`Signal(values=(x, y, energy), dims=("x","y","energy"), axis_dim="energy")`；能量轴 keV；强度为原始 counts；sum spectrum 单独 Signal | 1.7.x | 同上 + Zenodo 7530292 的一个 map 交叉验证 | `test_bcf.py::test_eds_hypermap`、`test_sum_spectrum` | BCF-02 |
| BCF-04 | 技术区分：`metadata["bcf.technique"]` 记录 EDS/XRF；EDS 读；EBSD/未知明确拒绝；无 XRF 样本时不声称 XRF | 1.7.x | EDS 样本 + 1 个 EBSD 反例（可为 B） | `test_bcf.py::test_technique`、`test_ebsd_rejected` | BCF-02 |
| BCF-05 | 错误与资源：截断、缺标定、维度不符、压缩成员损坏 → `FormatError`；峰值内存 ≤ 1.5× cube 字节；无逐像素 Python 循环 | 1.7.x | 同上 | `test_bcf.py::test_truncated`；bench 记录 | BCF-03 |
| BCF-06 | 证据与状态：两份 Zenodo 记录进 external manifest（CC-BY-4.0、sha256、size、blocker）；无 A 样本则 `experimental=True` | 1.7.x | 同上 | `test_corpus_provenance.py`（external 结构）、`test_corpus_evidence.py` | BCF-01 |

#### 5.1.3 验收标准（BCF）

1. **检测**：不靠扩展名单独认领；改名为 `.bin` 仍可识别；普通 ZIP/Excel 不被抢；
   `.bcf` 扩展名只作提示。
2. **维度**：EDS hypermap 的 x/y 像素数与 XML 一致；能量通道数与标定一致；
   `n_series = x*y`；`axis_dim="energy"`。
3. **数值**：sum spectrum 与 cube 沿空间维求和一致（相对误差按 dtype 定，建议 ≤ 1e-9）；
   能量轴单调升序，单位 `keV`；强度保留原始 counts，不做归一化。
4. **元数据**：`bcf.technique="EDS"`、仪器、探测器、像素尺寸、dwell time、采集时间、
   原始 XML 键；不认识的字段进 metadata，不丢弃。
5. **技术边界**：EBSD/未知技术明确拒绝；XRF 样本到位前，文档写「未验证」，
   不得把 EDS 数据标成 XRF，也不得在 README 写「Bruker XRF 已支持」。
6. **错误**：缺标定、维度不符、截断、压缩损坏、无 EDS 数据，全部明确报错。
7. **样本**：两份 Zenodo 记录只进 external + local，不裁剪/篡改容器；若后续拿到
   ≤ 1 MiB 的 A 样本，再按 L2 流程升级。
8. **文档**：`docs/formats/bruker/bcf.md` 写清容器结构、成员、偏移/字段来源、
   EDS 与 XRF/EBSD 的区别、已知缺口；README/矩阵写「external corpus (manifest)」。
9. **状态**：没有 A 样本就保持 `experimental=True`；不得写成 real-l2 或 stable。

#### 5.1.4 XRF 的后续路径

- XRF 不取消，只是样本门控：拿到真实 XRF `.bcf` 后，新增变体行 `BCF-XRF`，
  复用同一容器/读取器，增加 XRF 标定与元数据映射。
- 如果 XRF 的内部布局与 EDS 不同，再按事实拆分支；不预先写未经验证的 XRF 代码。
- XRF 变体的最小验收与 EDS 相同：hypermap + sum spectrum + 技术元数据 + 外部样本。

### 5.2 Ocean Optics / Agilent 的延后项

| ID | 项 | 条件 | 目标 | 验收 |
|---|---|---|---|---|
| OO-07 | ProcSpec 多谱/签名变体 | 拿到 2 个 A/B 档案 | 1.7.x-B | 同 4.1.3 |
| OO-08 | QE Pro/Maya/Apex 设备行 | 每个设备 1 个样本（B 可） | 1.7.x-B | PROVENANCE 行 + 文档变体表 |
| OO-09 | Ocean `.spc` 二进制 | 公开规格 + 样本，否则不做 | 1.7.x research | 只出 research 结论，不写 reader |
| DX-04 | `.dx` 多通道/序列 | 1 个多通道 `.dx` | 1.7.x-B | 同 4.2.3 |
| DX-05 | MS-only `.dx` 拒绝 | 合成样本即可 | 1.7.0 或 1.7.x | `KnownButRejectedError`/`FormatError` + 导出建议 |

### 5.3 其余 P2/P3 遗留台账

| ID | 遗留项 | 证据 | 优先级 | 处置 | 需要的真实样本 | 验收入口 |
|---|---|---|---|---|---|---|
| LEG-04 | 太阳光度计厂商 `.nc` 变体（MFR/Microtops） | `docs/formats/catalogue.json:85-92`、`docs/capabilities.md:457,462` | P2 | 1.7.x，样本准入后 | 1 个厂商 `.nc` | 新变体测试 + PROVENANCE |
| LEG-05 | `.uv` scaling 不在头部 | `docs/formats/agilent/chemstation.md:276-279` | P2 | 1.7.x，随 `.dx`/`.uv` 样本 | 1 个真实 `.uv` + CSV 对照 | 数值对拍；metadata `scaling_source` |
| LEG-06 | `.ch` 130/30 段是否跨保留时间未按段切轴 | `docs/formats/agilent/chemstation.md:289` | P3 | 1.7.x，样本准入后 | 1 个真实 130/30 `.ch` | 段级时间轴测试 |
| LEG-07 | Thermo OMNIC `.srsx` 独立签名未验证 | `docs/capabilities.md:230` | P3 | 1.7.x | 1 个真实 `.srsx` | 检测/读取测试 |
| LEG-08 | Bruker OPUS Compact（pos5=4）与 3D 块未实现 | `docs/capabilities.md:183-184`、`docs/formats/bruker/opus.md:93-96` | P3 | 1.7.x research；无规格不做 | 1 个 Compact/3D OPUS | 明确拒绝测试或读取测试 |
| LEG-09 | RData SEXP 5（PROMSXP）不支持 | `tests/corpus/external/manifest.json:30-41` | P3 | 1.7.x，许可兼容样本 | 1 个可再分发 RData | `matlab` 测试 + external 记录 |
| LEG-10 | FOSS `.eqa` 未采样 | `docs/formats/catalogue.json:359`、`docs/capabilities.md:413` | P3 | 1.7.x，低优先 | 1 个 `.eqa` | 读取或明确拒绝 |
| LEG-11 | VIAVI `.pri`、Metrohm 原生数据库、Unscrambler `.00D`/MAT、Horiba `.l6s` | `docs/formats/catalogue.json:34,53,275-279,642`、`docs/capabilities.md:441,467,561` | P3 | **不纳入 1.7**；保持 blocked/research | 无 | 文档保持现状 |
| LEG-13 | lazy 加载对 chunked/压缩/非 float64 的限制 | `CHANGELOG.md` 1.6.0、`docs/architecture/lazy-loading.md` | P3 | 1.7.0 文档复核；新格式默认不做 lazy | 无 | 文档 + `lazy.reason` 断言 |
| LEG-14 | mzML MS2-only 拒绝 | `tests/corpus/external/manifest.json:18-28` | P3 | 已按设计完成，不动作 | 无 | 现有 rejection 测试 |

## 6. 真实样本准入规范

### 6.1 硬规则

1. 公开语料只收 `CC0-1.0`、`CC-BY-3.0`、`CC-BY-4.0`、`MIT`、`BSD-2-Clause`、
   `BSD-3-Clause`、`Apache-2.0`；样本许可与代码许可分开判断。
2. 每个文件在 `tests/corpus/public/PROVENANCE.json` 有且只有一条记录：
   `path`、`format`、`kind`、`source`、`license`、`sha256`、`attribution`、`expect`。
3. 单文件 ≤ 1 MiB；超过走 `external/manifest.json` + 本地验证，不构成 L2。
4. `expect` 的数值必须来自实际读取，不能手抄/推算；改一个字节必须更新 sha256。
5. 厂商私有文件默认不入库；即使能免费下载，也不等于授权。
6. 不复制 GPL/AGPL 代码；公开文档只取格式事实，不取函数名、变量名、注释。
7. 不为了测试变绿而放宽 `expect`、删 known-gap 或改 reader。

### 6.2 每个优先格式的最低样本包

| 格式 | 最低样本 | 覆盖要求 | 数值对照 | 失败时 |
|---|---|---|---|---|
| Ocean Optics ASCII | 2 个真实文件，至少 2 个家族（如 SpectraSuite、OceanView、Jaz、CRAIC） | 两列、Jaz 五列、无头各至少 1 类 | 轴端点、y_sum、信号数 | 只发已准入行；其余移 1.7.x |
| Ocean Optics ProcSpec | 2 个档案：1 单谱、1 多谱/带签名；`OOIVersion` 1.x/2.x 各一（如可得） | processed + sample/ref/dark + 签名 | 数组长度、角色、签名状态 | 1.7.x |
| Agilent `.dx` | 1 个 OpenLab CDS 2.x `.dx`，至少 1 条色谱；若含 DAD 更好；同一次运行的厂商 CSV 导出 | 色谱 + 可用的 DAD 等价成员 | 色谱强度、保留时间；有 DAD 时加波长范围 | 1.7.x |
| Bruker `.bcf`（EDS-first） | 1 个 EDS hypermap（Zenodo 8403583）+ 1 个交叉验证 map（7530292）+ EBSD 反例 | EDS 面扫描 + sum spectrum；XRF 不在本轮 | 维度、能量轴、sum 一致性、`bcf.technique` | 只进 external，保持 experimental；XRF 等样本 |

### 6.3 样本捐赠/检索清单

对每个候选文件记录：仪器型号、软件版本、导出路径、采集参数、是否含 DAD/参考/暗、
文件大小、许可、来源 URL、sha256、捐赠者署名要求。优先渠道：

- Zenodo / OSF / figshare / MetaboLights / MassIVE 的 CC-BY 数据集；
- 高校核心平台、厂商应用文档附带的示例数据（需确认再分发许可）；
- 用户自有文件走 `SPECTRA_IO_LOCAL_FIXTURES`，只做本地验证，不提交。

## 7. 验收入口与发布门禁

### 7.1 每个格式的验收入口

| 层级 | 入口 | 通过标准 |
|---|---|---|
| 单元/包测试 | `uv run pytest packages/formats/<vendor>/<format>/tests -q` | 合成样本、真实样本、错误路径全绿 |
| 注册契约 | `uv run pytest tests/conformance/test_registration.py tests/conformance/test_plugin_contract.py -q` | entry point、priority、合成生成器、矩阵条目齐全 |
| 语料来源 | `uv run pytest tests/conformance/test_corpus_provenance.py -q` | 每文件一条记录、许可/哈希/路径合法 |
| 真实样本 L2 | `uv run pytest tests/conformance/test_corpus_l2.py -q` | `expect` 与实际读取一致 |
| 证据一致性 | `uv run pytest tests/conformance/test_corpus_evidence.py -q` | evidence、语料、矩阵三者一致 |
| 路由 | `uv run pytest tests/conformance/test_corpus_routing.py -q -rxX` | 默认 `read_dataset` 命中预期插件，无 xfail 兜底 |
| 全量 | `uv run pytest -q -rs` / `uv run pytest -q -rs --require-extras` | numpy-only 与 extras 两条 lane 全绿 |
| 支持矩阵 | `uv run python tools/support-matrix/generate.py && git diff --exit-code docs/formats/README.md README.md README.zh-CN.md` | 生成物无 diff |
| 元数据/构建 | `python3 tools/release/check-metadata.py`、`uv build --all-packages --out-dir dist`、`uvx twine check --strict dist/*` | 版本一致、构建与元数据通过 |
| 洁净 | `python tools/release/check_clean.py --strict` | 无大文件、密钥、内部路径、营销腔 |
| CLI 冒烟 | `uv run spectra-io info <sample>`、`uv run spectra-io inspect <sample>` | 格式名、点数、轴、元数据正确；错误路径只打印 `error:` |

### 7.2 1.7.0 发布门禁

1. `docs/formats/README.md` 无 `not declared`；evidence 覆盖所有注册格式键。
2. JCAMP-DX known-gap 关闭；`PROVENANCE.json` 中该条改为 `standalone` + `expect`。
3. Ocean Optics 至少 2 个 A 变体行完成；若未完成，1.7.0 只保留上述 1、2、5、6 条
   门禁（无回归检查照常执行），Ocean Optics 整体移 1.7.x 并在 CHANGELOG/Release note
   明说。`.dx` 若样本 A 则完成 DX-01..03、DX-05、DX-06；否则整体移 1.7.x。
4. 现有 72 个格式的检测/读取无回归；`test_detection.py`、`test_csv_default_routing.py`
   全绿。
5. 版本号统一到 1.7.0；CHANGELOG 最新小节；README 计数由生成器更新。
6. 不新增运行时依赖；`uv sync --all-packages` 仍不安装 h5py/pyarrow/openpyxl。

### 7.3 1.7.x 补丁门禁

- 一个补丁只做一个格式/一个变体家族；不混入重构。
- 没有 A 样本的补丁只能改文档/测试/明确拒绝，不能把格式标成 real-l2。
- 每个补丁都必须重跑全量 conformance + matrix diff。
- 补丁发布仍走 GitHub tag + Release，不发布 wheel。

## 8. 依赖顺序

```
M0 样本准入（并行）
 ├─ Ocean Optics ASCII / ProcSpec
 ├─ Agilent .dx + CSV 对照
 └─ Bruker EDS .bcf + EBSD 反例
        │
M1 规格与研究
 ├─ OO 变体矩阵 + 检测/轴策略
 ├─ DX 容器成员规则（扩展现有插件）
 └─ BCF 事实表（容器/索引/数组/压缩）
        │
M2 实现（可并行）
 ├─ LEG-01/15 文档与 catalogue 语义
 ├─ LEG-03 JCAMP NTUPLES（样本已在库）
 ├─ OO-01..OO-06（ASCII/ProcSpec）
 ├─ DX-01..DX-03（.dx 基础）
 └─ BCF-02..BCF-05（研究通过后）
        │
M3 证据
 ├─ PROVENANCE + expected 值
 ├─ evidence.json 分级
 ├─ LEG-02 全量验证状态审计（零 not declared）
 └─ 新 conformance 测试
        │
M4 文档与矩阵
 ├─ 逐格式文档
 ├─ support-matrix 重新生成
 └─ catalogue/README 计数
        │
M5 发布
 ├─ 全量测试/lint/build/clean
 ├─ CHANGELOG + 版本统一
 └─ GitHub tag + Release
```

顺序规则：

1. **样本先于实现**：没有 A/B 样本的格式不进入 M2。
2. **Ocean Optics ASCII 先于 ProcSpec**：文本路径无容器依赖，先修检测/轴/多列；
   ProcSpec 后做多谱/签名。
3. **`.dx` 先于 BCF**：`.dx` 可复用现有 `.ch`/`.uv` 解码器，风险低；BCF 需要新容器
   研究，放在 1.7.x 首批。
4. **LEG-02 状态审计放在新格式之后、发布之前**：新插件先按 `experimental=True` 建，
   最后统一检查零 `not declared`。
5. **矩阵/README 生成放在最后**：所有格式键、证据、计数稳定后再生成，避免反复 diff。

## 9. 风险与待决

| 风险/待决 | 影响 | 应对 |
|---|---|---|
| 三个优先格式都没有入库真实样本 | 1.7.0 可能只剩文档/审计/JCAMP | 按 A/B/C 规则拆分；Release note 明说；不把合成样本包装成变体覆盖 |
| 1 MiB 公开语料上限 | `.dx`/`.bcf` 真实文件常超限，无法 L2 | 找小样本；否则 external + local，保持 experimental；不改限制 |
| `.dx` 容器成员布局未公开 | 可能不是简单的 `.ch`/`.uv` 成员 | M1 先用真实文件确认；若布局不同，退回「ZIP + 成员发现」并按事实实现；不读 MS |
| BCF 规格只有高层描述 | 研究可能超期 | BCF-01 设为独立 go/no-go；只有事实表评审通过才进 M2；不抄 GPL 代码 |
| BCF 技术类型（EDS/XRF/EBSD） | 误标技术类型 | 按 XML 技术字段区分；EDS 读，EBSD/未知拒绝，XRF 样本到位前不声称 |
| Ocean Optics 变体定义膨胀 | 范围失控 | 只按软件/导出路径/容器建行；设备型号只作样本维度；`.spc` 不做 |
| 检测冲突（ZIP/文本） | 误抢通用文件 | 内容证据优先；新增反例测试；`.dx`/`.bcf` 不靠扩展名单独认领 |
| 35 个 `not declared` 一次性转 experimental | 对外状态大面积变化 | 作为 1.7.0 明确的「诚实化」变更写进 CHANGELOG；不改变 reader 行为 |

需要评审拍板的三件事：

1. `.dx` 是否确认扩展现有 `agilent-chemstation`（推荐），还是新建 `agilent-openlab-dx`。
2. Ocean Optics `.spc` 是否明确写入「1.7 不做」（推荐）。
3. 35 个未声明插件的 `experimental=True` 批量修正是否接受为 1.7.0 的对外状态变更。

BCF 已按 B（EDS-first）定案；XRF 变体只由真实样本触发，不再作为范围决策。

## 10. 范围外

- Ocean Optics `.spc` 二进制、非 ZIP 旧 ProcSpec。
- Agilent `.ms`/MassHunter、`.dx` 中的 MS 数据。
- Bruker EBSD BCF；XRF BCF 在样本到位前不做承诺（不是永久排除）。
- VIAVI `.pri`、Metrohm 原生数据库、Unscrambler `.00D`/revision 35 MAT、Horiba `.l6s`。
- 任何厂商 SDK、GPL/AGPL 运行时依赖、新默认依赖。
- 修改 `Dataset`/`FormatPlugin`/entry-point 契约、修改共享 `ole.py`/`binary.py`/`table.py`。
- PyPI 发布、wheel 分发。
- 大规模性能重构；只为新格式加必要的内存上限与 bench 记录。

## 11. 决策记录：BCF 目标（2026-12-22）

### 11.1 结论

**选择 B：`bruker-bcf` 容器读取，EDS 谱图/面扫描先行，XRF 等真实样本。**

| 选项 | 内容 | 优点 | 代价/风险 | 结论 |
|---|---|---|---|---|
| A | 保持 XRF-only；EDS 样本只用于容器识别与拒绝路径 | 范围最窄，不承诺 EDS 语义 | 没有 XRF 样本，容器无法端到端验证；BCF 无限期 blocked；已有 EDS 样本只能做拒绝测试 | 不选 |
| B | 支持 EDS hypermap + sum spectrum；XRF 样本到位后加变体 | 有 CC-BY 真实样本；先验证容器/压缩/能量轴；复用同一 3D 模型；对材料/电镜用户有价值 | 需要处理 EDS 技术字段；必须明确不做定量/峰识别；样本 >1 MiB 只能 external | **选择** |
| C | 1.7 暂不做 `.bcf` | 风险最低，集中 Ocean Optics/.dx | 放弃一个已有真实样本的高价值 Bruker 格式；与「覆盖最全」目标冲突 | 不选 |

### 11.2 理由

1. **样本现实**：Zenodo 8403583 / 7530292 的 `.bcf` 均为 EDS，CC-BY-4.0；XRF BCF
   目前没有可复核样本。A 会让 `.bcf` 只剩拒绝测试，无法证明 reader 可用。
2. **共用成本**：容器解析、压缩、索引、能量轴、三维 cube 是 EDS/XRF 共用部分；
   EDS 先行能把最高风险验证掉，XRF 后续是技术分支而不是重写。
3. **产品价值**：EDS 是合法的 X 射线光谱模态，数据形状与 XRF hypermap 相同；
   「只做 XRF」是初始假设，不是用户价值判断。
4. **契约成本低**：`(x, y, energy)` + sum spectrum 已在现有数据模型内，不需要改
   `Dataset`/`FormatPlugin` 契约。
5. **诚实边界**：只读原始 counts，不做峰识别、定量、Cliff-Lorimer、漂移校正；
   XRF/EBSD 不误标。
6. **可回退**：如果 BCF-01 的容器事实表在 1.7.x 周期内无法完成，BCF 整体延期，
   不降级为「按扩展名猜」；若 XRF 是硬性商业需求，只能把 A 作为并行研究项，
   不能作为 1.7.x 的交付承诺。

### 11.3 对 1.7.0 / 1.7.x 的影响

| 版本 | 影响 |
|---|---|
| 1.7.0 | **无范围变化**。BCF 仍只在 1.7.x；EDS 样本均 > 1 MiB，只能 external，不能 A，不能进 1.7.0。1.7.0 继续以 Ocean Optics ASCII、JCAMP、文档/状态债为主 |
| 1.7.x-A | 首批从「XRF hypermap」改为「EDS hypermap + sum spectrum」；BCF-01..06 按 EDS 样本验收；XRF 变体不阻塞该批次 |
| 1.7.x 后续 | 拿到 XRF 样本后新增 `BCF-XRF` 变体；EBSD/未知技术继续明确拒绝；若 XRF 布局不同再拆分支 |
| 证据 | Zenodo 两条记录进 `external/manifest.json`，矩阵显示 `external corpus (manifest)`；插件 `experimental=True`，不称 real-l2/stable |
| 发布文案 | README 写「Bruker BCF（EDS，external 验证）」；不得写「Bruker XRF 已支持」 |

### 11.4 BCF-EDS 最小验收

1. `external/manifest.json` 登记 Zenodo 8403583、7530292：`format="bruker-bcf"`、
   `license="CC-BY-4.0"`、`sha256`、`size`、`blocker="payload-size"`、`url`、`retrieved`。
2. 本地 `SPECTRA_IO_LOCAL_FIXTURES` 放至少 1 个 EDS `.bcf`；测试用
   `@pytest.mark.local_fixture`，CI 不下载载荷。
3. 内容检测：`.bcf` 改名后仍可识别；普通 ZIP/Excel 不被认领；合成容器反例通过。
4. 读取 1 个 EDS hypermap：`dims=("x","y","energy")`、`axis_dim="energy"`、
   `axis_unit="keV"`、`n_series=x*y`；强度为原始 counts，float64。
5. sum spectrum 单独 Signal，且与 cube 空间求和一致（按 dtype 定误差）。
6. `metadata["bcf.technique"]="EDS"`；仪器、探测器、像素尺寸、dwell time、采集时间
   至少各有一项可复核；未知 XML 字段进 metadata。
7. EBSD 反例：明确拒绝，不返回空 Dataset，不误标为 EDS。
8. 错误路径：截断、缺标定、维度不符、压缩损坏 → `FormatError`，带成员/偏移。
9. 资源：峰值内存 ≤ 1.5× cube 字节；无逐像素 Python 循环；无新增运行时依赖。
10. 文档/证据：`docs/formats/bruker/bcf.md` 写清容器事实与来源、EDS/XRF/EBSD 边界、
    已知缺口；`evidence.json` 记 external；矩阵/README 由生成器更新。

## 附录 A：1.6 审查遗留映射说明

仓库没有单独的 1.6 审查报告文件。本文件的 P2/P3 台账以 1.6.0 树内可复核证据重建：

- `CHANGELOG.md` 1.6.0 的 Added/Fixed/Removed；
- `docs/capabilities.md` 的「不支持/已知缺口」；
- `docs/formats/evidence.json` 与生成的 `docs/formats/README.md`；
- `tests/corpus/public/PROVENANCE.json` 的 known-gap；
- `tests/corpus/external/manifest.json` 的 blocker；
- 各插件 `constants.py`/`reader.py`/`__init__.py` 的实际检测与状态声明。

若团队另有审查编号，按上表的「证据」列映射到 LEG-01..LEG-15 即可；不影响 1.7 的
范围与验收标准。

## 附录 B：1.7.0 验收清单（可直接勾选）

- [ ] `docs/capabilities.md` 的 `.uv` 时间单位描述与 `chemstation.md` 一致。
- [ ] 支持矩阵无 `not declared`；所有 synthetic 插件声明 `experimental=True`。
- [ ] JCAMP-DX NTUPLES 真实样本从 known-gap 升为 real-l2。
- [ ] Ocean Optics 至少 2 个变体行有 A 样本、`expect` 与真实读取一致。
- [ ] Ocean Optics 检测反例通过：通用文本/CSV 不被抢，改名文件仍可识别。
- [ ] 如 `.dx` 样本 A：DX-01..03、DX-06 完成；否则整体移 1.7.x 并记录。
- [ ] `docs/formats/README.md`、`README.md`、`README.zh-CN.md` 由生成器更新且无 diff。
- [ ] `uv run pytest -q -rs` 与 `--require-extras` 全绿。
- [ ] `uv build --all-packages`、`twine check --strict`、`check-metadata.py` 通过。
- [ ] `check_clean.py --strict` 通过；新样本 ≤ 1 MiB。
- [ ] 版本统一 1.7.0；CHANGELOG 记录范围、样本来源与未完成项。
- [ ] 未新增运行时依赖；未修改核心契约。
