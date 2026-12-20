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
`test_bsq_bil_bip_read_the_same_bytes` 覆盖这三种交错。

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

## 懒加载（1.6.0）

`read_dataset(path, lazy=True)` 不再读入整个立方体，而是按 interleave 建立只读
memmap，并用 `LazyArray` 暴露逻辑 `(line, sample, band)` 形状：

```python
dataset = read_dataset("cube.dat", lazy=True)
assert dataset.is_lazy
band = dataset.primary.band(7)          # 只转换一个波段
cube = dataset.load()                  # 显式固化，逐值等于 lazy=False
```

- BSQ/BIL 的 `transpose` 是零拷贝视图；`band(i)` 只对 `view[:, :, i]` 做
  float64 转换，峰值约一个 band（256×256 float32 → 512 KiB float64）。
- 波长递减时反转映射视图，不触发整块拷贝。
- 大端载荷（`byte order = 1`）不做映射，回退到整读并在
  `metadata["lazy.reason"]` 说明，避免静默误读。
- ERDAS LAN 在 1.6.0 仍是整读，`lazy=True` 时同样写 `lazy.reason`。
- 载荷短于头部声明时，`read_dataset` 阶段即抛 `FormatError`（映射前 `stat`
  校验），不会拖到元素访问才失败。

32 MiB 级别的基准见 [`tools/bench/baseline.json`](../../../tools/bench/baseline.json)：
`envi-cube-large` 的 lazy 读峰值 69 KiB、单 band 峰值 513 KiB。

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
- `.dat` **不写进** `FormatPlugin.extensions`：它与 `horiba-labspec`、
  `spectral-table` 共用，纯扩展名认领会按名字顺序抢走文本导出（两列 `.dat`
  原本由 Horiba 读取）。改为内容探测：头部含 NUL 或不是合法 UTF-8 才算二进制，
  于是二进制载荷走 5000 分探测器，文本 `.dat` 继续留给文本插件。
- `.img` 保留扩展名认领；与 `hamamatsu-img` 重叠，靠对方的 ITEX 内容探测器
  优先。`.lan` 同样保留扩展名，缺少魔数时由读取器明确报错。
- 代价：载荷全是可打印 ASCII 的 `uint8` 立方体（无 NUL、合法 UTF-8）会被文本
  插件认领。真实场景的 uint8 影像几乎必然出现 ≥0x80 字节，因此按二进制处理；
  遇到这种极端文件请用 `uint16` 重新导出。

## 已知缺口

- 无真实仪器样本；本实现只由合成 fixture 与公开头格式描述验证，插件标记
  `experimental=True`。
- 复数数据类型（6/9）未实现。
- 未处理 ENVI 的 `class names`、`map info`、`fwhm` 等纯元数据字段，只保留原始
  `envi.*` 键。
- 不读 `.spc` / `.GIS`；不把 LAN 的 `.spc` 波段中心自动接到 `x` 轴。
