# 真实样本路线图

目标：让每个已实现格式至少有**一条可合法分发**的真实样本或一条明确的外部通道，
把验证级别从 L1 推到 L2/L3，并让支持矩阵如实反映证据等级。本文只谈样本与证据，
**不改读取器**；逐格式的缺口见 [sample-gap-matrix.md](sample-gap-matrix.md)。

## 1. 现状（2026-12-22）

| 级别 | 格式数 | 说明 |
|---|---|---|
| `real-l2` | 5 | `bruker-topspin`、`netcdf`、`ocean-optics-text`、`raman-open-database`、`spectral-table` |
| `known-gap` | 1 | `jcamp-dx`（Bruker NTUPLES 导出，真实文件被明确拒绝） |
| `external` | 3 | `matlab`、`mzml`、`ocean-optics-procspec` |
| `synthetic` | 63 | 只有 `tools/fixtures-gen` 合成样本 |
| 合计 | 72 | 另有 2 个 1.7 候选键（`agilent-openlab-cds`、`bruker-xrf-bcf`）尚无插件 |

本轮 1.7 候选族的结论：

- **Ocean Optics 文本**：拿到并入库一条真实 SpectraSuite 导出（USB4000，CC-BY-4.0），
  升到 `real-l2`。QE Pro / Maya / Apex 变体**仍缺样本**。
- **Ocean Optics `.ProcSpec`**：拿到一份真实 SpectraSuite 1.x 文件，但载荷是 GPL，
  只能进 external；而且它暴露了一个真实读取缺口（数组是子元素，不是文本）。
- **Agilent OpenLab CDS `.dx`**：确认没有可合法分发的公开载荷，且插件键还不存在 →
  缺插件 + 缺样本。
- **Bruker `.bcf`**：确认公开 CC-BY-4.0 的真实文件（11 个，最小 4.7 MB），
  样本不是瓶颈，缺的是插件键。

## 2. 落库流程（每个样本都走一遍）

1. **先核许可，再看能不能读。** 只看样本本身的许可，不看仓库代码许可：
   白名单 `CC0-1.0`、`CC-BY-3.0/4.0`、`MIT`、`BSD-2/3-Clause`、`Apache-2.0` 才可进
   `tests/corpus/public/`；GPL/AGPL/EPL、「免费下载」「来源不明」一律走
   `tests/corpus/external/manifest.json`，只登记不提交载荷。
2. **入库前验证字节。** `sha256sum` 与来源站点公布的校验值（Zenodo 是 md5）互相对照。
3. **取 `expect` 数值。** 必须由 `plugin.reader(path)` 实际读出来，不许手抄或推算；
   记录点数、轴端点、单位、`y_sum`、roles 与关键 metadata。
4. **写记录。** `format` 必须是已注册键；`kind` 选 `standalone` / `dataset-entry` /
   `dataset-member` / `known-gap`；目录型数据集每个文件各一条，只有入口带 `expect`。
5. **同步证据。** 改 [formats/evidence.json](../formats/evidence.json) 的级别，然后
   `uv run python tools/support-matrix/generate.py` 重新生成矩阵与 README 汇总。
6. **自检。**
   ```bash
   uv run pytest tests/conformance/test_corpus_provenance.py \
                   tests/conformance/test_corpus_l2.py \
                   tests/conformance/test_corpus_evidence.py \
                   tests/conformance/test_corpus_routing.py -q -rxX
   ```

**结构性约束（本轮踩到的）：** `public/PROVENANCE.json` 的 `format` 必须能在注册表里
命中；`external/manifest.json` 的 `format` 必须出现在 `evidence.json` 的键里。所以
`agilent-openlab-cds`、`bruker-xrf-bcf` 这类**还没有插件键**的格式，样本再干净也不能写进
两份清单，只能先落在 [sample-gap-matrix.md](sample-gap-matrix.md) §3，等插件键落地后
原样搬进去。

## 3. L2 / L3 验收判据（与测试工程师共用）

- **L2**：至少一条许可允许再分发的真实文件入库，`PROVENANCE` 带 `format`、`kind`、
  `expect`；`tests/conformance/test_corpus_l2.py` 对 `n_signals`、`dims`、`points`、
  `n_series`、`axis_unit`、`axis_first`、`axis_last`、`y_sum`、`roles`、`metadata`
  逐项断言。真实文件被默认 `read_dataset` 误判**不影响** L2，但要在
  `test_corpus_routing.py` 用 strict xfail 单独记录。
- **L3**：在 L2 之上同时满足 ① 同一格式两条不同来源的真实文件，或与厂商软件／论文
  数值独立对拍；② 异常路径（截断、明确拒绝、降序轴、缺单位）有真实文件覆盖；
  ③ 默认路由命中且没有 xfail。
- **不为了让测试变绿而**：放宽 `expect`、删 `known-gap`、改 reader、把合成样本伪装成
  真实样本。

## 4. Top 10 样本请求

按「读者复杂度 × 装机量 ÷ 现有证据」排序；「公开源」一列只写本轮核验过的结论。

| # | 格式键 | 为什么优先 | 需要什么文件 | 可替代公开源（核验状态） |
|---|---|---|---|---|
| 1 | `agilent-openlab-cds`（1.7 候选） | 1.7 候选；`.dx` 与 `jcamp-dx` 扩展名冲突，必须先有真实字节才能定嗅探 | 一次进样的 `.dx` + `.rx`（或整个 `.rslt` 目录）＋ 同次 CSV 导出 | **未找到**：Zenodo 的 OpenLab 数据集只发布 CSV（18171885、18219734 已查） |
| 2 | `ocean-optics-text`（QE Pro） | 1.7 候选变体；当前 L2 样本是 USB4000，不能替代 QE Pro | OceanView 的 `OceanView/SpectraSuite Data File` 文本 ＋ 同次 `.ProcSpec` | **未找到**；Zenodo/网页检索无 QE Pro 原生或 ASCII 文件 |
| 3 | `ocean-optics-procspec`（OceanView 2.x） | 现有真实文件是 SpectraSuite 1.x 布局且读不了；需要 2.x 布局确认真实可读性 | 一份 OceanView 2.x `.ProcSpec`（可再分发）＋ 同次文本导出 | **未找到**；lightr 那份是 GPL 且为 1.x 布局 |
| 4 | `bruker-opus` | FTIR 装机量最大、OPUS 多块与 role 映射最复杂，仍只有合成样本 | `.0`/`.1` + `.dsc` 三元组，或单文件 `.opus` | 未核验；Zenodo 的 FTIR 附件多为 CSV/TXT |
| 5 | `thermo-omnic` | `.spa`/`.srs` 是 OLE2 深水区，真实 OLE 目录结构没有样本 | 一份 `.spa` ＋ 一份 `.srs` ＋ CSV 导出 | 未核验 |
| 6 | `renishaw-wdf` | Raman map 的主流原生格式，头结构复杂 | 含 map 的 `.wdf` ＋ 单谱 `.wdf` | ROD（CC0）只有处理后的 `.rod`，不含 WiRE 头，不能替代 |
| 7 | `horiba-labspec` | `.l6s` 与 XML 两条路径都只有合成字节 | `.l6s` ＋ 同次 XML 导出 | 未核验 |
| 8 | `jasco-jws` | UV-Vis/CD 常见，`.jws` 容器未用真实文件验证 | `.jws` ＋ `.txt` 导出 | 未核验 |
| 9 | `jeol-jdf` | JEOL NMR `.jdf` 无公开样本，合成契约风险高 | `.jdf`（可只给单个 1D 谱） | 未核验 |
| 10 | `rigaku-rasx` | XRD `.rasx`（ZIP + XML）只有合成 | `.rasx` ＋ `.txt`/`.xy` 导出 | 未核验 |

次选（同样只有合成样本，等前 10 个推进后再排）：`perkinelmer-sp`、`bruker-xrd-raw`、
`shimadzu-native`、`avantes-binary`、`foss-winisi`、`buchi-nircal`、`hamamatsu-img`、
`trivista-tvf`、`agilent-chemstation`、`usgs-aref`。

## 5. 需要你 / 厂商提供什么

按优先级从高到低，任何一条都能直接推进一个格式的级别：

1. **`agilent-openlab-cds` 的一次进样**：`.dx` + `.rx` + 同次 CSV；并确认 OpenLab CDS
   版本号。
2. **Ocean Optics 变体文件**：QE Pro、Maya2000 Pro、Apex 各一份 OceanView 导出
   （`.ProcSpec` ＋ 文本），注明积分时间、平均次数、是否有暗/参考谱。
3. **Bruker `.bcf` 的范围确认**：1.7 打算读 EDS 谱图立方还是 XRF 谱图？样本已就绪
   （Zenodo 8403583 / 7530292，CC-BY-4.0），但契约取决于这个答案。
4. **Top 10 里你手上有的任何一个文件**（第 4–10 项），优先给「原生文件 + 同一次测量
   的 CSV/TXT 导出」这一对，用于数值对拍。
5. **许可选择**（每个文件三选一，写在提交说明里即可）：
   - (a) 同意以 CC-BY-4.0 / CC0 / MIT 入库 → 进 `public/`，成为 L2 证据；
   - (b) 只同意登记来源、许可与 sha256 → 进 `external/manifest.json`，载荷不入库；
   - (c) 只允许本地验证 → 放仓库外，用 `SPECTRA_IO_LOCAL_FIXTURES` 跑 `local_fixture`。
6. **署名文本**：希望 `PROVENANCE.json` 里保留的署名（作者、机构、DOI）。
7. **体积约束**：`public/` 单文件建议 ≤ 2 MB；更大的走 external，或只提交读取所需的
   最小子集（参考 Bruker TopSpin 只留 `acqus`/`fid`/`pdata`）。
8. **厂商侧**（如果走官方渠道）：书面确认 sample data 可用于开源测试；不能确认时，
   请提供脱敏导出，并在提交说明里写清导出软件与版本。

## 6. 本轮使用的来源

- Zenodo 4775897（PAAO 反射强度，CC-BY-4.0）：真实 SpectraSuite 文本，已入库。
- GitHub `ropensci/lightr` testdata（GPL (>=2)）：真实 SpectraSuite 1.x `.ProcSpec`，
  只登记 external。
- Zenodo 8403583、7530292（CC-BY-4.0）：真实 Bruker `.bcf`，等插件键。
- Zenodo 21708841（CC-BY-4.0）：Maya2000 Pro 采集，但只有处理后两列表，**不**计入
  `ocean-optics-text`。
- 既有：Raman Open Database（CC0）、Zenodo 5019508（CC-BY-4.0，Bruker TopSpin）、
  Zenodo 23112932 / 25076159 / 25309364（CC-BY-4.0）。
- 只做本地对照、不入库：NIST WebBook（All rights reserved）、USGS splib、
  IUPAC/JCAMP 测试套件（许可需逐文件确认）。

## 7. 下一批

1. 等 `agilent-openlab-cds` / `bruker-xrf-bcf` 插件键落地，把 §3 的样本搬进
   `public/`（`.bcf`）与 `external/`（`.dx`）。
2. 给 `ocean-optics-text` 补第二条不同来源的真实文件与异常路径（截断、乱序轴），
   冲 L3。
3. 按 Top 10 顺序，每拿到一份样本就补一条 `PROVENANCE` + `expect`，并同步
   `evidence.json` 与支持矩阵。
