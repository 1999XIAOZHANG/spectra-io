# Shimadzu UVProbe ASCII 导出（.txt）

## 状态

- 插件：`spectra-io-shimadzu-uvprobe`
- 格式键：`shimadzu-uvprobe`（入口点 `shimadzu_uvprobe`，`docs/formats/catalogue.json` 同名）
- 扩展名：`.txt`
- 读：`Spectrum Data` 标题 + 轴优先表的 ASCII 导出
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/shimadzu_uvprobe.py` 的 `build_uvprobe`）；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；真实 UVProbe 导出未交叉验证

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py`），要求 `suffix` 属于 `EXTENSIONS`（`.txt`） |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.txt` |

`detect` 做两件事：

1. 扩展名必须是本插件声明的 `.txt`（`suffix` 为空时跳过这项检查，便于直接调用）；
2. 把头部（探测窗口，默认 64 KiB）按 UTF-8、`errors="replace"` 解码，判断其中是否出现常量
   `TITLE = "Spectrum Data"`（不区分大小写，纯子串匹配）。

detector 命中直接得 5000（`DETECTOR_SCORE`），扩展名不叠加分数；与
`spectral-table`（priority 80）同为内容探测时，靠 priority 20 抢先。

第 1 条是 v1.5 P0-2 的修复点：`Spectrum Data` 是普通英文短语，Allotrope ASM
导出的 `spectrum data cube` 键也包含它。只看子串会让本插件认领 `.asm.json`，
再报出 “the spectral table has no numeric rows”。加上扩展名条件后，`.asm.json`
由 `allotrope-asm` 按多段扩展名认领，读时得到 “`allotrope-asm` cannot read
files” 这条可诊断的错误。

## 布局

解析委托给 core 的 `spectra_io.table.parse_axis_first_table`（`format_name="shimadzu-uvprobe"`）。
文件形状：

```
Spectrum Data
Wavelength_nm,sample_s000,sample_s001
200.0000,0.10000000,0.11000000
205.0000,0.20000000,0.22000000
...
```

- 标题行：reader 另外扫一遍，取第一个 `strip()` 后以 `spectrum data` 开头的行原文写入
  `metadata["shimadzu.title"]`（因此检测器之外的调用也能拿到标题）。
- 表头行：共享解析器取“至少 2 个单元格、且下一个非空非注释行整行是数字”的第一行；
  第一格是轴名，其余是序列名。
- 分隔符：行内有 `,` 用逗号切，否则有制表符用制表符切，否则按空白切。
- 数值区：空行与 `;`、`#` 开头行跳过；单元格数与表头不一致、或含非数值单元格的行被跳过
  （共享解析器记 `table.notes`，但本插件不保留，见“已知缺口”）。
- 前言里 `key: value` 形式的行由共享解析器读成 metadata 键（小写、空格换下划线），
  但本插件**不使用**这部分（见“已知缺口”）。

轴单位：`table.axis_unit` 非空则用它，否则固定回退常量 `X_UNIT = "nm"`。
共享解析器的单位来源是表头后缀 `_nm`/`_um`/`_cm-1`，其次是 `x units`/`xunits`/`x unit`/
`wavelength units`/`wavelength_units`/`units` 这类元数据键。

信号：`table.values` 形状为 `(点数, 序列数)`；只有 1 列时降为一维，
多列时保持 `(点数, 序列数)`。轴为降序（首点大于末点）时整体反转，并写 `metadata["x.reversed"] = True`。

错误：找不到表头抛 `FormatError`（`no spectral table header found`）；表头之后没有任何可用数值行抛
`FormatError`（`the spectral table has no numeric rows`）。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 数值列 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 表头第一格 | `Axis(unit=单位, label=表头首格原文)` |
| 多个样品列 | 第二维 `series` 轴，序号 0 起，顺序即列顺序 |
| 标题行 | `metadata["shimadzu.title"]` |
| 序列名 | `metadata["shimadzu.columns"]`（表头去掉首列） |
| 轴单位 | `metadata["x.unit"]` |
| 降序轴 | `metadata["x.reversed"] = True` |

## 已知缺口

- 共享解析器产出的前言元数据（如 `Wavelength Range: 190-1100`）被丢弃：
  reader 新建 `Metadata()`，只写 `shimadzu.*` 与 `x.unit`，不合并 `table.metadata`。
- 被跳过的坏行因此不留痕迹（`table.notes` 也不在 `table.metadata` 之外保留），没有任何告警或计数。
- 单位回退写死 `nm`；没有读取仪器单位字段或 `Spectrum Data` 之外的标题信息的分支。
- 只认 `Spectrum Data` 一个字面标题，其他 UVProbe 导出（时间扫描、定量、动力学文本）不会被本插件认领。
- 序列名只进 metadata，不写入 `Signal.name`；不允许用户指定主列。
- 没有 `.kin` 或原生 `.spc` 的分支（分别属于 `agilent-uvprobe` 与 `shimadzu-native`）。
- 仅合成样本，列名与前言行随 UVProbe 版本变化的实际情况未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 导出以 `Spectrum Data` 为标题、其后是轴优先表 | `docs/formats/catalogue.json` 的 `shimadzu-uvprobe` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/shimadzu-uvprobe.md`）；`docs/capabilities.md` 的“Spectrum Data 标题 + 轴优先表” | AGPL，仅读事实 | unknown（社区描述，未核实） |
| 表头/数值区解析规则、单位推断、`shimadzu.*` 键名 | 仓库 `reader.py` 与 core `spectra_io/table.py` 的既有实现；`docs/provenance.md` 无本格式登记行 | 本项目自有 | unknown（本项目合成契约） |
| `detect` 匹配 `Spectrum Data` 子串并要求 `.txt` 扩展名 | 同上；包内测试 `test_the_export_is_recognised_by_content`；v1.5 P0-2 | 本项目自有 | verified（仅合成样本） |
