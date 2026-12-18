# Ocean Optics / Ocean Insight ASCII 导出

## 状态

- 插件：`spectra-io-ocean-optics-text`
- 格式键：`ocean-optics-text`
- 扩展名：`.txt`、`.csv`、`.jaz`、`.jazirrad`、`.transmission`
- 读：SpectraSuite / OceanView / OOIBase32 / Jaz / CRAIC ASCII
- 写：不支持
- 验证：合成样本；`.ProcSpec` 与 `.spc` 不在本包

本包只覆盖 ASCII 文本；Ocean Optics 二进制（`.ProcSpec`、`.spc`）由批次 B 的
独立包负责，`.jdx` 交给 JCAMP-DX 插件。

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| SpectraSuite / OceanView text | 已实现 | `>>>>>Begin … Data<<<<<` 数值块 |
| OOIBase32 `*.Master.Transmission` | 已实现 | 无 banner 时按 `.transmission` 两列读取 |
| Jaz `.jaz` / `.JazIrrad` | 已实现 | `W/D/R/S/P` 五列 |
| CRAIC two-column text | 部分 | 需要 `CRAIC` banner 或特殊后缀 |
| Headerless two-column Ocean CSV | 部分 | 仅在 `.transmission` / `.jaz` / `.jazirrad` 下自动认领 |
| OceanView `.ProcSpec` ZIP | 不在本包 | 批次 B 独立包 |
| Ocean JCAMP `.jdx` | 不在本包 | JCAMP-DX 插件 |
| Ocean `.spc` | 不在本包 | Galactic SPC 插件 |

## 布局

### SpectraSuite / OceanView 两列

```text
SpectraSuite Data File
Date: 2026-01-01
Integration Time (usec): 100000
>>>>>Begin Processed Spectral Data<<<<<
400.00,0.12300000
410.00,0.14500000
>>>>>End Processed Spectral Data<<<<<
```

### Jaz 五列

```text
Jaz Data File
>>>>>Begin Spectral Data<<<<<
400.00	0.001000	1.000000	0.12300000	0.18450000
```

列顺序为波长、dark、reference、sample、processed。

## 提取与映射

- 两列：`Dataset.x` 波长（`nm`），`Dataset.y` 单信号；信号名由块标签推断
  （`processed`、`irradiance`、`absorbance`、`transmittance`、`reflectance`、
  `raw_counts`）。
- Jaz 五列：四条 `Signal`：
  - `processed`（主信号，块标签决定具体类型）
  - `sample`
  - `white_reference`（role `reference`）
  - `dark_reference`（role `reference`）
- 元数据：`ocean.variant`、`ocean.data_label`、`ocean.columns`、
  `ocean.signal_kind`、`ocean.jaz_columns`，以及前导 key/value（`ocean.<key>`）。
- 溯源：`format_name="ocean-optics-text"`。

## 已知缺口

- `.ProcSpec` ZIP 与 XML 签名校验不在本包。
- `.spc` / `.jdx` 通过兄弟插件读取。
- 无 banner 的 CRAIC 两列文本只有带 `CRAIC` 标记时才自动认领；否则请用通用
  CSV 读取器。
- 从文件名后缀推断测量类型的能力有限，主要依赖块标签。
- 仅合成样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `SpectraSuite Data File` / `OOIBase32` / `Jaz Data File` banner 与数据块标记 | nirs4all-formats `docs/formats/ocean-optics.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| Jaz `W/D/R/S/P` 列顺序与信号映射 | 同上 | 同上 | reported |
| 两列导出与 CRAIC / Master.Transmission 变体 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/ocean_optics_text.py` 生成；未提交厂商文件。
