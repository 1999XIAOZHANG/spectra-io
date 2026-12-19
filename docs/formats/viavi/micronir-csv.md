# VIAVI MicroNIR CSV 导出

## 状态

- 插件：`spectra-io-viavi-micronir-csv`
- 格式键：`viavi-micronir-csv`
- 扩展名：`.csv`
- 读：MicroNIR Pro / OnSite 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；真实文件未验证。

本插件只覆盖 VIAVI MicroNIR 的 CSV 文本导出。原生 `.sam` 样本文件和 `.pri`
项目文件是二进制容器，由独立插件处理；`.xlsx` 导出可由 `spectra-io-excel` 读取。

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
