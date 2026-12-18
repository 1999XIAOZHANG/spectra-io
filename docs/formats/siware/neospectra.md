# Si-Ware NeoSpectra CSV 导出

## 状态

- 插件：`spectra-io-siware-neospectra`
- 格式键：`siware-neospectra`
- 扩展名：`.csv`
- 读：axis-first CSV、OSSL 宽矩阵 CSV
- 写：不支持
- 验证：合成样本；OSSL 列名到 `sample_id` / targets 的映射已覆盖

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| Axis-first CSV export | 已实现 | 首列波长 + 一列或多列信号 |
| Wide OSSL CSV matrix | 已实现 | `id.layer_uuid_txt` → `sample_id` |
| First-row-wavelength `.xlsx` export | 不在本包 | 由 Excel 插件处理 |
| OSSL column-name descriptor | 拒绝 | 只有列名、没有光谱轴 |
| Native single-measurement Scanner export | 未覆盖 | 没有可分发样本 |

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
或 `id.layer_uuid_txt` 之一。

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

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 三种开放布局及 OSSL 列名 | nirs4all-formats `docs/formats/siware-neospectra.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| `id.layer_uuid_txt` 提升为 `sample_id` | 同上 | 同上 | reported |
| axis-first 与宽矩阵的分流 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/siware_neospectra.py` 生成；未提交厂商文件。
