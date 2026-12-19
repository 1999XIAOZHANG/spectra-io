# 真实样本与 L2 验证路线图

- 基线：`main` @ `323112d`（v1.4.0）
- 编写：样本采集（真实样本与验证）／与测试工程师共同定义验收口径
- 日期：2026-12-19
- 范围：catalogue 中 73 条 `implemented` 条目 + 1 个已安装但未登记的插件
  `bruker-dpt`，共 74 行，逐行见 [sample-gap-matrix.md](sample-gap-matrix.md)
- 约束：本路线图**不改任何 reader、核心契约或格式代码**；缺样本就写“缺样本”，
  不用合成样本冒充真实验证

## 1. 底线与目标

当前矩阵里所有插件都能读合成样本，但“能读合成样本”只证明代码路径自洽，不证明
真实世界成立。目标是把证据从 L1 抬到 L2/L3，并让支持矩阵如实反映证据等级：

| 等级 | 含义 | 判定依据 |
|---|---|---|
| L0 | 未验证 | 没有样本测试（当前 0 行） |
| L1 | 合成覆盖 | 仅 `tools/fixtures-gen` 合成样本；接受/拒绝路径有测试 |
| L1+ | 外部对拍 | L1 + 独立实现或第三方解析器对拍（scipy、openpyxl、h5py、rdata、pyASDReader），仍无可入库真实文件 |
| L2 | 真实文件 | 至少一条真实、可合法再分发的文件入库，读取成功且关键字段在测试中断言 |
| L3 | 多点交叉 | ≥2 个独立来源/型号/变体的真实文件 + 异常路径 + 一次独立实现或厂商软件对拍；默认 `read_dataset` 路由也正确 |

现状（2026-12-19）：

| 等级 | 行数 |
|---|---|
| L1 | 63 |
| L1+ | 7（`matlab`、`asd`、`excel`、`hdf5`、`openspecy`、`jeol-jdf`、`bruker-opus`） |
| L2 | 4（`raman-open-database`、`bruker-topspin`、`row-spectral-table`、`netcdf`） |
| L3 | 0 |

已入库真实文件 9 个（8 份样本 + 1 份 known-gap），覆盖 4 个插件，全部经 `sha256`
与数值断言约束。合成样本仍是默认 CI 的主力，这一点不变。

## 2. L2 / L3 验收口径

这是与测试工程师约定的口径，已经落到 `tests/conformance/test_corpus_l2.py` 与
`tests/conformance/test_sample_gap.py`，不是纸面承诺。

### 2.1 L2 验收（每个格式独立判定）

1. **许可可复核**：`tests/corpus/public/PROVENANCE.json` 有一条记录，含来源 URL、
   数据许可（白名单内）、`sha256`、署名；许可必须是**样本本身**的许可。
2. **读取成功**：记录里声明 `format` 与 `expect`，测试用该插件的 `reader` 直接读取。
3. **结构对拍**：`n_signals`、`dims`、`points`、`n_series` 与入库时记录一致。
4. **轴对拍**：`axis_unit`、`axis_first`、`axis_last` 一致（相对容差 1e-9），
   方向（升序/降序）由端点隐含断言。
5. **数值对拍**：至少一个数值不变量（`y_sum`）一致，避免“只读到头”的假成功。
6. **元数据抽查**：记录里点名的仪器/方法键必须一致（如 `rod.device.model`）。
7. **不改 reader**：若真实文件需要改代码才能读，先登记为 known-gap 或 external，
   另开 PR；不允许“为了过测试”放松断言。

一条记录满足 1–6 才允许把矩阵对应行标为 L2；7 是过程约束。

### 2.2 L3 验收

1. ≥2 个**独立来源**（不同作者/不同仪器/不同软件版本）的真实文件，且覆盖 ≥2 个变体
   （端序、版本字节、单位、轴方向、数据段布局）。
2. 至少一次与独立实现或厂商软件的数值对拍，容差写进路线图或 oracle 报告。
3. `read_dataset` 的默认路由必须选中该插件；只靠直接调用 `reader` 不够。
4. 至少一条真实**异常路径**（截断、版本不支持、MS2-only 等）以明确错误类型固化。
5. 默认 CI（非 oracle job）能跑；缺可选依赖时 skip 而不是伪造通过。

## 3. 语料通道与许可判定

沿用 [fixtures-policy.md](../contributing/fixtures-policy.md) 的三层结构，新增字段：

| 通道 | 位置 | 载荷 | 用途 |
|---|---|---|---|
| 合成 | `tools/fixtures-gen` → `tests/fixtures/` | 提交 | 确定性回归 |
| 公开 | `tests/corpus/public/` | 提交 | L2/L3 的正证据 |
| 外部 | `tests/corpus/external/manifest.json` | 不提交 | 许可不允许或体量过大、或当前读不了的样本 |
| 本地 | `tests/fixtures/local/`（gitignore） | 不提交 | 用户自己的厂商文件 |

`PROVENANCE.json` 的记录新增三个可选字段，均已由测试消费：

| 字段 | 含义 |
|---|---|
| `format` | 该文件应由哪个插件读取（格式键） |
| `dataset` | 需要读取的路径；目录型格式（Bruker TopSpin）指向目录，默认等于 `path` |
| `expect` / `expect_error` | L2 断言或已记录的真实拒绝行为 |

### 3.1 本批实际核验记录

逐条来源都当场核对过许可与可获取性，结论如下：

| 来源 | 许可结论 | 结果 |
|---|---|---|
| Raman Open Database（<https://solsa.crystallography.net/rod/>） | 首页明确“All data … dedicated to the public domain … CC0”；条目头保留 COD/IUCr 署名请求 | **收 1 条**（`.rod`）；`.jdx` 导出端点服务端 svn 异常，暂不可用 |
| Zenodo 5019508 Bruker TopSpin 原始采集 | 记录级 `cc-by-4.0` | **收 1 个数据集最小子集**（acqus/fid/pdata） |
| Zenodo 23112932 ATR-FTIR 原始 CSV | `cc-by-4.0` | **收 1 份** |
| Zenodo 25076159 XPS 文本 | `cc-by-4.0` | **收 1 份** |
| Zenodo 25309364 NetCDF-4 | `cc-by-4.0` | **收 1 份**（需 h5py extra） |
| Zenodo 4043154 Bruker JCAMP-DX 6.0 NTUPLES | `cc-by-4.0` | 收为 known-gap：读取器只认 `##XYDATA`，真实文件用 `##DATA TABLE` |
| Zenodo 24635618 Q Exactive mzML | `cc-by-4.0` | 不收：3.9 MB 且只有 MS2，读取器按设计拒绝；登记 external |
| Zenodo 25243685 真实 `.rda` | `cc-by-4.0` | 不收：`unsupported RData SEXP type 5`；登记 external |
| NIST WebBook JCAMP-DX | 文件头 “All rights reserved”（NIST/Coblentz） | 登记 external，**不入库** |
| USGS Spectral Library v7 | 美国联邦政府作品，公有领域 | 站点 WAF 人机校验，CI 取不到；改为人工下载任务 |
| IUPAC/JCAMP-DX 测试套件 | 未见逐文件许可声明 | 未采用；只在找到带明确许可的镜像后再用 |
| COD（Crystallography Open Database，CIF 2.0） | 数据 CC0 | 不是本仓库支持的格式；ROD 已覆盖同一套 CIF 2.0 解析路径 |
| RRUFF | 许可未明确 | `rruff.info` 302→`rruff.net` 且 403；只登记，不下载 |
| `nexusformat/exampledata` | 仓库无 LICENSE | 只能 external |
| OpenSpecy | R 包 GPL；光谱库条目许可逐条不同 | 只取明确 CC0/CC-BY 的单条 |

结论：**代码许可 ≠ 样本许可**这条红线在本批直接生效——NIST 的 JCAMP 是“开放标准
格式”但不是可再分发样本；Zenodo 上 MIT/Apache 仓库里的数据也不能默认搬。

## 4. 已入库的真实样本

| 路径 | 格式 | 许可 | 关键事实（测试断言） | 证据价值 |
|---|---|---|---|---|
| `samples/raman-open-database/2100051.rod` | `raman-open-database` | CC0-1.0 | 2312 点，174.06–1288.23 cm-1，Nicolet Almega XR，780 nm | 第一条真实的 Raman 公开库条目 |
| `samples/bruker-topspin/20210226-ampicillin-7/` | `bruker-topspin` | CC-BY-4.0 | 2 条信号：ppm 谱 4096 点 + FID（s），−59.45…65.50 ppm | 第一条真实厂商采集目录（含 pdata 处理链） |
| `samples/zenodo-23112932-atr-ftir/T09_01_SMu_01.CSV` | `spectral-table` | CC-BY-4.0 | 3631 点，500.44–4000.61 cm-1 | 真实 ATR-FTIR 无表头导出 |
| `samples/zenodo-25076159-xps/Pristine_vs_K_Poisoned_ZSM5.txt` | `spectral-table` | CC-BY-4.0 | 1498 点 × 2 系列，525–540 eV | 真实 XPS 多系列导出 |
| `samples/zenodo-25309364-jwst-netcdf/SpectraFigureData40201_jedi_L.nc` | `netcdf` | CC-BY-4.0 | 104 点 × 5 系列，398.39→393.18（降序轴） | 真实 NetCDF-4，验证降序轴 |
| `samples/known-gap/jcamp-dx-bruker-ntuples/Sample-blood-20.dx` | `jcamp-dx` | CC-BY-4.0 | 期望 `FormatError: no ##XYDATA block found` | 真实 NTUPLES 缺口，防回归 |

TopSpin 数据集只提交读取所需的最小子集（约 59 KiB），原始 3.2 MB zip 留在 Zenodo。

## 5. L2 过程中立刻暴露的真实问题（不在本批修复）

这些是真实文件带来的、合成样本永远发现不了的问题。按要求本批**不改 reader**，
逐条登记，交给对应的实现批次：

### 5.1 路由缺口（优先）

| 真实文件 | 默认 sniff 选中 | 实际结果 | 正确插件 |
|---|---|---|---|
| ATR-FTIR 两列 CSV | `felix-f750` | `FormatError: no spectral matrix header` | `spectral-table` |
| XPS 三列 TXT | `foss-winisi-text` | 同上 | `spectral-table` |

`.csv`/`.txt` 后缀被多个厂商插件用弱 detector 声明，真实导出反而读不了；这正是 L3
第 3 条要求默认路由的原因。已用 `tests/conformance/test_corpus_routing.py` 的
`xfail` 固化，修好后会显示 `XPASS`，届时删除标记并升级对应行到 L2/L3。

### 5.2 读取能力缺口

| 真实文件 | 现象 | 影响 |
|---|---|---|
| Bruker JCAMP-DX 6.0 NTUPLES | 只认 `##XYDATA` 块，`##DATA TABLE= (X++(R..R)), XYDATA` 直接报错 | 真实 TopSpin JCAMP 基本都走 NTUPLES，`jcamp-dx` 的 L2 被卡住 |
| Q Exactive mzML | `KnownButRejectedError: only contains MS2`（设计如此） | 需要 MS1 样本才能给 `mzml` 上 L2 |
| 真实 `.rda`（CC-BY） | `FormatError: unsupported RData SEXP type 5` | `matlab`/RData 路径只覆盖合成结构 |
| NetCDF-4 | 需要 `h5py`（`spectra-io-netcdf[nc4]`） | 无 extra 时 L2 用例 skip，不是失败 |

### 5.3 账目缺口

`bruker-dpt` 是已安装插件，但 `docs/formats/catalogue.json` 没有对应的 `implemented`
条目，所以矩阵是 74 行 = 73 条 catalogue 条目 + 1 个未登记插件，并且
`text-readers-001` 与 `delimited-tables` 共用 `spectra-io-csv`。这不是样本问题，
是登记问题，建议在下次 catalogue 维护时收口。

## 6. 分批推进

按“典型用户会碰到的概率 × 拿样本的难度”排序，矩阵里每行都有 `priority`：

| 批次 | 行数 | 目标 | 代表格式 |
|---|---|---|---|
| P0 | 9 | 先补最常见的交换格式与已暴露缺口 | `galactic-spc`、`bruker-opus`、`nicolet-omnic`、`perkin-elmer`、`jcamp-dx`、`mzml`、`asd`、`usgs-speclib`、`row-spectral-table` |
| P1 | 17 | 主力厂商二进制 + XRD/Raman 线 | `agilent-chemstation`、`bruker-xrd-raw`、`renishaw-wdf`、`rigaku-rasx`、`jasco-jws`、`vamas-xps`、`xrdml`、`hdf5`、`excel`、`nexus` |
| P2 | 48 | 长尾格式，依赖用户或厂商提供 | 其余厂商格式 |

推进顺序建议：先把 P0 的 9 条做完（预计能把 L2 从 4 行抬到 10 行左右），
再处理 5.1 的路由问题，然后才谈 L3——路由不修，任何 `.csv`/`.txt` 格式的 L3 都不成立。

## 7. Top 10 样本请求清单

“可替代公开源”是按当前已核验的结果给的；标“需人工”的表示 CI 取不到。

| # | 格式 | 为什么优先 | 需要什么文件 | 可替代公开源 |
|---|---|---|---|---|
| 1 | `galactic-spc`（Thermo/Galactic `.spc`） | 最普遍的 IR/NIR 交换格式，跨厂商；规格公开，真实文件常见 | 0x4B 小端、0x4C 大端、0x4D 旧头各 1 份，含定点与 float32 各一 | Zenodo/PANGAEA 的 CC-BY `.spc`；厂商应用报告附件（需授权） |
| 2 | `bruker-opus`（`.0`–`.9`） | NIR/FTIR 事实标准，用户量最大；DXU 单位分支尚无真实样本 | OPUS 0.x 常规块 1 份 + `.dpt` 文本导出 1 份（WN/MI 各一） | MIT `brukeropus`/`brukeropusreader` 的实例文件只能本地对拍，不能入库 |
| 3 | `nicolet-omnic`（`.spa/.spg/.srs`） | 与 OPUS 并列的 FTIR 主力；单谱/组/时间序列三种布局 | `.spa` 1 份、`.spg` 1 份、`.srs` 1 份 | 公开 FTIR 教学数据（许可多不明，需逐份确认） |
| 4 | `perkin-elmer`（`.sp`） | IR 第三大来源；PEPE 二进制与 PEDS 文本双布局 | PEPE 1 份 + PEDS 1 份 | PEDS 文本导出更易授权；公开 IR 数据集中偶见 `.sp` |
| 5 | `jcamp-dx`（`.dx/.jdx`） | 唯一开放标准，做互通/导出都绕不开；真实文件普遍 NTUPLES | 一份能通过的 `##XYDATA` 真实导出；或确认 NTUPLES 支持后复用已入库 `.dx` | ROD `.jdx` 导出（服务恢复后，CC0）；Zenodo CC-BY JCAMP 包 |
| 6 | `mzml` | 组学标准，用户基数大；当前无 MS1 真实样本 | 含 MS1 的 `.mzML`（≤2 MB，最好是 profile 与 centroid 各一） | PRIDE/MassIVE 的 CC0 数据集；Zenodo CC-BY 小文件 |
| 7 | `bruker-xrd-raw`（`.raw` v4） | 粉末 XRD 主力格式；v2/v3 拒绝路径也要真实文件 | v4 单轴 θ–2θ 1 份 + v3 1 份（作拒绝样本） | 公开 XRD 数据包中的 `.raw`（少见，多为 `.xy`） |
| 8 | `renishaw-wdf`（`.wdf`） | Raman 主力；ORGN 导航轴布局仍未完全确定 | 单谱 1 份 + 多谱/线扫 1 份 | Zenodo Raman 数据集（多为 `.txt`，可先补 `spectral-table`） |
| 9 | `agilent-chemstation`（`.ch/.uv`、`.D/`） | 色谱/UV 主力；OLE2 容器变体多 | 179/181、130/30、131 三种变体各 1 份 | 无公开可再分发源；OpenLab 试用示例需书面许可 |
| 10 | `vamas-xps`（`.vms`） | ISO 14976 表面分析标准，XPS 互通基础 | 一份真实 XPS `.vms`（含 region 块与单位行） | NIST/NPL 表面分析比对数据（公有领域，需人工下载） |

补充：`usgs-speclib`/`asd`/`erdas-lan`/`microtops-sun-photometer` 的公有领域来源
（USGS splib07、AVIRIS/EMIT、AERONET）许可最干净，但 CI 被 WAF 拦，属于“人工下载
一次即可入库”的低风险任务，优先级紧随 Top 10。

## 8. 需要用户 / 厂商提供什么

按“一份文件能解锁一行 L2”的思路，最小请求如下。

### 8.1 给用户（内部或社区）

1. **每台仪器一份最小代表性导出 + 一份边界导出**（截断、旧版本、异常单位各一）。
2. **采集元数据**：仪器型号、软件与版本、X 轴单位与方向、采集日期、是否做过基线/
   衰减校正。没有这些，数值对拍只能对到“点数对”。
3. **书面再分发许可**：优先 CC0 / CC-BY-4.0；退一步允许“仅在 CI 外本地验证”，
   我们走 `SPECTRA_IO_LOCAL_FIXTURES`，文件不离开你的机器。
4. **不要提供**含个人信息、未发表数据、客户合同约束的文件；这类数据只做本地验证。

### 8.2 给厂商 / 应用工程师

1. 公开 SDK、示例代码包、demo 数据包的**样本再分发条款**（很多厂商允许随 SDK 分发，
   但不允许再分发到第三方仓库）。
2. 一份“官方认可的导出”作为互操作基准：我们用它的数值对拍写路径（`.asm`、JCAMP、
   CSV 导出）。
3. 格式版本变更说明（例如 OPUS 新块类型、ChemStation 新变体），用于更新
   `docs/provenance.md` 的置信度。

### 8.3 需要用户确认的三件事

- 是否接受把 CC-BY-4.0 的第三方论文数据（Zenodo）作为公开语料？当前已按此执行，
  每份都保留作者署名与 DOI/记录号。
- 是否允许公开语料总量到 ~5 MB？当前 9 份真实文件约 0.78 MB；若引入 AVIRIS/EMIT 子区或
  mzML，需要设定上限。
- `bruker-dpt` 的 catalogue 登记缺口由谁收口（catalogue 是生成的，需要先补源数据）。

## 9. 风险

| 风险 | 影响 | 处理 |
|---|---|---|
| 把“格式开放”误当“样本可再分发” | 法务风险 | 逐文件登记许可 + 白名单；NIST 案例已按此拒绝 |
| 用合成样本冒充真实验证 | 支持矩阵失真 | 等级只由真实文件决定；`test_sample_gap.py` 校验 L2 必须有入库样本 |
| 真实文件不足导致矩阵“看起来”全绿 | 用户误判 | 矩阵显式列出“真实样本：no”与渠道 |
| 路由缺口长期存在 | 用户拿到真实文件仍读不了 | `test_corpus_routing.py` 的 xfail 会在修好后 XPASS |
| 第三方数据被撤回或改版 | 引用失效 | 每份记录 sha256 + 来源 URL + 记录号/DOI |
| 语料膨胀 | 仓库变大 | 只入库读取所需最小子集；大文件走 external |

## 10. 复现与维护

```bash
uv sync --all-packages --extra nc4          # h5py 仅 netCDF-4 用例需要
uv run pytest tests/conformance/test_corpus_provenance.py -q
uv run pytest tests/conformance/test_corpus_l2.py -q
uv run pytest tests/conformance/test_sample_gap.py -q
uv run pytest tests/conformance/test_corpus_routing.py -q -rxX

python tools/corpus/gap_matrix.py           # 重新生成 gap matrix
```

新增一条真实样本的固定流程：

1. 核对来源与**样本本身**的许可，能写进 `PROVENANCE.json` 才入库；
2. 取读取所需的最小子集，算 `sha256`；
3. 补 `format`、`dataset`、`expect`（或 `expect_error`）；
4. 跑 `test_corpus_l2.py`，数值必须来自实际读取而不是手抄；
5. 更新 `tools/corpus/sample-gap.json` 的等级、渠道与下一步，重跑生成器；
6. 若真实文件读不了：登记 known-gap 或 external，**不要**放松断言或改 reader。

## 11. 与支持矩阵的关系

`docs/formats/README.md` 的 `Evidence` 列只区分“声明了 experimental”与“没声明”，
并不代表真实样本验证。本路线图与 [sample-gap-matrix.md](sample-gap-matrix.md) 是它的
证据补充层：前者说“插件自称什么”，后者说“我们实际验过什么、下一份文件从哪来”。
两处不一致时，以本路线图为准，并在 `docs/provenance.md` 补断言来源。
