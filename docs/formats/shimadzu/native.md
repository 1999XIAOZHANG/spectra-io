# Shimadzu 原生 `.spc`

## 状态

- 插件：`spectra-io-shimadzu-native`
- 格式键：`shimadzu-native`
- 扩展名：`.spc`
- 读：UVProbe OLE2 复合文档与仪器 "flat" 记录两种布局
- 写：不支持
- 验证：合成样本；真实 Shimadzu 文件尚未交叉验证

## 检测

- 扩展名必须是 `.spc`；`.spc` 同时被 Galactic/GRAMS SPC 使用，所以绝不只看扩展名。
- OLE2 分支：前 8 字节是复合文档签名，且扩展名为 `.spc`。签名本身是**容器事实**，
  没有写进 `magic`；容器单独出现不算格式证据。
- Flat 分支：偏移 1 的字节不能是 Galactic 版本字节 `0x4B/0x4C/0x4D`；
  `u16 @0x02` 必须是 2，`u16 @0x04` ∈ {1,2,3}，`u16 @0x06` ∈ {3,5,7}，
  `f32 @0x0A`（x 上界）与 `f32 @0x0E`（x 下界）合理且下界 < 上界，`u16 @0x76` 点数非零。

## Flat 布局（仪器直写，0x78 字节头）

| 偏移 | 类型 | 含义 |
|---|---|---|
| `0x00` | u16 | 家族标志（0x0000/0x0001/0x0800/0x1000） |
| `0x02` | u16 | 恒为 2 |
| `0x04` | u16 | 光度模式码：1 = 吸光度类，2、3 含义未确认 |
| `0x06` | u16 | 扫描速度码（3、5、7） |
| `0x08` | u16 | 采样间隔码：4=0.5 nm、5=1 nm、6=2 nm（0 表示未填） |
| `0x0A`、`0x0E` | f32 | x 上界（终点）、x 下界（起点） |
| `0x12`、`0x16` | f32 | 纵轴显示上限、下限 |
| `0x64`、`0x6D` | 9 字节 | 时间 `HH:MM:SS`（或 `HH:MM\0SS`）、日期 `MM/DD/YY` |
| `0x76` | u16 | 点数 |
| `0x78` | N×f32 | 光谱值；轴为 `linspace(下界, 上界, N)` |

- 文件长度应等于 `0x78 + 4·N`；短于该长度直接报错。
- 模式码 2、3 不映射成猜测的物理量，只记 `shimadzu.mode_code` 与 `shimadzu.unknown_mode`。

## OLE2 布局

- `DataStorage<K>/DataSetGroup/DataSet<J>/` 下每个数据集包含：
  - `DataSpectrumStorage/Data/X Data.1`：N 个 `f64` 波长（真实文件为**降序**）；
  - `DataSpectrumStorage/Data/Y Data.1`：N 个 `f64` 强度；
  - `Data/Data Header.1`：`u32` 点数、`u32` 测量模式；
  - `DataSetHeaderInfo`：以 .NET 长度前缀字符串开头的数据集名（如 `RawData`）。
- 测量模式：1 = 透过率、2 = 吸光度、4 = 反射率。
- 读取时按波长升序重排；多数据集按最短长度截断后堆叠为 `(点数, 数据集)`。

## 已知缺口

- 只解析光谱与测量模式；方法页（`MethodStorage/PageTexts*`）、历史、峰拾取、动力学 `.kin`
  都不解析。
- 数据集内部的其他数组（`X Data.2` 等）不存在于观测样本中，未处理。
- Flat 记录的模式码 2/3、间隔码 3 的含义未确认。
- 真实文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| UVProbe OLE2 存储树、`Data Header.1` 的 `nPoints`/`measuringMode`、模式码 1/2/4 | cheminfo/spc-parser `docs/non-galactic-formats.md`（仅读事实） | MIT | reported |
| Flat 记录 0x78 头、模式/速度/间隔码、时间日期、点数与载荷 | 同上（367 个真实文件的观测统计） | MIT | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/shimadzu_native.py` 生成；未提交厂商样本。
