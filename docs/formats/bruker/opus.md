# Bruker OPUS

Format key: `bruker-opus` · Plugin: `spectra-io-bruker-opus` · Status: **implemented (read)**

## 文件家族

| 扩展名 | 含义 |
|---|---|
| `.0` `.1` `.2` ... | 采集块，按采集顺序编号 |
| `.dpt` | OPUS 导出的数据点表（文本）——**尚未实现** |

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

## 坐标轴

**文件不存 X 轴**，用 `linspace(FXV, LXV, NPT)` 重建；单位取 `DXU`：
`WN`=cm⁻¹、`MI`=µm、`LGW`、`PNT`=点序号。波数常常是**递减**的（FXV > LXV）。

## 已知缺口

- `.dpt` 文本格式未实现（两个参考实现都不支持）。
- Compact 数据块（`pos5==4`）与 3D 数据系列块（`pos5==2`）未实现。
- 参数名 → 人类可读标签的字典属于客户端知识库，我们只收了常用的一小部分。