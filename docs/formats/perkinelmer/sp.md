# PerkinElmer .sp

Format key: `perkinelmer-sp` · Plugin: `spectra-io-perkinelmer-sp` · Status: **experimental (synthetic samples only)**

## 状态

- 读：二进制（`PEPE`）与 ASCII（`PEDS`）两种变体；写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/perkinelmer_sp.py`）；未用真实 `.sp` 文件对照；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 两种变体

| 变体 | 判别 | 结构 |
|---|---|---|
| 二进制 | 前 4 字节 `PEPE` | 递归块树 |
| ASCII（PEDS） | 前 3 字节 `PE ` 且首部含 `PEDS` | 定宽文本 + `#GR`/`#DATA` 段 |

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

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 二进制变体 `PEPE` 魔数、40 字节描述、`u16 id + i32 len + payload` 块序列、顶层块 120/121 | `docs/provenance.md` 的 `PerkinElmer .sp` 行；`catalogue.json` 的 `reference_doc` 指向 nirs4all-formats `docs/formats/perkin-elmer.md`（本次未访问） | 上游 AGPL-3.0，仅作文档线索 | unknown |
| 成员块 35697–35714 与载荷类型码 `0x7515`/`0x7516`/`0x751A`–`0x751D`/`0x7523`/`0x752B`–`0x752E` | 同上；规格文档全文没有 URL、commit 或样本出处，未用真实 `.sp` 文件对照 | 未登记 | unknown |
| ASCII（PEDS）变体 `PE ` + `PEDS`、`#GR`/`#DATA` 段与轴重建 | 同上；只有合成样本（`fixtures_gen/perkinelmer_sp.py`） | 未登记 | unknown |

`docs/provenance.md` 已登记本格式的全部断言，置信度均为 `unknown`。按 `provenance.md` 规则 5，
插件标记 `experimental=True`，支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`。