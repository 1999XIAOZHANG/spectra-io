# ENVI hyperspectral cube

Format key: `envi-cube` · Plugin: `spectra-io-envi-cube` · Status: **experimental (synthetic samples only)**

## 文件家族

| 扩展名 | 含义 |
|---|---|
| `.dat` | ENVI 标准立方体载荷，几何与类型在同名 `.hdr` 中 |
| `.img` | 同上，ENVI 常用的另一种载荷名 |
| `.lan` | ERDAS Imagine 图像；同包实现，规格见 [erdas-lan.md](erdas-lan.md) |

`.hdr` 不是载荷扩展名，但它是必需的旁车文件。读取器依次尝试
`cube.hdr` 与 `cube.dat.hdr`（ENVI 两种常见命名）；都不存在时立即抛
`FormatError`，绝不按文件长度猜维度。

不在本 key 范围：AVIRIS `.spc` 波段中心文本、`.GIS` 地面真值栅格。它们由其他
条目承担，本 key 不读、不猜。

## 头部结构

头是纯文本：第一行 `ENVI`，之后是 `key = value`；`;` 开始的行是注释。
列表值用 `{a, b, c}`，可以跨行。

| 键 | 必需 | 含义 |
|---|---|---|
| `samples` | 是 | 每行像元数（列） |
| `lines` | 是 | 行数 |
| `bands` | 是 | 波段数 |
| `data type` | 是 | 存储类型码，见下表 |
| `interleave` | 否 | `bsq` / `bil` / `bip`，缺省为 `bsq` |
| `byte order` | 否 | `0` 小端（缺省），`1` 大端 |
| `header offset` | 否 | 载荷前跳过的字节数，缺省 0 |
| `data file` | 否 | 载荷文件名；存在且可达时优先使用 |
| `wavelength` | 否 | 每个波段的中心波长，数量必须等于 `bands` |
| `wavelength units` | 否 | 波长单位，原样写入 `Axis.unit` |

## 数据类型

| 码 | numpy | 说明 |
|---|---|---|
| 1 | `u1` | uint8 |
| 2 | `i2` | int16 |
| 3 | `i4` | int32 |
| 4 | `f4` | float32 |
| 5 | `f8` | float64 |
| 12 | `u2` | uint16 |

`byte order = 1` 时多字节类型按大端解释。未列出的码（例如复数 6/9）一律
`FormatError`，不做近似转换。

## 三种交错

设 `V[line, sample, band]` 是逻辑立方体：

| interleave | 磁盘顺序 | 读入后的 reshape |
|---|---|---|
| `bsq` | band → line → sample | `(bands, lines, samples)` → `(1, 2, 0)` |
| `bil` | line → band → sample | `(lines, bands, samples)` → `(0, 2, 1)` |
| `bip` | line → sample → band | `(lines, samples, bands)` |

同一合成立方体用三种交错写出后，读出的 `values` 必须逐元素相等；包内测试
`test_bsq_bil_bip_read_the_same_bytes` 就是这条对拍。

## 输出模型

立方体是**一条** 3 维 `Signal`：

```python
Signal(
    values=...,                      # (lines, samples, bands), float64
    dims=("row", "col", "x"),
    coords={
        "row": Axis(0..lines-1),
        "col": Axis(0..samples-1),
        "x": Axis(wavelength 或 band index),
    },
    axis_dim="x",
)
```

`dataset.signals` 长度为 1。绝不把每个像元拆成一条 record：145 × 145 × 220 的
LAN 若拆开就是 21025 条，`Dataset` 会不可用。

没有 `wavelength` 或数量与 `bands` 不一致时，`x` 退化为 `0..bands-1`，
`metadata["wavelength_source"] = "band_index"`。有波长时该键为 `"header"`。
若波长递减，读取器反转波段轴并置 `metadata["x.reversed"] = True`，保证
`dataset.x.is_increasing()`。

## 拒绝路径

| 情况 | 行为 |
|---|---|
| 缺 `.hdr` | `FormatError`，报出期望的头文件名并建议连同头文件导出 |
| `samples/lines/bands` 缺失或非正 | `FormatError` |
| 未知 `data type` / `interleave` / `byte order` | `FormatError` |
| 载荷短于 `header offset + 元素数 × 元素大小` | `FormatError` |
| `.lan` 缺 `HEAD74` | `FormatError`，建议导出为 ENVI/GeoTIFF |

## 嗅探与扩展名冲突

- `.lan` 由 `HEAD74` 魔数认领，内容优先于扩展名。
- `.dat` / `.img` 的载荷本身没有魔数，只能按扩展名认领；头文件不在
  `detector(head, suffix)` 的可达范围内，因此**不假装**做内容探测。
- `.dat` 与 `spectral-table`、`horiba-labspec` 扩展名重叠。读者优先级取
  `PRIORITY_VENDOR_DETECTOR`：文本 `.dat` 会被两个文本插件的 5000 分内容探测器
  拿走；只有两者都认不出的二进制 `.dat` 才落到本插件。包内测试同时覆盖两条路径。
- `.img` / `.lan` 当前没有其他插件声明。

## 已知缺口

- 无真实仪器样本；本实现只由合成 fixture 与公开头格式描述验证，插件标记
  `experimental=True`。
- 复数数据类型（6/9）未实现。
- 未处理 ENVI 的 `class names`、`map info`、`fwhm` 等纯元数据字段，只保留原始
  `envi.*` 键。
- 不读 `.spc` / `.GIS`；不把 LAN 的 `.spc` 波段中心自动接到 `x` 轴。
- 大立方体一次性读入内存；没有 memmap 或分块 API。

## 验收对照

| 验收点 | 对应测试 |
|---|---|
| E1 三种交错逐字节对拍 | `test_bsq_bil_bip_read_the_same_bytes` |
| E2 类型 1/2/3/4/5/12 + 双字节序 | `test_data_types_and_byte_orders` |
| E3 单条 3 维 Signal | `test_a_cube_is_one_three_dimensional_signal` |
| E4 不拆成 record | `test_lan_is_one_three_dimensional_signal`、E3 用例 |
| E5 缺 `.hdr` 报错 | `test_a_missing_header_names_the_expected_file` |
| E6 无波长退化为波段索引 | `test_without_wavelength_the_band_index_is_used` |
| E7 LAN 变体 | `test_lan_is_one_three_dimensional_signal` |
| E8 不与 envi-sli / table 歧义 | `test_dat_does_not_conflict_with_envi_sli_or_text_tables` |
| E9 `.spc` / `.GIS` 范围外 | 本文「文件家族」与「已知缺口」 |
