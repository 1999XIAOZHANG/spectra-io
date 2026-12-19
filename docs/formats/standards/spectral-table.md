# 轴优先光谱表格（通用文本，只读）

## 状态

- 插件：`spectra-io-spectral-table`
- 格式键：插件名 `spectral-table`（入口点 `spectral_table`）；`docs/formats/catalogue.json` 的条目键是 `row-spectral-table`
- 扩展名：`.csv`、`.tsv`、`.txt`、`.dat`、`.asc`、`.spt`、`.spu`（来自 `constants.py` 的 `EXTENSIONS`）
- 读：前言（注释或 `key: value`）+ 一行表头（首列是轴）+ 逐点数值区
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/spectral_table.py` 的 `build_table`）；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；未用真实厂商文本导出对拍

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py` → core `looks_like_axis_first`），`suffix` 参数未使用 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_GENERIC_DETECTOR` = 80 |
| 扩展名 | 见上，7 个 |

`detect` 只看内容，两条判据：① 头部（探测窗口，默认 64 KiB；UTF-8、`errors="replace"`）转小写后含任一 `AXIS_KEYS`
（`first column`、`x axis`、`axis`、`x-axis`、`x values`）；② 否则取第一个非空、非 `;`/`#` 开头的行，
按逗号→制表符→空白切分后的第一格，小写后属于 `AXIS_LABELS`（`x`、`x-axis`、`axis`、`wavelength`、
`wavelengths`、`wavelength_nm`、`wavelength_um`、`wavelength_cm-1`、`wavenumber`、`wavenumbers`、
`wavenumber_cm-1`、`raman shift`、`nm`、`um`）。

判据 ① 里的 `axis` 是纯子串，宽到几乎任何提到 “axis” 的文本都会命中；因此本插件的定位是**兜底**：
priority 80 高于所有通用插件，但低于厂商探测器（20）。detector 命中即得 5000（`DETECTOR_SCORE`），
扩展名不叠加；若另一个插件同样以内容探测器命中且 priority 相同，`sniff` 会抛 `AmbiguousFormatError` 而不是猜。

## 布局与解析

解析委托给 core 的 `spectra_io.table.parse_axis_first_table`（`format_name="spectral-table"`）；切分规则：行内有 `,` 按逗号，否则有制表符按制表符，否则按空白。

1. 逐行扫描，空行跳过；`;`、`#` 开头为注释（体内含 `:` 当键值对，否则记一条 note）；
   含 `:` 且整行不像数字的行，按第一个 `:` 拆成键值对（键小写、空格换下划线）；
2. 其余行尝试作为表头：单元格数 ≥ 2，且**下一个**非空非注释行整行都是数字，则当前行是表头，扫描停止；
3. 表头第一格是轴名，其余是序列名；
4. 数值区逐行：列数不等于表头则记 note 并跳过；含非数值单元格也记 note 并跳过；
5. 一条数值行都没有则抛 `FormatError`；找不到表头也抛 `FormatError`。

轴单位与类型（`axis_unit`）：先看表头后缀 `_nm`/`_um`/`_cm-1`，再查元数据键 `x units`、`xunits`、`x unit`、
`wavelength units`、`wavelength_units`、`units`；表头本身是 `AXIS_LABELS` 之一则单位 `None`、类型 `index`；
都没有则 `(None, "unknown")`，`UNIT_KINDS` 只覆盖 nm/nanometer/um/micron/cm-1/cm^-1/1/cm/raman shift。

`parse_axis_first_table` 写入的 metadata：前言键值、`table.axis_label`、`table.columns`、`table.notes`（前 10 条跳过原因）；本插件另加 `spectral_table.axis_label`、`spectral_table.columns`、`spectral_table.signal_kinds`、`x.unit`。
列语义推断（`signal_kind`，先命中先返回）：

| 列名包含 | `spectral_table.signal_kinds` |
|---|---|
| `reflect`、`refl`、`r%` | `reflectance` |
| `absorb`、`trans`、`t%` | `absorbance` |
| `dn`、`counts`、`raw`、`intensity`、`signal` | `raw_counts` |
| 其它 | `unknown` |

信号：`table.values` 为 `(点数, 序列数)`，只有 1 列时降为一维；首点大于末点时反转 x 与 y，并写 `metadata["x.reversed"] = True`。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 数值列 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 表头第一格 | `Axis(unit=推断单位, label=表头首格)` |
| 多个序列列 | 第二维 `series` 轴，序号 0 起，顺序即列顺序 |
| 前言键值 | 顶层 metadata（键已归一化） |
| 列名与列语义 | `spectral_table.columns`、`spectral_table.signal_kinds`；`metadata["x.unit"]` 可能为 `None` |
| 跳过原因 | `metadata["table.notes"]`（最多 10 条） |

`constants.py` 里另有一份 `REFLECTANCE_LABELS`/`ABSORBANCE_LABELS`/`COUNTS_LABELS`，但插件只从该模块导入 `EXTENSIONS`；实际生效的是 `reader.py` 内的同名元组。

## 已知缺口

- 只认轴优先方向；“首行是轴、每行一条谱”的行优先布局没有分支；`;` 开头的行一律当注释，分号分隔的数据表无法读取。
- 表头判定依赖“下一行整行是数字”；若首个数据行含 `NaN` 文本或空单元格，表头识别会失败并报 `FormatError`；
  `_looks_numeric` 只接受常规十进制与指数写法，不认 `NaN`、`Inf`、千分位、括号负数。
- 坏行（列数不符、含非数值）静默跳过，只留前 10 条 note，不告警也不统计总数。
- 轴类型 `wavelength`/`wavenumber`/`index`/`unknown` 只作为返回值用了一下，未写入 Dataset metadata；
  未登记的单位字符串原样写入 `x.unit`，类型记 `unknown` 且不外露。
- 前言键值与 `table.*` 键共用一个命名空间，同名前言键可能被覆盖，无冲突提示。
- `.spt`/`.spu` 与 `pp-systems-unispec` 的扩展名重叠，靠 detector 与 priority 区分，扩展名本身没有排他性。
- 只能读：没有任何写出路径，也没有“不识别轴列时用点序号”的分支（无轴列直接找不到表头）；仅合成样本，误判率未验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 前言 + 表头 + 数值区的轴优先表结构、`_nm`/`_cm-1` 后缀与 `X Units` 类单位键 | `docs/capabilities.md` 的“轴优先光谱表格”小节；`docs/formats/catalogue.json` 的 `row-spectral-table` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/row-spectral-table.md`） | AGPL，仅读事实 | unknown（社区描述，未核实） |
| 表头判定、分隔符顺序、跳过规则、`spectral_table.*` 键名 | 仓库 `packages/core/src/spectra_io/table.py` 与 `packages/formats/standards/spectral-table/src/spectra_io_spectral_table/reader.py`；`docs/provenance.md` 无本格式登记行 | 本项目自有 | unknown（本项目合成契约） |
| 降序轴归一与 `x.reversed` | 包内测试 `test_descending_axis_is_normalised` | 本项目自有 | verified（仅合成样本） |
