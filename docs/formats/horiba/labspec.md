# Horiba LabSpec 文本 / `.l6s` / XML 导出

## 状态

- 插件：`spectra-io-horiba-labspec`
- 格式键：`horiba-labspec`（入口点 `horiba_labspec`，`docs/formats/catalogue.json` 同名）
- 扩展名：`.txt`、`.dat`、`.l6s`、`.xml`
- 读：三种文本布局（两列、逐谱行、地图行）、LabSpec 6 单光谱二进制 `.l6s`、
  LabSpec XML 导出
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/horiba_labspec.py` 的
  `build_labspec`、`build_labspec_series`、`build_l6s`、`build_labspec_xml`）；
  插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；
  真实 LabSpec 导出未交叉验证；`map_rows` 布局没有生成器

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py`），读取后缀与头部 4096 字节 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.txt`、`.dat`、`.l6s`、`.xml` |

`detect` 的判定顺序（头部，即探测窗口，默认 64 KiB，按 UTF-8、`errors="replace"` 解码后转小写）：

1. 后缀 `.l6m` → 直接 `False`（面扫属于 `horiba-l6m`，即使两者共享 `LabSpec6` 签名）。
2. 后缀 `.l6s` → 只认 `LabSpec6` 签名。
3. 头部以 `LabSpec6` 开头但后缀不是 `.l6s` → `False`（不抢 `.l6m` 或无后缀的映射文件）。
4. 头部是 XML 且出现 `LSX_` 元素前缀 → 仅后缀为空或 `.xml` 时命中。
5. 后缀 `.xml` / `.l6s` 但内容不匹配 → `False`。
6. 其余按文本线索：`#instrument=labram`，或含 `#acq. time` 且（含 `#axis` 或
   `labram` 或含 `#laser`），或 `labram` 且同时含 `#spectro` 与 `#laser`。

detector 命中直接得 5000（`DETECTOR_SCORE`），扩展名不再叠加分数；
`.txt`/`.dat` 与 `spectral-table`、`csv` 等通用文本插件共用。detector 命中时压过
所有通用插件；detector 未命中时 `.dat` 仍靠 priority 20 对 80 胜 `spectral-table`，
而 `.txt` 上通用插件 `csv` 声明了 `fallback=True`，由它接手（v1.5 P0-1）。

`read_labspec` 按后缀与内容二次分派：`.l6s`（或 `LabSpec6` 开头）走 `_l6s`，
XML 走 `_xml`，其余走文本解析；`.l6m` 显式拒绝并提示改用 `horiba-l6m`。

互斥用例覆盖：`.l6m` 映射由 l6m 插件读取；LabSpec XML 与 XRDML、通用 XML 共存时
按内容判定；通用 `.txt` 表格不会被本插件的文本 detector 认领。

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

## `.l6s` 单光谱二进制

`.l6s` 与 `.l6m` 共用 LabSpec 6 容器（`LabSpec6` 签名），但只承载一条光谱：

- 前缀 20 字节：12 字节签名 + `u32 @0x0c` 标志位 + 4 字节保留；
- 标志位 `0x01` = 压缩、`0x04` = 字节重排；两种容器均明确拒绝，只解码未压缩载荷；
- 带标签的 `float32` 块与 `.l6m` 相同：`typm` 类型标签命名 `Spectr`/`Intens`，
  `uni` 标签给单位，计数标签给值个数，数据标签给载荷起点；
- 取第一个严格单调的 `Spectr` 作为轴，取最大的、长度是轴长整数倍的 `Intens`；
- 光谱数必须恰好为 1，多条谱的 `.l6s` 报错而不是取第一条；
- 轴降序时反转为升序并写 `labspec.*` 元数据。

写入 `labspec.container="labspec6_binary"`、`labspec.layout="single_spectrum"`、
`labspec.spectrum_count=1`、`labspec.warnings=["horiba_labspec6_binary_experimental"]`。

## XML 导出

LabSpec XML 的标签名没有语义，`ID` 属性才有；读取器只依赖以下稳定结构：

| 结构 | `ID` / 标签 | 含义 |
|---|---|---|
| `LSX_Tree` | 元素 | 元数据与轴树 |
| `LSX_Matrix` | 元素 | 数据矩阵 |
| `LSX_Row` | 元素，`Size` 属性 | 一条光谱；每行空格分隔的强度 |
| 元数据根 | `0x6C62D4D9` | 日期、实验参数、文件信息三组 |
| 标题 / 测量类型 | `0x6C7469D9` / `0x6D707974` | 文本 |
| 轴容器 / 轴根 | `0x7A74D9D6` / `0x7B697861` | 轴树 |
| 信号类型 / 信号轴 | `0x0` / `0x1` | 轴树子项 |
| 导航轴 | `0x2` / `0x3` | 面扫/线扫的 X、Y |
| 轴数组 / 单位 / 名称 | `0x7D6CD4DB` / `0x7C696E75` / `0x6D707974` | 文本或空格分隔数值 |
| 元数据键 / 两个值 | `0x6D6D616E` / `0x7D6C61DB` / `0x8736F70` | 键、显示值、校准值 |

- 一行 `LSX_Row` → 一维光谱；多行 → `(点数, 行数)`，保持文件顺序；
- 每行数值个数必须等于轴长；非数值或空轴报错；
- 轴降序时反转轴与所有行，并写 `x.reversed=True`；
- 导航轴只作为数组写入 `labspec.xml.navigation`，并给出
  `labspec.xml.navigation_matches_rows`，不重排数据；
- 元数据树平铺为 `labspec.xml.<section>.<key>` 字符串；`Objective`、`Grating`、
  `ND Filter`、`Laser (nm)`、`Spectro (nm)` 优先取第二个（校准）值；
- 单位去掉绝对波数后缀 `abs` 后按文本别名表归一。

## 已知缺口

- 轴优先的**多列逐点表**（首行 `波长,样品1,样品2`，每行一点）没有分支：不满足任何布局条件时直接 `FormatError`。
- `map_rows` 的空间 x、y 坐标被丢弃，不写 metadata，也不建 `point` 轴。
- `series_rows` 的行标签（首列）被丢弃，不进入 series 名称。
- 只认 `#` 注释；`;` 或 `//` 注释不支持，带这些前缀的表头行会被当成数值行解析（首 token 非数字 → 静默跳过），
  且 `_numbers` 在第一个非数字 token 处截断，行内后续数字静默丢失。
- `.l6s` 只解码未压缩容器；压缩（`0x01`）与字节重排（`0x04`）容器明确拒绝。
- XML 只按上表的 `ID` 结构读取；标签改名或 `ID` 变化的导出会报错而不是猜测。
- 采集参数（激光、光栅、积分时间）在文本分支只以原始键值对进 metadata，
  XML 分支只平铺为字符串，没有类型化字段。
- 仅合成样本，且 `map_rows`、真实 `.l6s` 与真实 XML 导出均未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 三种数值布局（两列 / 逐谱行 / 地图行）与 `#key=value` 表头 | `docs/research/reference-projects.md` 第 18 项 horiba-raman（“处理多列/逐谱行布局”）；`docs/formats/catalogue.json` 的 `horiba-labspec` 条目把 `reference_doc` 指向 nirs4all-formats `docs/formats/horiba-labspec.md` | MIT / AGPL，仅读事实 | reported |
| 布局判定顺序、缩进与列数条件、单位别名表、`labspec.*` 键名 | 仓库 `reader.py` 的既有实现；`docs/formats/catalogue.json` 的 `nirs4all_status: Partial` 与 `docs/capabilities.md` 的三布局描述 | 本项目自有 | unknown（社区描述，未核实） |
| `detect` 的 `#instrument=LabRAM`、`#acq. time`、`#laser`、`#spectro` 线索 | 同上，仅由合成样本验证 | 本项目自有 | unknown（社区描述，未核实） |
| `.l6s` 与 `.l6m` 共用 `LabSpec6` 容器；20 字节前缀、`u32 @0x0c` 标志位（`0x01` 压缩、`0x04` 字节重排） | SPECTROview 开发者文档与 `L6sReader` 结构事实（GPL-3.0-or-later，仅读事实，未复制代码） | 仅事实 | reported |
| XML 导出的 `LSX_Tree`/`LSX_Matrix`/`LSX_Row`、`ID` 值与轴/元数据树结构 | RosettaSciIO `JobinYvon` 读取器（GPL-3.0，仅读结构事实，未复制代码） | 仅事实 | reported |
| XML 中 `Objective`/`Grating`/`ND Filter`/`Laser (nm)`/`Spectro (nm)` 取第二个值 | 同上 | 仅事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/horiba_labspec.py` 生成；未提交厂商样本。
