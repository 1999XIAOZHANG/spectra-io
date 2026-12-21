# Thermo Fisher GRAMS / Galactic SPC

Format key: `thermo-grams` · Plugin: `spectra-io-thermo-grams` · Status: **implemented (read + write)**

## 验证

- 读、写均只用合成样本验证；真实仪器/GRAMS 导出未交叉验证。

## 文件家族

| 扩展名 | 含义 |
|---|---|
| `.spc` | 单条光谱，GRAMS/AI 格式 |
| `.spn` | 多点 / 多光谱 GRAMS 文件 |

## 版本字节

| byte[1] | 格式 | 头大小 | 字节序 |
|---|---|---|---|
| `0x4B` | 新格式（GRAMS/32） | 512 B | 小端 |
| `0x4C` | 新格式大端 | 512 B | **全部多字节大端** |
| `0x4D` | 旧格式（Spectra Calc） | 256 B | 小端 |

注意：byte0 是 `ftflgs` 标志位，byte1 才是版本；**不存在**「浮点类型字节」，
浮点与否由 `fexp`（有符号，`0x80` = −128 表示 IEEE float32）决定。

## 新格式主头（512 字节）

| 偏移 | 类型 | 字段 |
|---|---|---|
| 0 | u8 | ftflgs（标志位） |
| 1 | u8 | fversn（`0x4B`/`0x4C`） |
| 2 | u8 | fexper（实验类型） |
| 3 | i8 | fexp（Y 指数，−128 = IEEE float32） |
| 4 | u32 | fnpts（点数；TXYXYS 时改为目录偏移） |
| 8 | f64 | ffirst |
| 16 | f64 | flast |
| 24 | u32 | fnsub（子文件数） |
| 28/29/30 | u8 | fxtype / fytype / fztype（单位码） |
| 31 | u8 | fpost（后处理） |
| 32 | u32 | fdate（位域打包日期） |
| 36 / 45 | 9s | fres / fsource |
| 54 | u16 | fpeakpt |
| 56 | 8×f32 | fspare |
| 88 | 130s | fcmnt（备注） |
| 218 | 30s | fcatxt（X/Y/Z 三个自定义轴标签） |
| 248 | u32 | flogoff（日志块偏移） |
| 252 | u32 | fmods（修改位） |
| 256/257 | u8 | fprocs / flevel |
| 258 | u16 | fsampin |
| 260 | f32 | ffactor |
| 264 | 48s | fmethod |
| 312 | f32 | fzinc（Z 增量） |
| 316 | u32 | fwplanes（W 平面数） |
| 320 | f32 | fwinc |
| 324 | u8 | fwtype |
| 325 | 187s | 保留 |

## 标志位

| 位 | 名称 | 含义 |
|---|---|---|
| 0 | TSPREC | Y 用 16 位定点 |
| 2 | TMULTI | 多子文件 |
| 4 | TRANDM | Z 任意 |
| 5 | TORDRD | Z 有序不均匀 |
| 6 | TALABS | 使用自定义轴标签 |
| 7 | TXYXYS | 每个子文件自带 X 数组 |
| 8 | TXVALS | 显式 X 数组 |

## 子头与目录

- 子头固定 32 字节，紧跟每个 Y 数据块之前（即使只有一个子文件也必须有）。
- 唯一目录是 `SSFSTC`：每条 12 字节（`ssfposn` u32、`ssfsize` u32、`ssftime` f32），
  条目数 = fnsub，位置 = fnpts（仅 TXYXYS 且 fnpts ≠ 0）。
- 日志块 `LOGSTC` 头 64 字节，文本在 `flogoff + logtxto`，首个 NUL 终止。

## 数值与坐标

- 定点 32 位：`y = int32 × 2^(exp−32)`；16 位（TSPREC）：`int16 × 2^(exp−16)`。
- 指数：多文件时以子头 `subexp` 为准（`subexp == 0` 是**真实指数**，不是「未填」）。
- 均匀 X：`ffirst + i×(flast−ffirst)/(fnpts−1)`，末点直接取 flast；
  `TXVALS` 时读文件里的 float32 数组；`TXYXYS` 时每个子文件自带 X。
- IR 波数轴常常递减，我们统一规范为升序并在 metadata 里记 `x.reversed`。
- Z：`TMULTI` 且均匀时 `Z(n) = subtime(0) + fzinc × n`；有序/随机时直接用 `subtime`。

## 写出

- 只写新格式 `0x4B`（小端、512 字节头 + 每子文件 32 字节子头），Y 一律
  IEEE float32（`fexp = −128`）：float32 输入无损，float64 输入会降到 float32 精度。
- 单谱与多谱都支持（多谱置 `TMULTI`）；多谱共用一个 X 轴，`Dataset.z`
  写入子头的 Z 字段，缺省用序号。
- X/Y 单位按已知单位表写成单位码；未知单位写 0（arbitrary）。
- `title`、`x.label` / `y.label`、`acq.method`、`acq.resolution`、`acq.source`
  与 ISO 格式的 `acq.datetime` 会写入对应头字段。
- 写出不支持：旧格式 `0x4D`、`TXVALS` / `TXYXYS` 显式 X 数组（非均匀 X 会按
  首末点线性重建）、日志块、W 平面、修改/审计历史块。

## 已知缺口

- 旧格式 0x4D 的 float32 Y 未被厂商文档化（我们按小端 float 宽容处理）。
- `TXYXYS` 的目录失效回退顺序扫描已实现，但未用真实文件验证。
- W 平面（4D）的 `fwplanes` 语义已知但未实现映射。
