# Agilent / Varian NMR（`fid` + `procpar` 目录）

Format key: `agilent-varian-nmr` · Plugin: `spectra-io-agilent-varian-nmr` · Status: **experimental（合成样本，未用真实仪器文件验证）**

## 目录结构

Agilent/Varian（原 Varian VNMR / VnmrJ）的一维实验是一个目录，常见后缀 `.fid`：

```
<name>.fid/
├── fid        原始时域数据：32 字节文件头 + 每块 28 字节块头 + 交错数据
└── procpar    ASCII 参数文件：每行 name value value ...
```

本插件只走目录契约（`supports_directories=True`、`supports_files=False`），
普通 `.fid` 文件不会被认领。

## 探测

1. 目录必须有 `fid` 与 `procpar`。
2. `procpar` 第一行有效参数名必须是 `sw`/`np`/`sfrq`/`tn`/`dn`/`tof`/`nt`/`d1`/
   `seqfil`/`solvent`/`temp` 之一，用来和 Bruker `acqus` 目录区分。
3. Bruker `acqus` + `fid` 目录没有 `procpar`，不会命中本插件。

## `fid` 二进制

`VDataFileHead`（32 字节，按平台字节序；读取时先试大端再试小端并做合理性检查）：

| 偏移 | 类型 | 字段 |
|---|---|---|
| 0 | i32 | nblocks |
| 4 | i32 | ntraces（本版要求 = 1） |
| 8 | i32 | np（每 trace 点数，含复数点） |
| 12 | i32 | ebytes（每元素字节数） |
| 16 | i32 | tbytes（每 trace 字节数） |
| 20 | i32 | bbytes（整块字节数） |
| 24 | i16 | vers_id |
| 26 | i16 | status（数据类型/字节序位域） |
| 28 | i32 | nbheaders |

块头固定 28 字节：`scale/status/index/mode` 四个 i16、`ctcount` i32、
`lpval/rpval/lvl/tlt` 四个 f32。数据紧跟 `nbheaders` 个块头之后，按 `bbytes`
步进到下一条块。

`status` 位（社区实现交叉印证，未用真实文件验证）：

| 位 | 值 | 含义 |
|---|---|---|
| `S_DATA` | 0x0008 | 数据块 |
| `S_32` | 0x0020 | 32 位整数 |
| `S_FLOAT` | 0x0080 | float32/float64（由 ebytes 决定） |
| `S_COMPLEX` | 0x0100 | 复数 |
| `S_16` | 0x0400 | 16 位整数 |
| `S_MOTOROLA` | 0x0800 | 数据大端（否则小端） |

没有匹配状态位时按 `ebytes` 回退：1→int8、2→int16、4→int32；8 字节非 float 拒绝。

## `procpar`

- 每行 `name value value ...`，第二个字段是当前值；引号会去掉。
- 读取 `sw`、`np`、`sfrq`、`dfrq`、`tn`、`dn`、`tof`、`nt`、`d1`、`seqfil`、
  `solvent`、`temp`，全部原样保存在 `procpar.*` metadata。
- `sw`（Hz）缺失或非正即 `FormatError`，不猜时间轴。

## Signal 语义

| Signal | role | name | 轴 | 单位 |
|---|---|---|---|---|
| `fid` | `fid`（`ROLE_FID`） | `fid` | `t_i = i / sw` | `s` |

- 只有一个 Signal，primary 就是它；`dataset.select(role="fid")`、`dataset.fid`
  与 `to_table()["role"]` 可用。
- 复数按实/虚交错存储，读取实部；总点数必须是偶数，否则报错。
- 轴严格升序。

## 已知缺口

- 只读一维（`ntraces == 1`）；多 trace / 2D 明确拒绝，不做展平猜测。
- 只读原始 FID；`datdir/data`、`phasefile` 等处理后谱未实现。
- 文件头字节序用“大端优先 + 合理性检查”判定；真实 x86 VnmrJ 文件需要回归确认。
- `status` 位值来自社区实现，未用厂商公开文档逐位确认。
- 没有真实仪器文件；所有结论仅由合成样本验证。
