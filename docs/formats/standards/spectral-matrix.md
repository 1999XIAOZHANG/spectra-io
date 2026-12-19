# Spectral Matrix Exports（宽光谱矩阵）

## 状态

- 插件：`spectra-io-spectral-matrix`
- 格式键：`spectral-matrix`
- 扩展名：`.csv`、`.txt`
- 读：`Wavelengths:` 块、带前导元数据的数值波长表头矩阵
- 写：不支持
- 验证：合成样本；真实文件未验证。

本插件提供通用的宽矩阵能力：每行一条完整光谱，波长轴由数值表头或
`Wavelengths:` 块声明。厂商专用插件（FOSS、Metrohm、VIAVI、Felix、
NeoSpectra、Unscrambler）优先级更高，会先于本插件认领各自的导出。

## 布局

```text
# bench export
Title: calibration set
Operator: lab
sample_id,protein,moisture,1100.0,1140.0,...
sample_001,12.0,8.0,0.15,0.22,...
```

或：

```text
Wavelengths:
1100.0,1104.0,...
p0,p1,...
0.12,0.15,...
```

分隔符按行检测：逗号、分号、制表符，否则按空白切分。

## 提取与映射

- `Dataset.x`：波长轴，按 `nm` 解释；降序轴会翻转。
- `Dataset.y`：`(n_points, n_series)`。
- `sample_id`：优先取 `id`、`sample`、`sample_id`、空表头等列。
- `targets`：表头之前的数值列；文本列保留在
  `spectral_matrix.row_metadata`。
- 前导 key/value 保存在 metadata 顶层，键名小写、空格转下划线。
- 溯源：`format_name="spectral-matrix"`。

## 已知缺口

- 只发出一个未分型的 sample 信号，不做 per-column absorbance/reflectance 推断。
- 数值表头后的非数值列不支持（光谱列必须位于行尾）。
- 目标缺失值没有厂商级规则，空单元按 NaN 处理。
- 不读取 `.xlsx`；Excel 由 `spectra-io-excel` 处理。
