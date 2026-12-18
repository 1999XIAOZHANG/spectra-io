# Oracle 对拍报告（批次 0）

- 目标版本：spectra-io 1.0.0 准备期
- 对拍基线：`c90d162`（`feat(formats): add batch 0 readers`）
- 对拍日期：2026-12-18
- 范围：MAT v5/v7、RData、ASD FieldSpec、Excel XLSX、BUCHI NIRCal（无 oracle）
- 原则：只记录差异，不修改任何 reader、共享 fixture 生成器或共享文件

## 1. 机制

```
tools/oracles/
├── bootstrap.py          # 创建 tools/oracles/.venv（独立 venv，gitignored）
├── requirements.txt      # scipy / openpyxl / pyasdreader / rdata，全部 BSD/MIT
├── oracle_runner.py      # 子进程执行 + 中性 JSON 解码（测试进程不 import oracle 包）
└── probes/
    ├── mat_scipy.py          # scipy.io.loadmat → 原始变量
    ├── rdata_rdata.py        # rdata.read_rda → 原始变量
    ├── rdata.R               # Rscript + load() → 原始变量（R 可用时优先）
    ├── asd_pyasdreader.py    # pyASDReader.ASDFile → 谱/白参考/校准
    └── excel_openpyxl.py     # openpyxl → 活动工作表原始单元格
```

- 每个 probe 只接收 `--input <文件路径>`，只输出一份中性 JSON：
  `{"ok": bool, "tool": ..., "version": ..., ...}`。解析失败时 `ok=false` 且带
  `error`，不会把外部库对象或异常栈带进测试进程。
- 测试进程（`uv run pytest`）不 import scipy / openpyxl / pyASDReader / rdata；
  `tests/oracle/conftest.py` 通过 `subprocess` 调用隔离解释器，并清空
  `PYTHONPATH`、使用 `-I` 隔离模式。
- 解释器默认 `tools/oracles/.venv/bin/python`，可用
  `SPECTRA_IO_ORACLE_PYTHON` 覆盖。
- 运行方式：

```bash
uv run python tools/oracles/bootstrap.py     # 一次性创建 oracle venv
uv run pytest -m oracle -v                   # 只跑 oracle 对拍
uv run pytest                                # 默认：oracle 用例全部 skip
```

跳过规则：

| 情况 | 行为 |
|---|---|
| 未指定 `-m oracle` | 全部 oracle 用例 skip（`uv run pytest` 默认行为） |
| `tools/oracles/.venv` 不存在 | 依赖该 venv 的用例 skip，提示 bootstrap |
| venv 中缺某个模块 | 该格式用例 skip，报告说明 |
| 无 `Rscript` | RData 自动降级到 MIT `rdata` 包；两者都没有才 skip |
| Excel reader 缺 openpyxl extra | Excel 用例 skip（`importlib.util.find_spec`，不 import） |

## 2. 结论总表

| 格式 | Oracle | 版本 | 许可 | 本机可用 | 结论 |
|---|---|---|---|---|---|
| MAT v5 | scipy.io.loadmat | 1.18.0 | BSD-3 | 是 | **一致**（轴/矩阵数值 1e-12 内） |
| MAT v7（仓库合成样本） | scipy.io.loadmat | 1.18.0 | BSD-3 | 是 | **差异**：oracle 视为 v7.3 并拒绝 |
| MAT v7（规范化样本） | scipy.io.loadmat | 1.18.0 | BSD-3 | 是 | **一致** |
| RData | R / Rscript | — | R 自身 | **否**（环境无 R，apt 镜像不可达） | **无法用 R 验证**（已 skip） |
| RData（降级） | rdata | 1.0.0 | MIT | 是 | **差异**：reader 未消费 12 字节版本头 |
| ASD rev 1/6/7/8 | pyASDReader | 1.2.3 | MIT | 是 | **部分一致**：目标谱与白参考一致；校准块偏移差 2 字节 |
| Excel XLSX | openpyxl | 3.1.5 | MIT | 是 | **一致** |
| BUCHI NIRCal | 无公开 oracle | — | — | — | **仅合成样本，未验证** |

测试通过情况（本机）：

```text
uv run pytest -m oracle -q     → 12 passed（工作区已装 openpyxl extra）
uv run pytest -m oracle -q     → 11 passed, 2 skipped（未装 openpyxl extra：Excel oracle 用例与 Excel 插件测试均 skip）
uv run pytest -q               → 239 passed, 12 skipped（openpyxl extra 已装）
uv run pytest -q               → 235 passed, 16 skipped（默认 uv sync --all-packages）
```

## 3. 逐格式差异与复现

### 3.1 MAT v5 — 一致

`fixtures_gen.matlab.build_mat()` 生成的 v5 文件由 scipy 与 reader 读出相同的
`wavelength`（8×1）和 `spectra`（8×2）变量，数值一致。

```bash
uv run pytest -m oracle tests/oracle/test_matlab_oracle.py::test_mat_v5_matches_scipy -v
```

### 3.2 MAT v7 — 仓库样本与 oracle 不一致

**现象**：`build_mat_v7()` 生成的文件被 scipy 直接拒绝：

```text
NotImplementedError: Please use HDF reader for matlab v7.3 files, e.g. h5py
```

**原因**（两处非规范，均属 fixture，不在 reader）：

1. `_mat_header(0x0200)` 把头部版本写成 `0x0200`。MATLAB 的版本语义是：
   - `0x0100` = MAT v5，v7 的“压缩元素”文件也仍然声明 `0x0100`；
   - `0x0200` = v7.3，此时文件必须是 HDF5。
   样本的头部声明 `0x0200`，内容却是 `miCOMPRESSED` + 非 HDF5，属于自相矛盾。
   scipy 按 `0x0200` 判定 v7.3，因此拒绝。
2. `miCOMPRESSED` 元素的声明长度没有包含 8 字节对齐的零填充。MATLAB 写出的
   压缩元素把填充计入长度；否则 oracle 计算的下一个元素位置会错位
   （scipy 报 `Expecting miMATRIX type here, got 0` 或 `could not read bytes`）。

**影响**：reader 对这两种情况都宽容，因此仓库样本能读；真实 MATLAB v7 文件通常
声明 `0x0100` 且长度已对齐，风险主要在 `metadata["mat.version"]` 会把 v7 样本
报成 `512`（0x0200），容易被误读为 v7.3。

**复现**：

```bash
uv run pytest -m oracle \
  tests/oracle/test_matlab_oracle.py::test_documented_difference_repo_v7_fixture_is_not_a_v73_file -v
```

**可复现的规范化用例**：`tests/oracle/helpers.py::canonical_mat_v7()` 只修正上述
两点（头部版本改 `0x0100`、压缩长度计入填充），reader 与 scipy 随即一致：

```bash
uv run pytest -m oracle tests/oracle/test_matlab_oracle.py::test_mat_v7_canonical_matches_scipy -v
```

### 3.3 RData — reader 少读 12 字节版本头（高风险）

**环境限制**：本机没有 R/Rscript，`apt-get update` 连接的镜像
`mirrors.volces.com` 网络不可达，无法安装 R。因此 R 主 oracle 用例在本机 skip；
报告用 MIT `rdata` 1.0.0 作为降级 oracle 完成交叉验证，结论需 R 实机复核。

**现象 A（仓库样本）**：`build_rdata()` 生成的文件以 `RDX2\nX\n` 后直接跟
pairlist，缺少 R 写出的 12 字节版本块。`rdata` 把 pairlist 标签 `1026` 当成
格式版本并拒绝：

```text
NotImplementedError: Format version 1026 unsupported
```

reader 能读该样本（`n_points=8, n_series=2`），但这只证明 reader 与生成器自洽。

**现象 B（规范化样本）**：在 `RDX2\nX\n` 后插入 R 的版本块
`format=2, R=4.3.1, min=3.5.0`（`tests/oracle/helpers.py::canonical_rdata()`）后：

- `rdata` 正常读出 `wavelength`（8）与 `spectra`（8×2）；
- spectra-io reader 抛出 `FormatError: truncated RData byte string`。

**原因**：`_read_rdata()` 在检查 `raw[5:7] == b"X\n"` 后直接从偏移 7 开始
`_RReader`，把 3 个 big-endian 版本整数当成 SEXP flags。R 的 `save()` 输出是
`RDX2\n` + `X\n` + 3 个 int + 对象，所以真实 `.rda`/`.RData` 很可能全部读失败。
这属于 reader 逻辑问题，本次按任务要求只报告，不修改。

**复现**：

```bash
uv run pytest -m oracle \
  tests/oracle/test_rdata_oracle.py::test_documented_difference_repo_rdata_has_no_version_header -v
uv run pytest -m oracle \
  tests/oracle/test_rdata_oracle.py::test_canonical_rdata_matches_the_oracle_but_not_the_reader -v
```

**R 实机复核方法**（有 R 的机器）：

```bash
Rscript -e 'w <- 400 + 10*(0:7); s <- cbind(exp(-((w-700)/90)^2), 1.5*exp(-((w-780)/90)^2));
            save(wavelength=w, spectra=s, file="real.rda", compress=FALSE)'
uv run pytest -m oracle tests/oracle/test_rdata_oracle.py -v
```

若 `Rscript` 在 `PATH` 中，测试会优先调用 `tools/oracles/probes/rdata.R`，无需改代码。
该 R 脚本在本机无法执行验证，仅通过分层降级保证缺 R 时不阻塞。

### 3.4 ASD FieldSpec — 目标谱/白参考一致，校准块偏移差 2 字节

**现象 A（仓库样本被 oracle 拒绝）**：`build_asd()` 的头部有三处非规范值：

1. 头部 `integration time = 16`，而 ASD 的 `IT_ms_e` 只接受 8、17、34、68…；
2. 白参考 flag 写 `1`，VB6 布尔约定 true 为 `-1`（0xFFFF）；
3. 校准头 `integration time = 1000`，同样不是合法枚举。

pyASDReader 在这三处严格校验，`metadata` 解析失败（`metadata is None`），
reader 则全部宽容接受。

**现象 B（修正后目标谱/白参考一致）**：仅修正上述 3 个字段
（`helpers.asd_for_oracle()`），rev 1/6/7/8 的以下数据与 pyASDReader 完全一致：

- 波长轴：`400 + 1*nm`；
- target spectrum；
- white reference（rev ≥ 2）。

```bash
uv run pytest -m oracle tests/oracle/test_asd_oracle.py -v
```

**现象 C（校准系列偏移，reader 侧问题）**：把 classifier 块改成厂商布局的
20 个字符串（`helpers.asd_with_canonical_classifier()`，仅删除一个空 bstr）后：

- pyASDReader 读出 `calibration.absolute`；
- spectra-io reader 抛 `FormatError: truncated ASD calibration header`。

**原因**：`packages/formats/asd/fieldspec/src/spectra_io_asd/constants.py` 的
`CLASSIFIER_FIELDS = 21`，而 pyASDReader（移植自 ASD 官方 C# 读取器）按 20 个
字符串跳过。仓库生成器也写 21 个空串，所以样本自洽；换成厂商布局后校准块
偏移 2 字节，reader 找不到校准计数。属 reader/共享常量问题，本次不修改。

**复现**：

```bash
uv run pytest -m oracle \
  tests/oracle/test_asd_oracle.py::test_documented_difference_repo_fixture_is_rejected_by_pyasdreader -v
uv run pytest -m oracle \
  tests/oracle/test_asd_oracle.py::test_documented_difference_calibration_block_offset -v
```

**影响**：目标谱、白参考解析可信；校准系列（absolute/base/lamp/fiber）在真实
厂商文件上存在读错风险，建议在下个批次用真实 `.asd` 样本复核后再对外承诺。

### 3.5 Excel XLSX — 一致

openpyxl 与 reader 读出相同的活动工作表、表头
`["wavelength", "sample", "background"]` 和数值列；`x` 与两列 `y` 在 1e-12 内一致。

需要注意：reader 需要可选依赖，工作区默认 `uv sync --all-packages` 不安装
openpyxl，此时 Excel oracle 用例会 skip。本机验证命令：

```bash
uv sync --all-packages --all-extras       # 安装 spectra-io-excel[xlsx]
uv run pytest -m oracle tests/oracle/test_excel_oracle.py -v
```

CI 若希望跑该用例，需要显式安装 extra；不安装则保持 skip，不产生失败。

### 3.6 BUCHI NIRCal — 无公开 oracle

没有找到可独立安装、许可兼容的 NIRCal 读取器（BUCHI 官方软件不开源），
因此本批次**只保留合成样本测试**，不做 oracle 对拍。建议向用户征集真实
`.nir` 样本，走 `SPECTRA_IO_LOCAL_FIXTURES` 回归流程后再宣称真实文件可用。

## 4. 与仓库约束的边界

- 未修改任何 reader、`Dataset`/`FormatPlugin` 契约、`ole.py`/`binary.py`/`table.py`。
- 未修改 `uv.lock`、根 README、支持矩阵、`catalogue.json`、`provenance.md`、
  共享 fixture 生成器或已提交 fixture。
- 未新增运行时依赖：oracle 依赖只存在于 `tools/oracles/requirements.txt` 和
  gitignored 的 `tools/oracles/.venv`。
- 未提交任何厂商文件；所有输入都是 `tools/fixtures-gen` 的合成样本，或测试内
  临时规范化后的副本。
- 规范化只发生在测试临时目录：`tests/oracle/helpers.py` 中的
  `canonical_mat_v7` / `canonical_rdata` / `asd_for_oracle` /
  `asd_with_canonical_classifier`。

## 5. 后续建议（交给对应 owner，不在本任务内改）

1. RData：在 `_read_rdata()` 中消费 3 个 big-endian 版本整数，并用真实 R
   `save()` 样本补回归；这是本批次最高风险项。
2. ASD：核对 `CLASSIFIER_FIELDS`（20 vs 21）与校准块偏移，用真实 `.asd` 样本
   验证；同时把生成器的 IT/参考 flag 改成合法取值。
3. MAT：把 v7 生成器的头部版本改为 `0x0100`，压缩元素长度计入 8 字节填充；
   这样仓库样本可直接被 scipy/Octave 读取，oracle 无需规范化。
4. RData/ASD 的样本规范化逻辑在 reader 修复后应能删除，届时 oracle 测试会
   直接对原始 fixture 生效。

## 6. 修复记录（release/1.0.0）

三个确认问题已在 oracle patch 之后修复，oracle 测试从“记录差异”改为直接对拍原始 fixture：

| 问题 | 修复侧 | 变更 | 回归测试 |
|---|---|---|---|
| RData 版本块 | reader + fixture | `_read_rdata()` 消费 `X\n` 后的 12 字节版本块并校验序列化版本（2/3），metadata 记录 writer / min reader 版本；生成器写入 `2 / R 4.3.1 / 3.5.0` | `test_rdata_numeric_vectors_and_matrix`、`test_rdata_without_version_block_is_rejected`、`test_repo_rdata_matches_the_oracle` |
| ASD 校准偏移 | reader + fixture | `CLASSIFIER_FIELDS` 21→20；校准头 `<b 20s i h h` 实际 29 字节，reader 原来只前进 27 字节（这是 oracle 复核时发现的第二个 2 字节偏移）；生成器同步 20 个分类器字段，`integrationTime` 1000→17，参考 flag 1→-1，校准 IT 1000→1088 | `test_asd_revisions`、`test_asd_fixture_uses_vendor_header_values`、`test_calibration_series_matches_pyasdreader` |
| MAT v7 头/填充 | fixture | 头版本 `0x0200`→`0x0100`；`miCOMPRESSED` 声明长度计入 8 字节零填充 | `test_mat_v7_compressed_elements`、`test_mat_v7_compressed_sizes_include_padding`、`test_mat_v7_matches_scipy` |

`canonical_mat_v7` / `canonical_rdata` / `asd_for_oracle` /
`asd_with_canonical_classifier` 已随修复删除；oracle 现在直接读取
`tools/fixtures-gen` 的原始输出。R 实机仍不可用，RData 对拍继续使用 MIT `rdata`
降级 oracle。

复核结果：默认套件 `243 passed, 15 skipped`；`pytest -m oracle` 在
`openpyxl` extra 下 `11 passed`（MAT v5/v7、RData、ASD rev 1/6/7/8、Excel）。
