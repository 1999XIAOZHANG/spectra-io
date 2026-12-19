# EMSA/MAS MSA（ISO 22029）

## 状态

- 插件：`spectra-io-emsa-msa`
- 格式键：`emsa-msa`（入口点 `emsa_msa`；`catalogue.json` 用 `msa-iso22029`）
- 扩展名：`.msa`
- 读：`#KEY: value` 头 + `#SPECTRUM` 与 `#ENDOFDATA` 之间的数据区
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/emsa_msa.py` 的 `build_msa`，只生成 `DATATYPE: XY`）；`DATATYPE: Y` 分支由包内测试内联构造，`fixtures_gen` 无对应生成器；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix="")` |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.msa` |

`detect` 先看后缀：后缀非空且不等于 `.msa` 时返回 `False`；
随后把 head 按 UTF-8 解码并整体转大写，含子串 `#FORMAT` 即命中。
注意读取器本身**不要求** `#FORMAT` 记录：没有该键的文件仍可被显式读取，只是不会被内容检测选中。

## 布局

纯文本，无字节偏移。整文件按 UTF-8 解码（`errors="replace"`）后逐行处理，跳过空白行。

头部记录：

| 规则 | 说明 |
|---|---|
| 起始 | 行首为 `#` |
| 切分 | 去掉 `#` 与前后空格，按**第一个** `:` 分 key/value |
| 键名 | 转大写后比较，`metadata` 里写小写 |
| `SPECTRUM` / `ENDOFDATA` | 分别进入与离开数据区，本身不入 metadata |
| 其它键 | 存 `headers[key]`（后值覆盖前值），同时追加到重复键列表 |

数据区：

| 规则 | 说明 |
|---|---|
| 分隔 | `,`、`;`、`\t` 统一替换成空格后按空白切分 |
| 数值 | 逐个 token 转 float，遇到第一个非数值 token 立即停止（返回已收集的部分，不报错） |
| 两个及以上数值 | 第一个作 X，第二个作 Y，其余丢弃 |
| 只有一个数值 | X 取当前的累积行号（0、1、2…），该值作 Y |
| 空结果 | 一个数值都没有则抛 `FormatError`；数据区之外的非 `#` 行直接忽略 |

`#DATATYPE` 的处理：

- 值为 `Y`（大小写不敏感）时，X 一律重算为 `0..len(y)-1`，即使数据行里有 X 列也会被丢弃；
- 其它值（含缺省）不做特殊处理，`metadata["msa.datatype"]` 缺省写 `XY`。

其它派生字段：

- `x.unit` 取 `#XUNITS` 的原文（缺省为 `None`）。
- `metadata["msa.signal"]` 取 `#YLABEL` 原文，缺省 `signal`。
- 每个头部键写 `metadata["msa.<小写键>"]`；重复出现的键另写 `metadata["msa.<小写键>.all"]`（值为列表）。
- 若 `x[0] > x[-1]`，X 与 Y 一并反转并写 `metadata["x.reversed"] = True`。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 数据区第二列 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 数据区第一列 / 行号 | `Axis(unit=#XUNITS, label="x")` |
| `#TITLE`、`#YUNITS` 等头部键 | `metadata["msa.<key>"]` |
| `#YLABEL` | `metadata["msa.signal"]` |
| `#DATATYPE` | `metadata["msa.datatype"]` |
| 重复的头部键 | `metadata["msa.<key>.all"]` |

## 已知缺口

- ISO 22029 的 `#XPER`/`#YPER` 块压缩记录没有分支：压缩数据会被当作逐个数值读入。
- 多个 `#SPECTRUM`…`#ENDOFDATA` 段会被连成一条谱，没有多段拆分或块索引。
- `#NPOINTS` 不校验，声明值与实际行数不符时不报错。
- 数据行只取前两列，第三列及以后丢弃；遇到非数值 token 时静默截断，既不报错也不记 metadata。
- 头部只按第一个 `:` 切分，值里含冒号（如时间 `12:00`）时会被截断；`#BLOCK`、`#COMMENT` 等结构性记录只当普通键值存 metadata。
- 无写出支持；ISO 22029 正文未核对，未用真实 `.msa` 文件验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `#KEY: value` 头、`#SPECTRUM`/`#ENDOFDATA`、`XY` 与仅 Y 两种数据 | 插件 docstring 与 `catalogue.json` 的 `msa-iso22029` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/msa-iso22029.md`），标准号为 ISO 22029 | 上游 AGPL-3.0，仅取事实；ISO 正文未获取 | reported |
| `#XUNITS`/`#YLABEL`/`#DATATYPE` 的读取语义 | 仓库 `reader.py` 的既有实现 + 合成样本与包内测试；`docs/provenance.md` 无对应行 | 本项目自有 | unknown（社区描述，未核实） |
| 逗号/分号/制表符混用与“先遇非数值即停止” | 仓库 `reader.py` 的 `_numbers`，仅由合成样本确认 | 本项目自有 | unknown |

`docs/provenance.md` 没有 MSA 的登记行；`docs/capabilities.md` 与 CHANGELOG 只说明实现了 ISO 22029 的两种数据类型。
