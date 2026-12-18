# VIAVI MicroNIR CSV 导出

## 状态

- 插件：`spectra-io-viavi-micronir-csv`
- 格式键：`viavi-micronir-csv`
- 扩展名：`.csv`
- 读：MicroNIR Pro / OnSite 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；原生 `.sam` 与 `.pri` 不在本包

本批次只覆盖 VIAVI MicroNIR 的 CSV 文本导出。原生 `.sam` 样本文件和 `.pri`
项目文件是二进制容器，留待独立批次；`.xlsx` 导出可由 `spectra-io-excel` 读取。

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| MicroNIR CSV matrix export | 已实现 | 可选前导元数据 + 样本列 + 数值波长列 |
| MicroNIR `.xlsx` export | 不在本包 | 由 Excel 插件处理 |
| 原生 `.sam` sample file | 未覆盖 | `.NET` 二进制容器 |
| 原生 `.pri` project | 未覆盖 | 厂商私有项目格式 |

## 布局

```text
MicroNIR Pro CSV export
Instrument: MicroNIR 1700
Serial: MNIR-001
Sample,1100.0,1120.0,1140.0,...
drug_001,0.10,0.18,0.25,...
```

检测要求文本中出现 `MicroNIR`、`VIAVI` 或 `JDSU`，并且存在数值波长表头。

## 提取与映射

- `Dataset.x`：波长轴，`nm`。
- `Dataset.y`：`(n_points, n_series)`。
- `sample_id`：首列样本标识。
- 元数据：`viavi.variant="csv-matrix"`、前导 `instrument` / `serial`、
  数值属性 targets、文本列行级 metadata。
- 溯源：`format_name="viavi-micronir-csv"`。

## 已知缺口

- 不解析原生 `.sam`，因此没有 raw single-beam / 125 通道校准数组。
- 不解析 `.pri` 项目。
- `.xlsx` 不在本包；需要安装 `openpyxl` 后由 Excel 插件读取。
- 不做 VIAVI 的 per-channel 轴插值（只适用于原生 `.sam`）。
- 仅合成样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| CSV 为一样本一行、数值波长为轴、首列样本标识 | nirs4all-formats `docs/formats/viavi-micronir.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| `.sam` / `.pri` 为二进制、本批次不覆盖 | 同上 | 同上 | reported |
| `.xlsx` 由 Excel 读取器处理 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/viavi_micronir_csv.py` 生成；未提交厂商文件。
