# AnIML XML

## 状态

- 插件：`spectra-io-animl`
- 格式键：`animl`
- 扩展名：`.animl`
- 读：AnIML 文档中的数值结果系列（单谱、共享轴多谱、异轴多谱）
- 写：不支持
- 验证：合成样本；官方规范的字段名对照

## 布局

AnIML 把测量组织成 series 树，读取器只走下面这条路径：

- 根元素 `AnIML`。
- `SampleSet/Sample`：`sampleID` 属性或 `SampleID` 文本给出样品标识。
- `Experiment/SeriesSet/Series`：`technique` 属性给出技术名。
- 结果侧 `Series`（带 `xAxisCategory`、`yAxisCategory`）：
  - `IndividualResults/ResultSet/Data`；
  - `Data` 内每个数值数组（`Float64Array`、`Float32Array`、`Int64Array`、`Int32Array`）
    的正文是空白分隔的数字；
  - 数组后紧跟的 `Unit`/`SIUnit` 元素用 `label` 属性给出该轴单位。

第一个数值数组是 x，第二个是 y。轴类别沿 series 树继承，因此嵌套的
`Series` 共享外层声明的类别。

## 数据形状

| 文件情况 | Dataset |
|---|---|
| 一个 `IndividualResults` | 一维信号 |
| 多个 `IndividualResults` 且轴相同 | `(n_points, n_series)` 二维信号，`series` 轴为序号 |
| 多个 `IndividualResults` 但轴不同 | 每个一条独立信号，名称为 `spectrum 1`、`spectrum 2`… |

轴降序时按升序重排并同步重排数据，`metadata["x.reordered"] = True`。

## 元数据映射

| 文件字段 | metadata 键 |
|---|---|
| `Sample/SampleID` 或 `Sample@sampleID` | `sample.id` |
| `Series@technique` | `animl.technique` |
| 结果 `Series@xAxisCategory` / `@yAxisCategory` | `animl.x_axis_category` / `animl.y_axis_category` |
| 结果系列数 | `animl.n_spectra` |
| 第一个 x 数组后的 `Unit@label` | `x.unit` |
| 第一个 y 数组后的 `Unit@label` | `y.unit` |
| `yAxisCategory`（小写，缺省 `signal`） | `y.label` |

## 已知缺口

- 只取每个 `IndividualResults` 里第一个 `Data` 的前两个数值数组；
  `Reference`、派生数组、`StringArray` 不解析。
- 不处理 AnIML 的审计追踪、签名、附件与模板继承。
- 单位是原样文本，不做单位换算。
- 多维 data cube（图像、色谱-质谱二维）不重建。
- 未与官方 schema 校验器对照。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `AnIML`/`SampleSet`/`Experiment`/`SeriesSet`/`Series`/`IndividualResults`/`ResultSet`/`Data` 结构与 `xAxisCategory`/`yAxisCategory` 属性 | AnIML 官方资料 <https://www.animl.org/>（仅读字段名，未复制 schema 片段） | 公开规范 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/animl.py` 生成；未提交厂商样本。
