# Si-Ware NeoSpectra CSV 导出

## 状态

- 插件：`spectra-io-siware-neospectra`
- 格式键：`siware-neospectra`
- 扩展名：`.csv`
- 读：axis-first CSV、OSSL 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；真实文件未验证。

## 布局

### 宽 OSSL 矩阵

```text
# Open Soil Spectral Library slice
id.layer_uuid_txt,oc_usda.calc_wt,1100.0,1120.0,...
uuid-0001,5.000,0.15,0.20,...
```

### Axis-first

```text
# Si-Ware NeoSpectra export
Axis: wavelength (nm)
Wavelength_nm,absorbance
1100.0,0.15
```

检测要求出现 `NeoSpectra`、`Si-Ware`、`Siware`、`Open Soil Spectral Library`
或 `id.layer_uuid_txt` 之一。含 `Si-Ware API`、`Spectro Inc` 或 `NeoSpectra API`
标记的 CSV 属于 `spectra-io-siware-api`（API 伴随流），本插件主动让出，避免两个
内容探测器同分导致 `AmbiguousFormatError`。

## 提取与映射

- `Dataset.x`：波长轴，`nm`。
- `Dataset.y`：axis-first 为单/多列；宽矩阵为 `(n_points, n_series)`。
- `sample_id`：`id.layer_uuid_txt` 或 axis-first 注释中的样本信息。
- targets：宽矩阵中数值型土壤/站点属性，例如 `oc_usda.calc_wt`。
- 元数据：`siware.variant`、`siware.columns`、前导注释和文本行级 metadata。
- 溯源：`format_name="siware-neospectra"`。

## 已知缺口

- 不读取 `.xlsx`；由 Excel 插件负责。
- 没有原生单次测量 Scanner 导出样本，无法验证其容器。
- 土壤化学目标名原样保留，不做规范化或单位统一。
- 只支持一个主信号；不把 replicate 分组成额外维度。
- 仅合成样本验证，未接入 OSSL 真实切片。
