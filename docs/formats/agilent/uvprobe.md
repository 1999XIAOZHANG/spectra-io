# Agilent UV-Probe 动力学文件（.kin）

## 状态

- 插件：`spectra-io-agilent-uvprobe`
- 格式键：`agilent-uvprobe`（入口点 `agilent_uvprobe`，`docs/formats/catalogue.json` 同名）
- 扩展名：`.kin`
- 读：OLE2 复合文档里的动力学数据集
- 写：不支持（`writer=None`）
- 验证：仅合成样本，无真实文件验证；插件标记 `experimental=True`。

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | 无。`.kin` 的存储路径、流名与模式码和 `shimadzu-native` 的 OLE2 布局逐项相同，没有可区分两者的内容特征，因此只按扩展名 + 容器判定 |
| `container` | `OLE2`，即字符串 `"ole2"`，签名 `D0 CF 11 E0 A1 B1 1A E1` 位于偏移 0 |
| `priority` | `PRIORITY_CONTAINER` = 30 |
| 扩展名 | `.kin` |

容器是硬门槛：`sniff.score()` 在 `container_match` 为假时直接返回 0，非 OLE2 字节永远不会被本插件认领。
`magic` 为空且没有 detector，实际得分只有扩展名 100（`EXTENSION_SCORE`）加容器 10（`CONTAINER_SCORE`）。
OLE2 被多个插件共用，彼此靠扩展名区分；`.kin` 目前只有本插件声明。

## 归属（未定）

`.kin` 的厂商归属无法从文件内容确认：

- 存储路径 `DataStorage<K>/DataSetGroup/DataSet<J>/`、流名 `X Data.1` / `Y Data.1` /
  `Data Header.1` / `DataSetHeaderInfo` / `DataSetHistory`、模式码 1/2/4，
  与 `docs/formats/shimadzu/native.md` 记录的 Shimadzu UVProbe OLE2 布局逐项相同；
- "UVProbe" 是 Shimadzu 的软件名；Agilent 的 UV-Vis 软件是 Cary WinUV。本插件名
  `agilent-uvprobe` 沿用历史命名，插件键与入口点是公开契约，暂不重命名；
- 文件里既没有 Agilent 专有标记，也没有 Shimadzu 专有标记。

结论：**归属未定**。在拿到可合法再分发、能确认仪器来源的真实样本之前，不改插件键与 `vendor`；
读取行为不受影响（两种归属下布局相同）。

## 布局

存储路径由正则 `DataStorage(\d+)/DataSetGroup/DataSet(\d+)/` 匹配（reader.py 的 `STORAGE_PATTERN`），
路径末尾的流名即成员名：

```
DataStorage<K>/DataSetGroup/DataSet<J>/DataSpectrumStorage/Data/X Data.1
DataStorage<K>/DataSetGroup/DataSet<J>/DataSpectrumStorage/Data/Y Data.1
DataStorage<K>/DataSetGroup/DataSet<J>/DataSpectrumStorage/Data/Data Header.1
DataStorage<K>/DataSetGroup/DataSet<J>/DataSetHeaderInfo
DataStorage<K>/DataSetGroup/DataSet<J>/DataSetHistory
```

| 流 | 内部偏移 | 类型 | 含义 |
|---|---|---|---|
| `X Data.1` | 0 | `float64` 小端（`<f8`） | 波长，单位 nm |
| `Y Data.1` | 0 | `float64` 小端（`<f8`） | 测量值 |
| `Data Header.1` | 0 | `u32` 小端 | 声明点数 |
| `Data Header.1` | 4 | `u32` 小端 | 测量模式码 |
| `Data Header.1` | 8 起 | 未解析/未知 | 仅在流长度 ≥ 8 时读前 8 字节 |

- 流内元素数 = `len(payload) // 8`，末尾不足 8 字节的尾巴丢弃（`_doubles`）。
- 实际点数 = `min(len(X), len(Y), 声明点数)`；声明点数为 0 时忽略声明。
- 每个数据集的 X 按稳定升序重排（`np.argsort(kind="stable")`），Y 同步重排。
- 多个数据集按 `(storage, dataset)` 排序后逐列堆叠；点数不一致时截断到最短。

测量模式（constants.py 的 `MEASURING_MODES`）：

| 码 | `uvprobe.measuring_mode` | `y.unit` |
|---|---|---|
| 1 | `transmittance` | `%` |
| 2 | `absorbance` | 不写 |
| 4 | `reflectance` | `%` |
| 其它或缺失 | `intensity` | 不写 |

## 角色映射

| 文件内容 | Dataset |
|---|---|
| `Y Data.1` | 唯一信号，`role="sample"`（Dataset 默认角色） |
| `X Data.1` | `Axis(unit="nm", label="wavelength")` |
| 多个数据集 | 第二维为 `series` 轴，序号即数据集排序后的位置 |
| 模式码 | `metadata["uvprobe.measuring_mode"]` |
| 点数、数据集数 | `metadata["uvprobe.number_points"]`、`metadata["uvprobe.dataset_count"]` |
| `DataSetHeaderInfo` | `metadata["uvprobe.header_info.<J>"]`，UTF-16LE 解码后只保留可打印字符 |
| `DataSetHistory` | `metadata["uvprobe.history.<J>"]`，同上 |

## 已知缺口

- 归属未定：`.kin` 与 Shimadzu UVProbe 的 OLE2 布局相同，无法用内容区分（见上文）。
- `Data Header.1` 偏移 8 之后的内容（采集时间、积分时间、仪器名）解析分支不存在。
- `Data Header.1` 缺失或短于 8 字节时点数与模式都退化：模式写成 `intensity`，`number_points` 记 0。
- 波长单位固定写 `nm`，没有读取单位字段的分支。
- 没有对 X 单调性、数据集点数一致性的校验，不一致时静默截断且不写 metadata 标记。
- 方法存储（`MethodStorage`、`PageTextsN`）与 .NET 序列化结构的解码未实现。
- 仅合成样本；`cfb.py` 生成的 OLE2 目录与真实 UV-Probe 文件的差异未验证。
