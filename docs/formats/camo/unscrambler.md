# The Unscrambler CSV 导出

## 状态

- 插件：`spectra-io-unscrambler`
- 格式键：`unscrambler`
- 扩展名：`.csv`
- 读：The Unscrambler 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；原生 `.00D` 二进制不在本包

## nirs4all 行与变体

nirs4all 当前把 Unscrambler 的非设计数据描述为 Unicode 小端二进制
revision 35（`.00D`），并附带 MATLAB 导出说明。本批次是**文本/表格批次**，
因此只实现 CSV 导出：

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| The Unscrambler CSV export | 已实现（scoped） | 样本行 + 数值波长列 |
| 原生 `.00D` revision 35 | 未实现 | 二进制容器，需要单独批次 |
| MATLAB `VarLabels0` / `ObjLabels` 导出 | 不在本包 | 由 MATLAB 插件处理 |
| Design / model 文件 | 未覆盖 | 明确不支持 |

## 布局

```text
The Unscrambler export
Title: NIR calibration set
Sample,1100.0,1125.0,1150.0,...
sample_001,0.10,0.14,0.18,...
```

检测要求出现 `The Unscrambler`、`Unscrambler` 或 `CAMO`，并且存在数值波长表头。

## 提取与映射

- `Dataset.x`：波长轴，`nm`。
- `Dataset.y`：`(n_points, n_series)`。
- `sample_id`：`Sample` 列。
- 元数据：`unscrambler.variant="csv-export"`、`title`、数值 targets。
- 溯源：`format_name="unscrambler"`。

## 已知缺口

- **原生 `.00D` 二进制未实现**；这需要 768 字节头、十个块、UTF-16LE 标签与
  float32 列主序矩阵的独立容器读取器，不属于本批次文本范围。
- 不支持 design / model 文件。
- 不做变量组 / 未标记信号列拆分。
- 缺失值哨兵与列主序矩阵语义未覆盖。
- 仅合成 CSV 样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| Unscrambler 非设计数据为 revision 35 二进制 `.00D` | nirs4all-formats `docs/formats/unscrambler.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| 768 字节头、十个块、UTF-16LE、float32 列主序 | 同上 | 同上 | reported |
| CSV 导出可作为文本互换路径 | nirs4all-formats 旧版 catalogue `unscrambler` 条目（`.csv (export)`） | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/unscrambler.py` 生成；未提交厂商文件。
