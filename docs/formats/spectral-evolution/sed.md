# Spectral Evolution `.sed` 光谱导出

## 状态

- 插件：`spectra-io-spectral-evolution-sed`
- 格式键：`spectral-evolution-sed`（入口点 `spectral_evolution_sed`，`docs/formats/catalogue.json` 同名）
- 扩展名：`.sed`
- 读：`key: value` 头 + `Data:` 段 + 列名行 + 逐点数据行
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/spectral_evolution_sed.py` 的 `build_sed`，产出 PSR-3500 风格文本）；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；真实 `.sed` 文件未交叉验证

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py`），`suffix` 参数未使用 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.sed` |

`detect` 是一次大小写敏感的字符串判断：头部（探测窗口，默认 64 KiB）按 UTF-8、`errors="replace"` 解码后，
必须同时出现 `Version:` 与 `Instrument:` 两个子串。
detector 命中直接得 5000（`DETECTOR_SCORE`），扩展名不叠加分数。

## 布局

```
Version: 4.0
Instrument: PSR-3500
Measurement: Reflectance
Channels: 2
Wavelength Range: 350-2500

Data:
Wvl	DN	Reflect. %
400.0000	...	...
```

解析规则（`parse_sed`）：

1. 逐行找 `strip().lower() == "data:"` 的行；找不到抛 `FormatError`（`the .sed file has no Data: section`）。
2. `Data:` 之前的行，凡含 `:` 的都按第一个 `:` 拆成键值，键做小写与空格换下划线后写入 metadata；
   不含 `:` 的行（空行、说明文字）忽略；同名键后出现的覆盖先出现的。
3. `Data:` 的**直接下一行**必须是列名行；不存在或列数不足 2、或有空单元格，抛 `FormatError`。
4. 列名切分顺序：有制表符按制表符切，否则有逗号按逗号切，否则按空白切。
5. 之后逐行读数据：跳过空白行；单元格数必须等于列名数，否则抛 `FormatError` 并带 1 基行号；
   任一单元格不能转 `float` 也抛 `FormatError`（带行号）。
6. 首列是波长轴，其余每列一条谱：单列时 y 为一维，多列时 `column_stack` 成 `(点数, 序列数)`。

固定约定：轴单位写死 `X_UNIT = "nm"`，不读文件里的 `Wavelength Range`；
轴标签取列名行第一格原文（合成样本中是 `Wvl`）。
首点大于末点时反转 x 与 y，并写 `metadata["x.reversed"] = True`。

列语义推断（`signal_kind`，先命中先返回）：

| 列名包含 | `sed.signal_kinds` 取值 |
|---|---|
| `reflect` | `reflectance` |
| `dn`、`reference`、`target` | `raw_counts` |
| 其它 | `unknown` |

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 列名行之后的每个数值列 | 唯一信号，`role="sample"`（Dataset 默认角色）；多列时第二维为 `series` |
| 首列 | `Axis(unit="nm", label=列名第一格)` |
| `Data:` 之前的键值 | 顶层 metadata 键（`version`、`instrument`、`measurement`、`channels`…） |
| 列名 | `metadata["sed.columns"]`（不含首列） |
| 列语义、轴单位 | `metadata["sed.signal_kinds"]`（与列一一对应）、`metadata["x.unit"] = "nm"`；降序时写 `x.reversed` |

## 已知缺口

- 只支持单个 `Data:` 段：第二段 `Data:` 行会被当作数据行，因非数值直接抛 `FormatError`。
- 列名行必须是 `Data:` 的直接下一行；中间夹空行、注释或任何说明行都会导致失败。
- 单位硬编码 `nm`；文件中的波长范围、波段数、测量模式等只作为字符串留在 metadata，不参与换算。
- 没有暗电流/白参考/仪器响应校准，也没有反射率百分比与 DN 之间的换算分支。
- 数据行要求等宽，任何一行列数不符即整个文件失败，没有“跳过坏行”的容错。
- `signal_kind` 是子串猜测，`Reference` 列会落到 `raw_counts`，且不区分目标/参考的物理含义。
- 不解析任何二进制 `.sed` 变体，也不处理厂商的 `.sed` 加边车文件组合。
- 仅合成样本；真实 PSR/RS 系列导出的头字段差异未验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `key: value` 头 → `Data:` → 列名行 → 逐点行，列名首格为波长 | `docs/formats/catalogue.json` 的 `spectral-evolution-sed` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/spectral-evolution-sed.md`）；`docs/capabilities.md` 的同名小节 | AGPL，仅读事实 | unknown（社区描述，未核实） |
| 列语义推断与 `sed.*` 键名 | 仓库 `reader.py` 的既有实现；`docs/provenance.md` 无本格式登记行 | 本项目自有 | unknown（本项目合成契约） |
| `detect` 需要 `Version:` 与 `Instrument:` | 同上；包内测试 `test_reads_an_export` 与 `test_a_missing_data_section_is_rejected` | 本项目自有 | verified（仅合成样本） |
