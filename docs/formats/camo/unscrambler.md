# The Unscrambler CSV 导出

## 状态

- 插件：`spectra-io-unscrambler`
- 格式键：`unscrambler`
- 扩展名：`.csv`
- 读：The Unscrambler 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；真实文件未验证。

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
  float32 列主序矩阵的独立容器读取器，不属于本插件的范围。
- 不支持 design / model 文件。
- 不做变量组 / 未标记信号列拆分。
- 缺失值哨兵与列主序矩阵语义未覆盖。
- 仅合成 CSV 样本验证。
