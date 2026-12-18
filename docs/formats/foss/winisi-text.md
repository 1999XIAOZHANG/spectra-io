# FOSS WinISI / ISIscan 文本导出

## 状态

- 插件：`spectra-io-foss-winisi-text`
- 格式键：`foss-winisi-text`
- 扩展名：`.txt`、`.csv`
- 读：`Wavelengths:` 文本块、宽 CSV 矩阵
- 写：不支持
- 验证：合成样本；本批次不解析原生 `.cal` / `.nir`

本包只覆盖 FOSS / WinISI / ISIscan 的**文本互换格式**。原生 `.cal`、`.nir`
二进制容器由批次 B 的独立插件负责，两者不共享扩展名检测：本插件要求文本里出现
`ISIscan`、`WinISI`、`NIRSystems` 或 `Spectra and Constituent Data File` 标记。

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| `Wavelengths:` text matrix export | 已实现 | 轴线 + `p0…pN` 光谱列 + 每行一条光谱 |
| Wide CSV export（元数据/目标 + 数值波长表头） | 已实现 | `ID` 提升为 `sample_id`，数值列成为 targets |
| 原生 `.cal` 校准 | 不在本包 | 批次 B 独立包 |
| 原生 `.nir` 光谱 | 不在本包 | 批次 B 独立包 |
| 原生 DS 系列 `.nir` | 不在本包 | 批次 B 独立包 |
| 旧 NSAS / Rapitec `.DA` | 不在本包 | 另设 NSAS 读取器 |
| `.eqa` | 未覆盖 | 没有可分发样本 |

## 布局

### `Wavelengths:` 块

```text
Spectra and Constituent Data File
ISIscan export
Instrument: NIRSystems 6500
Wavelengths:
1100.0,1104.0,...
p0,p1,...
sample_001,0.12,0.15,...
```

`Wavelengths:` 行之后是数值轴；下一行是 `p` 前缀光谱列头，列数必须与轴长一致；
之后每行一条光谱，允许首列是样本标识。

### 宽 CSV

```text
ISIscan export,"Spectra and Constituent Data File"
ID,protein,moisture,1100.0,1104.0,...
scan_001,12.3,9.1,0.12,0.15,...
```

数值表头必须严格递增、至少 10 列、首值 ≥ 100；数值列之前的列按内容分成
`sample_id`、数值 targets 和文本 metadata。

## 提取与映射

- `Dataset.x`：波长轴，单位 `nm`。
- `Dataset.y`：形状 `(n_points, n_series)`，每行一条光谱。
- 元数据：`foss.variant`、`sample_id`、`target.<name>`、`targets`、
  `foss.row_metadata` 以及前导 key/value。
- 溯源：`format_name="foss-winisi-text"`，producer 为
  `FOSS NIRSystems / ISIscan / WinISI`。

## 已知缺口

- 不解析原生 `.cal` / `.nir` / `.eqa`。
- `Wavelengths:` 块没有目标列，目标只在宽 CSV 变体中出现。
- 未做光谱信号类型（absorbance/reflectance）判定，列统一作为数值光谱。
- 真实 WinISI 文本导出的目标缺失值规则（0 视为缺失）未在本包实现；当前保留原始数值。
- 仅合成样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `Wavelengths:` 块与宽 CSV 两种文本布局 | nirs4all-formats `docs/formats/foss-winisi.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| 原生 `.cal` / `.nir` 头字段与 `ISIscan` / `NIRSystems` 标记 | nirs4all-formats 同上；仅用于区分文本与二进制 | 同上 | reported |
| `ID` 列提升为样本标识、数值属性列作为 targets | nirs4all-formats 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/foss_winisi_text.py` 生成；未提交厂商文件。
