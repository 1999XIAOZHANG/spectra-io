# VIAVI MicroNIR `.sam`

## 状态

- 插件：`spectra-io-viavi-micronir-sam`
- 格式键：`viavi-micronir-sam`
- 扩展名：`.sam`
- 读：MicroNIR 采集软件保存的原生 `.sam` 容器
- 写：不支持
- 验证：**合成样本 / header 反向工程**；没有真实厂商文件，插件标记
  `experimental=True`，本文只记录合成样本与字节布局，不宣称真实样本确认

## 容器结构

文件是 .NET `BinaryWriter` 流：字符串是 7-bit 长度前缀 + UTF-8，整数与浮点均为
小端。头部字段顺序如下（偏移为相对文件起点，长度随字符串变化）：

| # | 字段 | 类型 | 说明 |
|---|---|---|---|
| 1 | 魔数 | 字符串 | 内容 `MNIR`（首字节 `0x04`） |
| 2 | 格式版本 | 字符串 | 合成样本为 `3.1.0.0` |
| 3 | 格式字段 | int32 | 含义未确认，原样保留 |
| 4 | 通道数 | int32 | 吸光度点数，常见 125 |
| 5 | 原始像素数 | int32 | 单光束点数，常见 128 |
| 6 | 保留字段 | int32 | 原样保留 |
| 7 | 仪器型号 | int32 | 如 1700 |
| 8 | 样本名 | 字符串 | 写入 `sample.id` |
| 9 | 样本标识 | 字符串 | 常为空 |
| 10 | 仪器序列号 | 字符串 | 写入 `instrument.serial` |
| 11 | 扫描次数 | float64 | |
| 12 | 首个波长 | float64 | nm |
| 13 | 末个波长 | float64 | nm |
| 14 | 采集时间 | int64 | .NET DateTime ticks（100 ns） |
| 15 | 积分时间 | float32 | ms |
| 16 | 操作者 | 字符串 | |
| 17 | 吸光度数组 | float64 × 通道数 | |
| 18 | 单光束数组 | float64 × 原始像素数 | |

首字节 `0x04` 之后是 ASCII `MNIR`，因此文件第 2 字节恰好是 `0x4D`，与 GRAMS SPC
旧格式的版本字节同值。本插件用 5 字节魔数 + `.sam` 后缀把它和 SPC 区分开；包内测试
覆盖了「`.sam` 不再被 GRAMS/SPC 抢走」以及「`.spc` 仍归 GRAMS」两条反例。

## 输出信号

| Signal | 点数 | role | 轴 |
|---|---|---|---|
| `absorbance` | 通道数（125） | `sample` | 波长，单位 `nm` |
| `raw_single_beam` | 原始像素数（128） | `raw` | 探测器像素索引，单位 `pixel` |

- 波长轴不是在文件里逐点存储的，只存首末波长，因此按
  `linspace(first, last, 通道数)` 线性插值；`metadata["viavi.wavelength_source"]`
  标记为 `interpolated_from_endpoints`。
- 单光束数组比波长通道多，只有前若干个通道映射到波长网格，所以它使用独立的像素索引轴，
  不与吸光度共用波长轴。
- `raw` 是插件内局部 role 常量（`Signal.role` 是开放字符串），
  `metadata["viavi.role_note"]` 说明了这一点。

## 元数据

`viavi.version`、`viavi.format_field`、`viavi.reserved_field`、`viavi.instrument_model`、
`viavi.channel_count`、`viavi.raw_pixel_count`、`viavi.scan_count`、
`viavi.integration_time_ms`、`viavi.wavelength_first_nm`、`viavi.wavelength_last_nm`、
`viavi.wavelength_source`、`viavi.role_note`、`viavi.confidence="reported"`、
`viavi.header_reverse_engineered=True`、`viavi.synthetic_only=True`，
以及 `sample.id`、`instrument.serial`、`viavi.operator`、`acquired_at`（ISO 8601 UTC）。

## 拒绝路径

- 魔数不是 `MNIR`、字符串长度前缀越界、通道数非正或明显不合理、数据段长度不足、
  首末波长非有限或非递增，一律抛 `FormatError`。
- 错误信息给出导出建议：从 MicroNIR Pro 导出 CSV，改用 `viavi-micronir-csv` 插件读取。
- 不做「可能是某种 .sam」的猜测；认不出就拒绝。

## 已知缺口

- 没有真实 `.sam` 文件，所有偏移与字段类型均为社区逆向结论，置信度 `reported`。
- 一个 `.sam` 只当作一次测量；同一文件多测量、批处理容器未覆盖。
- 样本标识字段（#9）含义未确认，暂不映射。
- 不做波长标定、暗电流/参考校正，也不从单光束重算吸光度。
- `.pri` 工程文件、MicroNIR Pro 数据库不在范围。
- 只支持小端；大写 `.SAM` 后缀可读，但内容假定与 `.sam` 相同。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `MNIR` 魔数、7-bit 字符串前缀、头部字段顺序与类型 | 社区对 MicroNIR `.sam` 容器的逆向记录与独立读取器（只取结构与字节布局，未复制代码） | 仅事实 | reported |
| 吸光度 125 点 + 单光束 128 点、波长由首末插值 | 同上 | 仅事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/viavi_micronir_sam.py` 按上述布局合成；
未提交厂商文件，也不声称真实样本验证。
