# Ocean Optics / Ocean Insight ASCII 导出

## 状态

- 插件：`spectra-io-ocean-optics-text`
- 格式键：`ocean-optics-text`
- 扩展名：`.txt`、`.csv`、`.jaz`、`.jazirrad`、`.transmission`
- 读：SpectraSuite / OceanView / OOIBase32 / Jaz / CRAIC ASCII
- 写：不支持
- 验证：`real-l2`。真实 SpectraSuite 导出已入库：
  `tests/corpus/public/samples/zenodo-4775897-paao/R01342.txt`（Ocean Optics USB4000，
  3648 点，291.48–1736.54 nm，CC-BY-4.0），关键字段由
  `tests/conformance/test_corpus_l2.py` 断言。

本包只覆盖 ASCII 文本；Ocean Optics 二进制的 `.ProcSpec` 由
`spectra-io-ocean-optics-procspec` 负责，`.jdx` 交给 JCAMP-DX 插件。
Ocean Optics 的 `.spc` 没有读取实现，不在本项目范围。

QE Pro / Maya / Apex 变体目前**没有**可再分发的真实文件：它们通过 OceanView 输出，
原生格式是 `.ProcSpec`，ASCII 导出只是同一套 banner 文本。变体缺口、候选渠道与
许可风险见 [docs/testing/sample-gap-matrix.md](../../testing/sample-gap-matrix.md)。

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
- `.jdx` 由 JCAMP-DX 插件读取；Ocean Optics `.spc` 无读取实现。
- 波长列必须严格递增：递减、重复或无序时直接抛 `FormatError`，不做重排。
- 无 banner 的 CRAIC 两列文本只有带 `CRAIC` 标记时才自动认领；否则请用通用
  CSV 读取器。
- 从文件名后缀推断测量类型的能力有限，主要依赖块标签。
- 真实文件只覆盖 SpectraSuite 两列（USB4000）。Jaz 五列、OOIBase32
  `Master.Transmission`、CRAIC、`.jazirrad` 仍只有合成样本；QE Pro / Maya / Apex
  变体没有真实文件。异常路径（截断、乱序轴、缺单位）也还没有真实样本。
