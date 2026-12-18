# mzML（仅 MS1）

## 状态

- 插件：`spectra-io-mzml`
- 格式键：`mzml`
- 扩展名：`.mzml`
- 读：一级质谱（MS level 1），纯标准库解码二进制数组
- 写：不支持
- 验证：合成样本；官方 cvParam 词表对照

## 范围

只处理 MS1。MS level 2 及更高的 `spectrum` 一律跳过；`.mzMLb`（HDF5 容器）
不在范围，插件只声明 `.mzml`。

## 布局

- 根元素 `mzML` 或 `indexedmzML`（带命名空间）。
- `run/spectrumList/spectrum`，属性 `id`、`index`、`defaultArrayLength`。
- `spectrum` 下的 `cvParam` 给出 `ms level` 与谱型；`scanList/scan/cvParam` 给出扫描起始时间。
- `binaryDataArrayList/binaryDataArray`：
  - 每个数组由 `cvParam` 声明角色、数值精度与压缩方式；
  - `referenceableParamGroupRef` 引用的共享参数组会先展开，元素自身的 `cvParam` 覆盖组值；
  - `binary` 正文是 base64，按声明解压并转成 float64。

## 使用的 cvParam

| accession | 含义 | 用途 |
|---|---|---|
| `MS:1000511` | ms level | 只接受 `1` |
| `MS:1000514` | m/z array | x 轴 |
| `MS:1000515` | intensity array | y 值 |
| `MS:1000521` / `MS:1000523` | 32-bit / 64-bit float | 数值宽度 |
| `MS:1000574` / `MS:1000576` | zlib / no compression | 解压方式 |
| `MS:1000127` / `MS:1000128` | centroid / profile | `mzml.spectrum_type` |
| `MS:1000016` | scan start time | 保留时间（分钟换算为秒） |

## 数据形状

| 文件情况 | Dataset |
|---|---|
| 一个 MS1 谱 | 一维信号 |
| 多个 MS1 谱且 m/z 轴相同 | `(n_points, n_spectra)` 二维信号，`series` 轴为扫描序号 |
| 多个 MS1 谱但 m/z 轴不同 | 每个一条独立信号，名称为 `scan 1`、`scan 2`… |

m/z 降序时按升序重排并同步重排强度，`metadata["x.reordered"] = True`。

## 元数据映射

| 来源 | metadata 键 |
|---|---|
| MS1 谱数量 | `mzml.n_spectra` |
| ms level | `mzml.ms_level` |
| 首个 `spectrum@id` | `mzml.id` |
| centroid/profile | `mzml.spectrum_type` |
| 任一数组使用 zlib | `mzml.compression` |
| 扫描起始时间（秒） | `mzml.retention_time_s`、`mzml.retention_times_s` |

## 已知缺口

- 只做 MS1；MS2 及更高、SRM/PRM 目标列表不解析。
- 色谱（`chromatogramList`）不读。
- 缺精度的数组按 32-bit 假设，只有长度对不上时才回退到 64-bit。
- 只取第一个 `binaryDataArrayList` 里的 m/z 与 intensity；其他数组（电荷、分辨率）忽略。
- 数值精度统一提升为 float64，原始 32-bit 精度不保留。
- `.mzMLb`（HDF5）未实现。
- 未与官方 schema 校验器或厂商原始文件对照。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `mzML`/`indexedmzML` 根、`spectrumList`/`spectrum`/`binaryDataArrayList` 结构与 base64+zlib 编码 | HUPO PSI mzML 规范 <https://www.psidev.info/mzML> | 公开规范 | reported |
| cvParam accession 与单位词表 | PSI-MS controlled vocabulary | 公开词表 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/mzml.py` 生成；未提交厂商样本。
