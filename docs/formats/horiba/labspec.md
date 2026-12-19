# Horiba LabSpec 文本导出（.txt / .dat）

## 状态

- 插件：`spectra-io-horiba-labspec`
- 格式键：`horiba-labspec`（入口点 `horiba_labspec`，`docs/formats/catalogue.json` 同名）
- 扩展名：`.txt`、`.dat`
- 读：三种数值布局的文本导出（两列、逐谱行、地图行）
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/horiba_labspec.py` 的 `build_labspec` 与 `build_labspec_series`）；插件未声明 `experimental`；真实 LabSpec 导出未交叉验证；`map_rows` 布局没有生成器

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py`），`suffix` 参数未使用 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.txt`、`.dat` |

`detect` 的判定顺序（头部 4096 字节按 UTF-8、`errors="replace"` 解码后转小写）：
`labram` = 文本含 `#instrument=labram` 或 `#instrument=\tlabram`；
含 `#acq. time` 且（含 `#axis` 或 `labram` 或含 `#laser`）即命中；
否则要求 `labram` 且同时含 `#spectro` 与 `#laser`。
detector 命中直接得 5000（`DETECTOR_SCORE`），扩展名不再叠加分数；
`.txt`/`.dat` 与 `spectral-table`、`csv` 等通用文本插件共用。detector 命中时压过
所有通用插件；detector 未命中时 `.dat` 仍靠 priority 20 对 80 胜 `spectral-table`，
而 `.txt` 上通用插件 `csv` 声明了 `fallback=True`，由它接手（v1.5 P0-1）。

## 行格式

文本按行分三类：`#` 开头是表头记录（去掉 `#` 后按第一个 `=` 拆键值，没有 `=` 的行丢弃）；
空行跳过；其它行交给 `_numbers`——把 `,`、`;`、制表符换成空格后逐个 `float()`，
**遇到第一个非数字 token 就停止**并返回已解析部分，空结果的行被静默跳过
（所以纯文本列名行不报错），同时记录行首制表符个数用于布局判定。

表头键归一化（小写、空格换下划线）后写入 `metadata["labspec.<键>"]`，因此 `#AxisType[0]`
变成 `labspec.axistype[0]`；`AxisType[N]`/`AxisUnit[N]` 另按 `_axis_index` 抽成字典（`N` 须能转 `int`）。

## 布局判定

`_layout` 按固定顺序判定，先命中先返回：

1. `AxisType[2]` 为 `X` 且 `AxisType[3]` 为 `Y` → `map_rows`；
2. 第二行单元格数 = 第一行 + 2 → `map_rows`；
3. 第一行有行首缩进（≥1 个制表符），或第一行数字多于 2 个且第二行 = 第一行 + 1 → `series_rows`；
4. 所有行都恰好 2 个数字 → `two_column`；
5. 其它 → `FormatError`（`the LabSpec export has an unsupported numeric layout`）。

| 布局 | 轴 | 信号 | 单位来源 |
|---|---|---|---|
| `two_column` | 每行第 1 列 | 每行第 2 列，一维 | `AxisUnit[0]` |
| `series_rows` | 第 1 行整行 | 之后每行去掉首列，形状 `(点数, 谱数)` | `AxisUnit[1]` |
| `map_rows` | 第 1 行整行 | 之后每行去掉前 2 列（空间 x、y），形状 `(点数, 面扫点)` | `AxisUnit[1]` |

`series_rows` 的行首单元格与 `map_rows` 的前两个空间坐标只用来做长度校验
（分别要求 `轴长 + 1`、`轴长 + 2`），内容本身不保留。
长度不符抛 `FormatError`；没有任何数值行抛 `FormatError`（`the LabSpec export holds no numeric data`）。

轴单位：`_unit` 依次尝试 `AxisUnit[目标索引]`、`[0]`、`[1]`，取第一个非空值，
再按别名表归一：`nm`/`nanometer` → `nm`，`um`/`micron` → `um`，
`cm-1`/`1/cm` → `cm-1`，`ev` → `eV`；其它字符串原样保留；全都没有时单位为 `None`。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 三种布局的数值区 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 首列/首行 | `Axis(unit=推断单位, label="axis")`，标签固定为 `axis` |
| 多条谱 | 第二维 `series` 轴，序号 0 起，label 为 `series` |
| `#` 表头、布局名、谱数 | `metadata["labspec.<键>"]`、`["labspec.layout"]`、`["labspec.spectrum_count"]` |
| 轴单位、降序 | `metadata["x.unit"]`；降序时反转 x 与 y 并写 `metadata["x.reversed"] = True` |

## 已知缺口

- 轴优先的**多列逐点表**（首行 `波长,样品1,样品2`，每行一点）没有分支：不满足任何布局条件时直接 `FormatError`。
- `map_rows` 的空间 x、y 坐标被丢弃，不写 metadata，也不建 `point` 轴。
- `series_rows` 的行标签（首列）被丢弃，不进入 series 名称。
- 只认 `#` 注释；`;` 或 `//` 注释不支持，带这些前缀的表头行会被当成数值行解析（首 token 非数字 → 静默跳过），
  且 `_numbers` 在第一个非数字 token 处截断，行内后续数字静默丢失。
- 没有读 LabSpec XML 导出的分支（catalogue 把 `.xml` 列在本格式名下，插件只声明 `.txt`/`.dat`）。
- 采集参数（激光、光栅、积分时间）只以原始键值对进 metadata，没有类型化字段。
- 仅合成样本，且 `map_rows` 与真实 LabSpec 导出均未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 三种数值布局（两列 / 逐谱行 / 地图行）与 `#key=value` 表头 | `docs/research/reference-projects.md` 第 18 项 horiba-raman（“处理多列/逐谱行布局”）；`docs/formats/catalogue.json` 的 `horiba-labspec` 条目把 `reference_doc` 指向 nirs4all-formats `docs/formats/horiba-labspec.md` | MIT / AGPL，仅读事实 | reported |
| 布局判定顺序、缩进与列数条件、单位别名表、`labspec.*` 键名 | 仓库 `reader.py` 的既有实现；`docs/formats/catalogue.json` 的 `nirs4all_status: Partial` 与 `docs/capabilities.md` 的三布局描述 | 本项目自有 | unknown（社区描述，未核实） |
| `detect` 的 `#instrument=LabRAM`、`#acq. time`、`#laser`、`#spectro` 线索 | 同上，仅由合成样本验证 | 本项目自有 | unknown（社区描述，未核实） |
