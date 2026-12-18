# MFR-7 / MFRSR 太阳光度计文本导出

## 状态

- 插件：`spectra-io-mfr-sun-photometer`
- 格式键：`mfr-sun-photometer`
- 扩展名：`.out`、`.csv`
- 读：MFR-7 `.OUT` 固定通道文本
- 写：不支持
- 验证：合成样本；NetCDF 路径不在本包

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| MFR-7 `.OUT` text | 已实现 | 标题 / 站点行 + `Channel_<nm>` 表头 |
| ARM MFRSR NetCDF | 不在本包 | 依赖 HDF5/NetCDF 读取器 |
| 真实 `.OUT` 交叉验证 | 未完成 | 需要可再分发样本 |

## 布局

```text
MFR-7 Sun Photometer
Site: Mauna Loa
Latitude: 19.536
Longitude: -155.576
Altitude: 3397
Record Date Time AirMass Channel_415 Channel_500 Channel_614 ...
1 2026-01-01 12:00:00 1.0000 2245.000 2500.000 2842.000 ...
```

## 提取与映射

- `Dataset.x`：滤光片波长，`nm`，要求升序。
- `Dataset.y`：`(n_filters, n_records)`，每个观测一列。
- 元数据：`mfr.site`、`mfr.latitude`、`mfr.longitude`、`mfr.altitude`；
  逐行 `mfr.record_numbers`、`mfr.times`、`mfr.air_mass`；
  `mfr.channels_nm`、`mfr.variant="mfr-out-text"`。
- 缺失值 `-999` / `9999` 转为 NaN。
- 溯源：`format_name="mfr-sun-photometer"`。

## 已知缺口

- 不读取 ARM MFRSR / MFR NetCDF；需要 HDF5 功能。
- 不做大气校正或单位换算，保留原始 counts。
- 固定宽度解析对极端列宽布局只做 fallback，未用真实 `.OUT` 验证。
- 同一行的通道缺失无法从共享轴上移除，只记为 NaN。
- 仅合成样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `MFR-7 Sun Photometer` 标题、`Record` 表头、`Channel_<nm>` 列 | nirs4all-formats `docs/formats/sun-photometers.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| 站点 / 经纬度 / 高度与逐行 record/time/air mass 字段 | 同上 | 同上 | reported |
| `-999` 缺失语义 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/mfr_sun_photometer.py` 生成；未提交厂商文件。
