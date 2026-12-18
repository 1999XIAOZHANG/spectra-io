# Metrohm Vision / Vision Air CSV 导出

## 状态

- 插件：`spectra-io-metrohm-vision`
- 格式键：`metrohm-vision`
- 扩展名：`.csv`
- 读：Vision Air 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；原生项目数据库不在本包

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| Vision Air CSV matrix export | 已实现（scoped） | 可选标题前导 + 数值波长表头 |
| Native Vision project database | 未覆盖 | 闭源二进制库 |
| OMNIS NIR export | 未覆盖 | 规划中 |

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

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| Vision Air CSV 为一样本一行、数值波长为轴 | nirs4all-formats `docs/formats/metrohm-vision.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| 标题、样本标识、属性列的角色 | 同上 | 同上 | reported |
| 原生项目数据库与 OMNIS 不在范围内 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/metrohm_vision.py` 生成；未提交厂商文件。
