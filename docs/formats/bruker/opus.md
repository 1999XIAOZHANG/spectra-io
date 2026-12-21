# Bruker OPUS

Format key: `bruker-opus` · Plugin: `spectra-io-bruker-opus` · Status: **implemented (read)** · 验证：仅合成样本（L1）

## 文件家族

| 扩展名 | 含义 |
|---|---|
| `.0` `.1` `.2` ... | 采集块，按采集顺序编号 |
| `.dpt` | OPUS 导出的数据点表（文本）——由 `spectra-io-bruker-dpt` 读取 |

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `0A 0A FE FE`，偏移 0 |
| `detector` | 无 |
| 扩展名 | `.0`–`.9`，只作提示，不构成证据 |
| `priority` | `PRIORITY_FORMAT_MAGIC` = 10 |

数字后缀是采集序号，不是文件类型：任何编号导出都可能叫 `data.0`。核心的扩展名计分规则
（`spectra_io.probe.is_sequence_extension`）把纯数字后缀视为“序列位置”，不计入
`EXTENSION_SCORE`。因此本插件只靠 `magic` 认领文件：

- 非 OPUS 的 `data.0` 不会被认领，得到 `UnknownFormatError`，而不是“损坏的 OPUS 文件”；
- 真实 OPUS 文件即使名字没有数字后缀（如 `mystery.bin`），仍由 `magic` 识别。

## 容器结构

OPUS 文件**不是**顺序块流：块放在绝对偏移处，块之间可能有旧数据残留的空洞。
必须走目录表定位。

```
header (24 B)   magic 0A0AFEFE | version f64 | dir_start | max_blocks | num_blocks
directory       12 B / 条：type_int | size_words | start
blocks          参数块 + 裸 float32 数据块
```

## 常量表

| 字段 | 偏移 | 长度 | 类型 | 含义 |
|---|---|---|---|---|
| magic | 0 | 4 | bytes | `0A 0A FE FE` |
| version | 4 | 8 | f64 LE | 版本（浮点日期型） |
| dir_start | 12 | 4 | i32 LE | 目录表起始偏移 |
| max_blocks | 16 | 4 | i32 LE | 目录容量（条目数） |
| num_blocks | 20 | 4 | i32 LE | 实际块数 |

目录项（位于 `dir_start + 12*i`）：`type_int`（i32 LE 位域）、`size_words`（i32 LE，
字节数 = 4 × size_words）、`start`（i32 LE，绝对偏移，0 表示未使用）。

参数条目：`key[3]` ASCII + 1 字节保留 + `dtype`(i16) + `size`(i16，单位 16 位字) + 值。
`dtype`：0=int32、1=float64、2/3/4=字符串（首个 NUL 截断，latin-1）。`END` 结束块。

## 数据块

- 裸 float32 小端，无块内头。
- **元素个数取 data-status 块的 `NPT`**，不是 size_words（实测常多一个 `0.0` 尾值）。
- `y = CSF × raw[:NPT]`（CSF 是缩放因子）。
- 数据块与 data-status 块按类型位域配对（`pos0/pos1/pos3/pos4/pos5` 相同、`pos2` 不同）；
  同类型多份时用 `MNY`/`MXY` 数值校验。

## 多条 Signal 与角色

一个 OPUS 文件可以同时存样品谱、背景谱和干涉图。每个数据块输出为一条 `Signal`，
角色由块类型位域决定（不按文件顺序）：

| 块类型条件 | `role` | `name` |
|---|---|---|
| `pos3 == 2`（干涉图），`pos1 == 2`（参考光束） | `interferogram` | `background_interferogram` |
| `pos3 == 2`（干涉图） | `interferogram` | `sample_interferogram` |
| `pos1 == 2`（参考光束） | `background` | `background` |
| 其他数据块 | `sample` | `pos3` 的名称（`absorbance`、`transmittance`、`spectrum`…） |

- 主信号（`Dataset.primary`）按块类型排序选择，与块在文件中的先后无关：
  先 `pos3 == 4`（吸光度），再 `5`（透过率），再 `1`（原始谱），最后其余；
  同一档里 `pos1` 小者优先（样品 < 参考 < 比值）。
- `metadata["opus.blocks"]` 是完整块目录：每个块含 `type`、`kind`、`size`、`offset`、
  `beam`、`quantity`、六个位域 `pos0..pos5`；数据块另含 `signal`（Signal 下标）与 `role`。
- `metadata["opus.signals"]` 每个 Signal 一条：`index`、`role`、`name`、`kind`、
  `block_type`、`n_points`、`unit`、`reversed`。多块文件另写 `opus.signal_roles`。
- 每条 Signal 的 X 轴独立按自身的 `FXV`/`LXV`/`NPT` 重建，单位取该块的 `DXU`；
  因此干涉图可以是 `points` 轴，而样品谱是 `cm-1`。
- `NPT` 为 0 或数据块为空时不产生 Signal；若所有数据块都为空则报 `FormatError`。

## 坐标轴

**文件不存 X 轴**，用 `linspace(FXV, LXV, NPT)` 重建；单位取 `DXU`：
`WN`=cm⁻¹、`MI`=µm、`LGW`、`PNT`=点序号。波数常常是**递减**的（FXV > LXV）。

## 已知缺口

- `.dpt` 文本格式未实现（缺少权威规格）。
- Compact 数据块（`pos5 == 4`）未实现：读取时明确报 `FormatError`，不再按裸 float32
  静默解析成错误数值。`BlockType.is_data` 不再把这类块当普通数据块。
- 3D 数据系列块（`pos5 == 2`）未实现。
- 参数名 → 人类可读标签的字典属于客户端知识库，我们只收了常用的一小部分。
- 角色映射只保留 `sample`/`background`/`interferogram` 三种；更细的测量类型
  （phase、power、ATR…）仍可从 `opus.signals[*].kind` 与块位域读回。
- 多块只按块类型配对 status 与 data；同类块超过一份时仍以 `MNY`/`MXY` 校验，
  校验失败时取该类型的第一份，不按扫描序号推测。
