# PerkinElmer .sp

Format key: `perkinelmer-sp` · Plugin: `spectra-io-perkinelmer-sp` · Status: **experimental (synthetic samples only)**

## 状态

- 读：二进制（`PEPE`）与 ASCII（`PEDS`）两种变体；写：不支持（`writer=None`）
- 验证：仅合成样本，无真实文件验证；插件标记 `experimental=True`。

## 两种变体

| 变体 | 判别 | 结构 |
|---|---|---|
| 二进制 | 前 4 字节 `PEPE` | 递归块树 |
| ASCII（PEDS） | 前 3 字节 `PE ` 且前 200 字节含 `PEDS` | 定宽文本 + `#GR`/`#DATA` 段 |

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `PEPE`，偏移 0 |
| `detector` | 内容判别：`PEPE` 或（`PE ` 前缀且含 `PEDS`） |
| 扩展名 | `.sp`，只作提示 |
| `priority` | `PRIORITY_FORMAT_MAGIC` = 10 |

三字节 `PE ` 单独出现太常见（普通英文文本就会命中），所以它不再作为 magic。
ASCII 变体必须同时满足 `PE ` 前缀与 `PEDS` 标记：只有 `PE ` 开头的文本不会被内容探测认领。
如果这类文本同时用了 `.sp` 扩展名，仍会按扩展名路由到本插件并报
`FormatError: not a PerkinElmer .sp file`——这与其它厂商格式一致：扩展名负责路由，内容负责判别。

## 二进制容器

```
[0..4)   "PEPE"
[4..44)  40 字节定长描述（NUL 填充）
[44..)   块序列：u16 id(LE) + i32 len(LE) + payload[len]
```

顶层块：`120` = DataSet（容器）、`121` = History。容器块可递归进入。

## 成员块

| id | 名称 | id | 名称 |
|---|---|---|---|
| 35697 | DATA_TYPE | 35707 | FILE_TYPE |
| 35698 | ABSCISSA_RANGE（首/末 X） | 35708 | DATA（f64 数组） |
| 35699 | ORDINATE_RANGE（Y min/max） | 35709 | NAME |
| 35700 | INTERVAL（步长） | 35710 | CHECKSUM |
| 35701 | NUM_POINTS | 35711 | HISTORY_RECORD |
| 35702 | SAMPLING_METHOD | 35713 | ALIAS |
| 35703 | X_AXIS_LABEL | 35714 | EVENT_MARKERS |
| 35704 | Y_AXIS_LABEL | | |
| 35705 | X_AXIS_UNIT_TYPE | | |
| 35706 | Y_AXIS_UNIT_TYPE | | |

载荷前 2 字节是类型码：`0x7515` 枚举、`0x7516` 坐标数组、`0x751A` 无符号长、
`0x751B`/`0x751C` 双精度、`0x751D` 坐标对、`0x7523` 字符串、`0x752B`/`0x752C`/`0x752D`/`0x752E` 整型。

## 坐标轴

- 二进制：X = `first_x + interval × i`（步长为 0 时退化为 linspace）。
- 单位取自 `35703` 的字符串（`cm-1` / `nm` / `um`）。
- ASCII：X 直接来自 `#DATA` 第一列；`#GR` 段给出单位与点数。

## 已知缺口

- `0x7513`（35714 事件标记）与 `0x0079`（35711 历史）载荷未解码。
- 文件尾部的自由文本 footer 与类型化轴块可能不一致，以类型化块为准。
- 多数据集块文件未验证。
