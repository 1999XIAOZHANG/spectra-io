# PANalytical XRDML（`.xrdml`）

## 状态

- 插件：`spectra-io-xrdml`
- 格式键：`xrdml`
- 扩展名：`.xrdml`
- 读：PANalytical（Malvern PANalytical）XRDML XML 文档
- 写：不支持
- 验证：仅合成样本；真实 `.xrdml` 尚未交叉验证，插件标记 `experimental=True`

## 布局

- 文档是 UTF-8 XML，根元素 `xrdMeasurements`，命名空间形如
  `http://www.xrdml.com/XRDMeasurement/1.4|1.5|1.6`。
- 一个或多个 `xrdMeasurement`；每个测量下可有一个或多个 `scan`。
- 每个 `scan` 的 `dataPoints` 提供：
  - `positions`：`@axis`（如 `2Theta`）、`@unit`（如 `deg`），子元素为
    `startPosition`/`endPosition` 或一组 `position`；
  - `intensities`：空白分隔的强度列表，`@unit` 常为 `counts`。
- `scan` 的 `@mode`、`@appendNumber`、`@scanAxis`，以及 `scanTimePerStep`、
  `header/stepSize` 等记录进 metadata。
- `usedWavelength` 下的 `kAlpha1`/`kAlpha2`/`kBeta` 记录进 metadata，单位保持
  Ångström 原文。

## 多扫描

一个 `scan` 就是一条 Signal，**不**强行合并到共享轴：

- 单扫描文档 → 1 条 Signal，`name=None`；
- 多扫描文档 → 多条 Signal，`name="scan 1"`、`name="scan 2"`…，各自带自己的轴；
- 轴只由该扫描的 positions 决定；降序时反排为升序，并在
  `metadata["x.reordered"]` 与 `xrdml.reordered_scans` 标注。

## 提取与映射

- `Dataset.x`：扫描轴；标签取 `positions@axis`，默认 `2Theta`，单位取
  `positions@unit`，默认 `deg`。
- `Dataset.y`：强度列，`metadata["y.unit"]="counts"`。
- 元数据：`sample.id`、`xrdml.namespace`、`xrdml.scans`、
  `xrdml.wavelengths_angstrom`、`xrdml.scan_records`（逐扫描的 mode、
  appendNumber、scanAxis、stepSize、scanTimePerStep、轴标签与单位）。
- 位置来源优先级：`positions` 起止值 → `positions` 显式列表 → `header` 的起止值。
- 溯源：`format_name="xrdml"`，`spec_revision` 为文档命名空间。

## 已知缺口

- 只处理一维扫描；`positions` 中多个轴（2D/面扫描）只取第一个。
- 不解析 `countTimePerStep` 的累加语义，只保留原文。
- 命名空间任意版本都可读，但不做 schema 校验。
- 不做峰识别、定量相分析或 Rietveld 精修。
- 真实文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `xrdMeasurements`/`xrdMeasurement`/`scan`/`dataPoints`/`positions`/`intensities` 结构 | PANalytical XRDML 公开 XML（自描述文档 + 社区说明，只取结构事实） | 仅事实 | reported |
| `usedWavelength` 的 `kAlpha1`/`kAlpha2`/`kBeta` 字段名 | 同上 | 仅事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/xrdml.py` 生成；未提交厂商文件。
