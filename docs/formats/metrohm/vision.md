# Metrohm Vision / Vision Air CSV 导出

## 状态

- 插件：`spectra-io-metrohm-vision`
- 格式键：`metrohm-vision`
- 扩展名：`.csv`
- 读：Vision Air 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；真实文件未验证。

## 布局

```text
Metrohm Vision Air export
Title: calibration set
Instrument: XDS RapidLiquid
Sample,protein,moisture,fat,1100.0,1145.0,...
sample_001,12.0,9.0,3.0,0.12,0.18,...
```

检测要求出现 `Metrohm` 或 `Vision Air`，并且存在数值波长表头。

## 提取与映射

- `Dataset.x`：波长轴，`nm`。
- `Dataset.y`：`(n_points, n_series)`。
- `sample_id`：首列样本标识。
- targets：`protein`、`moisture`、`fat` 等数值属性列。
- 元数据：`metrohm.variant="vision-air-csv"`、`title`、`instrument`、
  `metrohm.row_metadata`。
- 溯源：`format_name="metrohm-vision"`。

## 已知缺口

- 不解析原生 Vision 项目数据库。
- 只有 CSV，不支持 `.xlsx`；Excel 由 Excel 插件处理。
- 未把标题、方法、产品、项目等厂商字段规范化成结构化字段。
- 目标缺失值规则未验证。
- 仅合成样本，没有真实 Vision Air 导出交叉验证。
