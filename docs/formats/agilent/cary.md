# Varian / Agilent Cary `.DSW` / `.BSW`

Format key: `agilent-cary` · Plugin: `spectra-io-agilent-cary` · Status: **experimental (synthetic samples only)**

Cary WinUV 把 UV-Vis 波长扫描存成二进制：一个 Pascal 字符串魔数、一个旧的
全局头，随后是若干「256 字节文本元数据 + float32 波长/吸光度对」的谱块。
`.DSW` 通常是单谱，`.BSW` 是批谱。

## 字节结构

```
offset 0x00   0x11 + "Varian UV-VIS-NIR"        Pascal 字符串魔数
offset 0x5D   float32 LE                        旧全局头：终止波长
offset 0x61   float32 LE                        旧全局头：起始波长
offset 0x6D   int32   LE                        旧全局头：点数
...           256 B ASCII                       每个谱块前的元数据
...           n × 8 B                            float32 (wavelength, absorbance)
```

全局头只作为元数据参考，不用于定位谱块；真实文件的点数与扫描方向以谱块为准。

## 谱块定位

文件没有目录表，谱块靠内容定位：

1. 依次尝试 8 个字节对齐；
2. 把字节流当作 little-endian float32 对 `(wavelength, absorbance)`；
3. 保留波长在 190–1100 nm、吸光度在 -10–1000、相邻步长 0.001–30 nm 且
   单调的连续游程；
4. 游程至少 30 点才算一个谱块；
5. 已认领的字节区间跳过，避免同一段数据被重复识别。

这同时支持：

- 算术固定步长（`-1.0`、`-0.5`、`+1.0 nm`）；
- WinUV 3.00+ 的单色器编码器波长（例如 `799.998, 799.026, ...`）；
- 递减与递增扫描；
- 0.05–25 nm 的采样间隔。

## 元数据块

每个谱块前 256 字节是 ASCII，NUL/换行分隔的 `Key: Value` 记录。读取器保留：

| 键（示例） | 含义 |
|---|---|
| `Sample Title` | 谱标题，用作 `Signal.name` |
| `Instrument` | 仪器型号 |
| `Scan Software Version` | WinUV 版本 |
| `Start (nm)` / `Stop (nm)` | 扫描范围 |
| `UV-Vis Data Interval (nm)` | 数据间隔 |
| `Collection Time` / `Baseline Correction` | 采集与基线信息 |

未匹配 `Key: Value` 的首个可打印串作为标题回退；再不行用 `Spectrum_N`。

## 输出模型

每个谱块一条 1 维 `Signal`：

```python
Signal(
    values=absorbance,  # float64
    dims=("x",),
    coords={"x": Axis(wavelength, unit="nm", label="wavelength")},
    role="sample",
    name="Sample Title",
)
```

`.DSW` → 1 条 Signal；`.BSW` → N 条 Signal。批谱中各谱的波长轴可能不同，
因此**不**合并成共享 `x` 的多列矩阵。

递减扫描会反转为升序，并记录
`metadata["cary.spectrum.<i>.reversed"] = True`；这样 `dataset.x.is_increasing()`
恒成立。

数据集级元数据：

| 键 | 含义 |
|---|---|
| `cary.file_type` | `DSW` / `BSW` / `CARY` |
| `cary.spectrum_count` | Signal 数 |
| `cary.spectrum.<i>.title` | 第 i 条谱标题 |
| `cary.spectrum.<i>.offset` | 谱块字节偏移 |
| `cary.spectrum.<i>.points` | 点数 |
| `cary.spectrum.<i>.<Key>` | 元数据块中的键值 |
| `cary.data_interval` | 第一条谱的波长步长中位数 |
| `cary.global_*` | 旧全局头的可选字段 |
| `x.unit` / `y.unit` | `nm` / `absorbance` |

## 拒绝路径

| 情况 | 行为 |
|---|---|
| 魔数不是 `0x11 + Varian UV-VIS-NIR` | `FormatError`，建议导出 CSV/JCAMP-DX |
| 找不到 ≥30 点的连续谱块 | `FormatError`，说明期望的数据形态 |
| 文件被截断 | 同上 |

## 与 parseuv 的关系

`parseuv` 仅作为**隔离 oracle**用于行为对拍，不是运行时依赖，也不复制其代码。
本插件只依赖 numpy + 标准库；格式事实（魔数、全局头偏移、256 字节元数据、
float32 对）来自公开的 parseuv 格式说明。

## 已知缺口

- 无真实 Cary 样本；合成 fixture 覆盖单谱、批谱、递增与递减扫描，
  `experimental=True`。
- 谱块定位是启发式：极端噪声或非单调扫描可能被切段；找不到时明确报错，不猜。
- 不读 Cary CSV 导出、`.JWS`、`.SP`（各有独立插件或不在本 key 范围）。
- 不解析基线校正数组、动力学时间轴或双光束参考通道。
- 元数据块中的二进制/非 ASCII 字段只按 latin-1 展示，不做语义解释。

## 验收对照

| §6.4 / §6.7 要求 | 对应实现/测试 |
|---|---|
| 单谱 `.DSW` | `test_reads_a_single_spectrum` |
| 批谱 `.BSW` | `test_reads_a_batch_file` |
| 递增/递减扫描 | `test_an_increasing_sweep_is_kept` + 默认递减用例 |
| 内容优先于扩展名 | `test_detection_is_by_content` |
| 认不出就拒绝 | `test_a_wrong_magic_is_rejected_with_a_suggestion`、`test_a_header_without_data_is_rejected` |
| parseuv 仅 oracle | 本文「与 parseuv 的关系」；依赖仅 numpy |
