# JEOL Delta JDF（`.jdf`，1D 时域 FID）

## 状态

- 插件：`spectra-io-jeol-jdf`
- 格式键：`jeol-jdf`
- 扩展名：`.jdf`
- 魔数：偏移 0 的 8 字节 ASCII `JEOL.NMR`
- 读：JEOL Delta 的 **1D 时域 FID**（`dataFormat=One_D`、x 单位 `Second`）
- 写：不支持
- 验证：合成样本 + 包内测试；真实文件只做本地抽查，插件标记 `experimental=True`

第一版只接受「1D + 时域 + 单采集维」；频域（`Ppm`）谱、2D、TPPI/Envelope 轴和不认识的
版本都明确拒绝，不做半读。

## 文件结构

文件 = 1360 字节定长头 + 参数表 + 数据段。**头永远是 big-endian**；偏移 8 的 endian
字节只决定参数表与数据段的字节序（0 = big，1 = little）。真实文件里的参数表与数据段
通常是 little-endian。

```
0x0000  1360  定长头
0x0550  ...   参数表（16 字节表头 + N × 64 字节条目）
...     ...   数据段（float32/float64，按 endian 字节）
```

### 头字段

| 偏移 | 长度 | 类型 | 含义 |
|---|---|---|---|
| 0x0000 | 8 | char[8] | 文件标识 `JEOL.NMR` |
| 0x0008 | 1 | uint8 | 端序：0 big、1 little（作用于参数表与数据段） |
| 0x0009 | 1 | uint8 | 主版本 |
| 0x000A | 2 | uint16 | 次版本 |
| 0x000C | 1 | uint8 | 采集维数 |
| 0x000D | 1 | uint8 | 维存在位图（本读取器不使用） |
| 0x000E | 1 | uint8 | 高 2 位：0=64 位浮点、1=32 位浮点；低 6 位：1=One_D、2=Two_D、12=Small_Two_D |
| 0x000F | 1 | int8 | 仪器代码（不解释） |
| 0x0010 | 8 | uint8[8] | 保留/翻译表（不解释） |
| 0x0018 | 8 | uint8[8] | 每维轴类型：0 None、1 Real、2 TPPI、3 Complex、4 Real_Complex、5 Envelope |
| 0x0020 | 16 | 8 × 2 字节 | 每维单位：高半字节前缀、低半字节 power（恒见 1）、第 2 字节为有符号基本单位码 |
| 0x0030 | 124 | char[124] | 标题 |
| 0x00AC | 4 | uint8[4] | 轴取值方式（每字节两个半字节；本读取器不使用） |
| 0x00B0 | 32 | uint32[8] | 每维点数 |
| 0x00D0 | 32 | uint32[8] | 每维已用起点 |
| 0x00F0 | 32 | uint32[8] | 每维已用终点 |
| 0x0110 | 64 | float64[8] | 每维轴起点 |
| 0x0150 | 64 | float64[8] | 每维轴终点 |
| 0x0190 | 4 | 4 × uint8 | 创建日期（位压缩） |
| 0x0194 | 4 | 4 × uint8 | 修订日期（同编码） |
| 0x0198 | 16 | char[16] | 节点名 |
| 0x01A8 | 128 | char[128] | 站点 |
| 0x0228 | 128 | char[128] | 作者 |
| 0x02A8 | 128 | char[128] | 注释 |
| 0x0328 | 256 | 8 × char[32] | 每维轴标题 |
| 0x0428 | 64 | float64[8] | 每维基频（MHz） |
| 0x0468 | 64 | float64[8] | 每维零点 |
| 0x04A8 | 8 | uint8[8] | 每维 reversed 标志 |
| 0x04B0 | 4 | — | 3 字节跳过 + 1 字节标注标志 |
| 0x04B4 | 4 | uint32 | historyUsed |
| 0x04B8 | 4 | uint32 | historyLength |
| 0x04BC | 4 | uint32 | 参数表起点 |
| 0x04C0 | 4 | uint32 | 参数表长度 |
| 0x04C4 | 32 | uint32[8] | 每维列表起点 |
| 0x04E4 | 32 | uint32[8] | 每维列表长度 |
| 0x0504 | 4 | uint32 | 数据段起点 |
| 0x0508 | 8 | uint64 | 数据段长度 |
| 0x0510 | 8 | uint64 | contextStart |
| 0x0518 | 4 | uint32 | contextLength |
| 0x051C | 8 | uint64 | annoteStart |
| 0x0524 | 4 | uint32 | annoteLength |
| 0x0528 | 8 | uint64 | totalSize |
| 0x0530 | 8 | uint8[8] | unitLocation |
| 0x0538 | 24 | 2 × (int16 + int16[5]) | compoundUnit |
| 0x0550 | — | — | 参数表起点 |

创建/修订日期：`年 = 1990 + (b0 >> 1)`、`月 = ((b0 & 1) << 3) | (b1 >> 5)`、
`日 = b2 & 31`。

### 参数表

表头 16 字节：`entrySize, lowIndex, highIndex, totalSize`（均为文件字节序的 uint32）。
已观察文件的 `entrySize` 恒为 64，读取器只接受 64。

每个条目 64 字节：

| 相对偏移 | 长度 | 类型 | 含义 |
|---|---|---|---|
| +0 | 4 | — | 跳过 |
| +4 | 2 | int16 | scaler（未解释） |
| +6 | 10 | 5 × 2 字节 | 单位描述（前缀/power + 基本单位码） |
| +16 | 16 | — | 值 |
| +32 | 4 | int32 | 值类型：0 String、1 Integer、2 Float、3 Complex、4 Infinity |
| +36 | 28 | char[28] | 参数名，空格填充 |

- String：char[16]，空格与 NUL 去掉。
- Integer / Infinity：int32。
- Float：float64。
- Complex：两个 float64。
- 参数名在真实文件里大小写混用（`X_SWEEP` 但 `solvent`），读取器按小写查表。

本读取器使用的参数：

| 键 | 类型 | 含义 |
|---|---|---|
| `X_DOMAIN` | String | 核种（`1H`、`13C`、`Proton` 等） |
| `X_SWEEP` | Float, Hz | 谱宽，时域步长 = `1 / X_SWEEP` |
| `X_SWEEP_CLIPPED` | Float, Hz | 裁剪后谱宽（只记录） |
| `X_ACQ_TIME` | Float, s | 采样时间，真实文件满足 `点数 / X_SWEEP` |
| `X_FREQ` | Float, Hz | 观测频率 |
| `X_OFFSET` | Float, ppm | 谱窗中心 |
| `X_POINTS` | Integer | 零填充后点数（只记录） |
| `X_RESOLUTION` | Float, Hz | 数字分辨率（只记录） |
| `SCANS` | Integer | 扫描数 |
| `FILTER_FACTOR` | Integer | 数字滤波群延迟点数（只记录，不移除） |
| `sample_id` / `solvent` / `experiment` / `probe_id` | String 或数值 | 样品、溶剂、脉冲序列、探头 |
| `temp_get` | Float | 温度，单位见单位描述（通常 Celsius） |
| `field_strength` | Float, Tesla | 场强 |
| `relaxation_delay` | Float, s | 弛豫延迟 |
| `x90` | Float, s | 90° 脉宽（文件常用 Micro Second） |
| `decimation_rate` | Float | 抽取率（只记录） |

单位前缀只解释 `None/Milli/…/Zepto`；基本单位码表见
`packages/formats/jeol/jdf/src/spectra_io_jeol_jdf/constants.py` 的 `BASE_UNITS`。

### 数据段

- 从 `dataStart` 开始，按文件字节序读取 float32 或 float64。
- `Real`：1 段，`dataPoints[0]` 个点。
- `Complex` / `Real_Complex`：2 段，先实部后虚部，各 `dataPoints[0]` 个点。
- 1D FID 的轴：`t[i] = i / X_SWEEP`，单位 `s`，升序。
- `TPPI`、`Envelope`、`None`：参考实现对 1D 的段数说法不一致，明确拒绝。
- `reversed` 标志只记录，不重排数据（未核实其语义）。

## 版本矩阵

| 情况 | 行为 | 说明 |
|---|---|---|
| JDF 1.x、One_D、Real/Complex/Real_Complex、单位 Second | **读** | 本地真实文件为 1.2 |
| 主版本 ≠ 1 | `FormatError` | 只实现已核实的 1.x 布局 |
| `Two_D` / `Small_Two_D` / 其他多维 | `FormatError` | 报出格式名与维数 |
| 单位 `Ppm`（已处理的频域谱） | `FormatError` | 建议从 Delta 导出 JCAMP-DX/CSV |
| `TPPI` / `Envelope` / `None` 轴 | `FormatError` | 不猜段数 |
| 32 位/64 位浮点 | 都读 | 其他类型拒绝 |
| `entrySize ≠ 64` | `FormatError` | 参数表布局未核实 |

## 数据映射

- `dims=("x",)`，`x=时间 s`，`label="time"`。
- 实部 → 一条 `role="fid"`、`name="fid"` 的 Signal，为主 Signal。
- 虚部（如果有）→ 第二条 `role="unknown"`、`name="fid imaginary"` 的 Signal，
  与实部共用时间轴；不把复数塞进 `values`，与现有 NMR 插件惯例一致。
- 元数据（`jeol.` 前缀）：`version`、`endian`、`data_type`、`data_format`、
  `axis_type`、`data_units`、`points`、`data_sections`、`complex`、`dwell_time_s`、
  `x_sweep_hz`、`data_axis_start`、`data_axis_stop`、`reversed`、`axis_titles`、
  `base_frequency_mhz`、`nucleus`、`sample_id`、`solvent`、`experiment`、`scans`、
  `digital_filter_factor`、`x_freq_hz`、`x_offset_ppm`、`x_acq_time_s`、
  `x_sweep_clipped_hz`、`x_resolution_hz`、`field_strength_t`、`temperature_c`、
  `temperature_k`、`relaxation_delay_s`、`pulse_width_90_s`、`decimation_rate`、
  `probe_id`、`title`、`site`、`author`、`comment`、`creation_date`、`parameters`
  （全部参数的原名与值）。
- `metadata["x.unit"]="s"`。
- 溯源：`format_name="jeol-jdf"`、`producer="JEOL Delta"`、
  `spec_revision="JDF <主>.<次>"`。

## 拒绝路径

| 情况 | 结果 |
|---|---|
| 文件短于 1360 字节 | `FormatError`，说明截断 |
| 前 8 字节不是 `JEOL.NMR` | `FormatError`，说明不是 JEOL `.jdf` |
| endian 字节不是 0/1 | `FormatError` |
| 主版本 ≠ 1 | `FormatError`，说明只实现 1.x |
| 2D / 多维 | `FormatError`，报出格式名与维数 |
| 单位 `Ppm` | `FormatError`，建议导出 JCAMP-DX/CSV |
| 未核实轴类型 | `FormatError`，报出 `dataAxisType` |
| 参数表越界 / `entrySize ≠ 64` | `FormatError` |
| 缺 `X_SWEEP` 或不为正 | `FormatError`，无法重建时间轴 |
| 数据段越界 | `FormatError`，报出所需字节数与文件长度 |

## 已知缺口

- 不读已处理的 1D 频域谱（`Ppm`）：其轴需要 `dataOffsetStart/Stop` 裁剪与方向规则，
  只用一份参考实现的描述、没有我们自己的对拍，因此拒绝而不是猜。
- 不读 2D / pseudo-2D；`Two_D` 的 32×32 与 `Small_Two_D` 的 4×4 分块未实现。
- 不处理 TPPI/Envelope 轴。
- 不做数字滤波移除、零填充、FFT、相位或基线校正；只返回文件里存的原始 FID，
  `FILTER_FACTOR` 作为元数据保留。
- `reversed`、`zeroPoint`、`translate`、`compoundUnit` 只保留原始事实，不解释。
- 真实样本不入库，L2 对拍（点数/谱宽/首点）仍需本地文件。

## 来源与许可

| 事实 | 来源 | 版本/commit | 许可 | 置信度 |
|---|---|---|---|---|
| 8 字节标识 `JEOL.NMR`、1360 字节头、段偏移、参数表 64 字节条目、值类型 | `jeolconverter` npm 包 | 1.0.4（2026-12-19 读取） | MIT | 已核实 |
| 头始终 big-endian、参数/数据段按 endian 字节切换 | `jeolconverter` + `opennmr` | 1.0.4 / 0.14.0 | MIT | 已核实 |
| 1D 数据段数、`Second` 单位、`t = i / X_SWEEP`、`X_ACQ_TIME = 点数 / X_SWEEP` | `opennmr` 的 JEOL reader | 0.14.0（2026-12-11 上传） | MIT | 已核实 |
| 核种/溶剂/温度/场强/脉冲序列/扫描数等字段语义 | `nmr-parser` 的 JEOL 映射 | `72c926a`（v3.0.3） | MIT | 已核实 |
| 频域 `Ppm` 轴与点数裁剪规则 | `nmr-parser` | `72c926a`（v3.0.3） | MIT | 已报告，未实现 |
| 2D 32×32 / 4×4 分块 | `opennmr` | 0.14.0 | MIT | 已报告，未实现 |
| 真实文件布局抽查 | `jeol-data-test` 的 4 个 `.jdf` | 1.0.0 | MIT（样本仅本地） | 已核实 |

三份参考实现都是 **MIT**，走 A 轨道：只取偏移、枚举、单位与字段语义，保留
attribution；本项目的代码、命名、注释与函数结构均为独立编写，没有复制源码。
`jeolconverter` 的原仓库 `cheminfo/jeolconverter` 在 2026-12-19 已 404，npm 发布包内
仍带 `LICENSE`（MIT，2020 cheminfo）。仓库内没有 GPL/AGPL 代码或依赖。

事实表同时写在
[`constants.py`](../../../packages/formats/jeol/jdf/src/spectra_io_jeol_jdf/constants.py)
的 `SOURCES` / `FACTS`，逐条带来源键、类型与置信度。

合成样本由 `tools/fixtures-gen/src/fixtures_gen/jeol_jdf.py` 生成；未提交厂商文件。
