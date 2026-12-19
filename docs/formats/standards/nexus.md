# NeXus `NXentry` / `NXdata`

## 状态

- 插件：`spectra-io-nexus`
- 格式键：`nexus`
- 扩展名：`.nxs`、`.h5`、`.hdf5`
- 读：根下 `NXentry` → 直接子组 `NXdata` → `@signal` / `@axes` / `@units`
- 写：不支持
- 可选依赖：`h5py>=3.8`，通过 `spectra-io-nexus[hdf5]` 安装
- 验证：合成 `NXxas` / `NXmpes` / `NXxps` 样本；真实文件尚未交叉验证；插件标记
  `experimental=True`

NeXus 是 HDF5 之上的应用标准，不是单一字节布局。本插件**不按应用定义分支**：
`NXxas`、`NXmpes`、`NXxps` 以及未知的 `definition` 都走同一条 `NXdata` 读取路径，
`entry/definition` 只写进 metadata。

## 检测

- HDF5 superblock 签名 `\x89HDF\r\n\x1a\n` 位于 offset 0 或 512（存在 user block）。
  它是容器事实，**不进入**插件 `magic`。
- detector 同时要求：
  - 后缀属于 `.nxs`、`.h5`、`.hdf5`；
  - HDF5 签名成立；
  - `h5py` 可导入；
  - 文件头（探测窗口，默认 64 KiB）内同时出现 `NX_class` 与 `NXentry` 标记。
- priority 使用 `PRIORITY_VENDOR_DETECTOR(20)`，通用 `spectra-io-hdf5` 是
  `PRIORITY_CONTAINER(30)`。两者对同一 `.h5` 都给内容证据分时，NeXus 先胜。
- `.nxs` 后缀本身足以选中本插件（通用 hdf5 不声明 `.nxs`），因此即使 detector
  返回 False，`.nxs` 也不会落到通用 hdf5。
- `h5py` 缺失时 detector 返回 False（不声称无法验证的文件）；此时读 `.nxs`
  仍由后缀选中本插件，reader 抛 `MissingExtraError`（`extra="hdf5"`、
  `package="h5py"`），不会返回通用 HDF5 的推测值。

### 检测限制（重要）

核心的 detector 契约只传文件头（`HEAD_BYTES`，默认 64 KiB）与后缀，**没有路径**，因此
detector 无法用 h5py 打开文件做完整的 `NX_class` 遍历。`NX_class` / `NXentry`
标记只是前筛；权威判定由 reader 完成。

后果：`.nxs` 文件始终能被选中；`.h5` / `.hdf5` 的 NeXus 文件只有当
`NXentry` 对象头落在探测窗口内才会按内容认领。1.5.0 把窗口从 4 KiB 提到 64 KiB，
`tests/conformance/test_detection_window.py` 覆盖了“先写 8 个 padding 组、`/entry`
对象头被推到 4 KiB 之后”的真实 h5py 样本。窗口之外仍有一个残余风险：更大的用户块
会让 NeXus 落到通用 `spectra-io-hdf5`，此时读的是通用启发式而不是 `@signal`/`@axes`。
彻底消除需要 detector 能拿到路径（契约变更）或要求 NeXus 使用 `.nxs` 后缀。

## 文件结构

```
file.nxs                        # HDF5（\x89HDF\r\n\x1a\n）
└── entry                       # @NX_class = "NXentry"
    ├── definition              # "NXxas" / "NXmpes" / "NXxps" / 未知
    ├── instrument/name         # 可选
    ├── source/type             # 可选
    ├── monochromator/...       # 可选
    └── data                    # @NX_class = "NXdata"
        ├── @signal = "counts"
        ├── @axes   = ["energy"]
        ├── counts              # @units = "counts"
        └── energy              # @units = "eV"
```

- 根下至少一个 `NXentry`；`NXentry` 内至少一个 `NXdata`。
- `@axes` 按信号维度顺序给出轴数据集名；`"."` 表示该维使用数组下标。
- 轴名可以是相对 `NXdata` 的路径，也可以是文件内绝对路径（`/entry/data/energy`）。

## 读取规则

1. 遍历根组，收集 `NX_class == "NXentry"` 的组；一个都没有时拒绝：
   `FormatError("not a NeXus file: no root group has NX_class='NXentry'")`。
2. 在每个 `NXentry` 下收集**直接子组**中 `NX_class == "NXdata"` 的组。
   整个文件一个 `NXdata` 都没有时拒绝：`FormatError("NeXus file has no NXdata")`。
3. 信号数据集按以下顺序选择：
   - `NXdata@signal`（字符串，可含相对/绝对路径）；
   - 否则找带旧式 `signal=1` 属性的子 dataset（必须唯一）；
   - 否则找一个数值子 dataset（必须唯一）；
   - 都不满足时拒绝，不猜主数据。
4. 每个维度按 `@axes` 取轴：
   - `"."`、缺失的 `@axes` 项 → `arange(n)`，`unit=None`；
   - 轴必须是 1 维数值 dataset，长度必须等于该维大小，否则拒绝；
   - 轴单位取该 dataset 的 `@units`；缺失时 `Axis.unit=None`，并写入
     `metadata["nexus.axis_units_missing"]`。
5. 维度映射：
   - 1D → `dims=("x",)`；
   - 2D → `dims=("x", "series")`，第二轴若存在则作为 `series` 坐标，否则用下标；
   - >2D → 第 0 维作 `x`，其余维展平为 `series`，原始形状记入 metadata。
6. 轴严格递减时反转轴与数据，保证 `Dataset.x.is_increasing()`，并记
   `metadata["nexus.axis_reversed"]=True`。非单调轴按原样保留。
7. 每个 `NXdata` → 一条 Signal，`role=sample`，`name` 取 `NXdata` 组名。
   多 entry / 多 NXdata → 多条 Signal；主 Signal 取第一个 entry 的第一个 NXdata。
8. `metadata["vendor"]` 记录主 entry 的 `definition`、entry 名、`instrument/name`、
   `source/type`、`monochromator/*`（存在则取）；逐 entry 的完整信息在
   `metadata["nexus.entry_metadata"]`，逐信号记录在 `metadata["nexus.signals"]`。
9. 读取上限：单 dataset `nbytes > 512 MiB` 时拒绝，避免一次性载入导致 OOM。
   只接受整数/无符号整数/浮点 dtype；复数、字符串、标量、空 dataset 均拒绝。

## 拒绝路径

| 情况 | 错误 |
|---|---|
| 根下没有 `NXentry` | `FormatError("not a NeXus file: ...")` |
| 没有 `NXdata` | `FormatError("NeXus file has no NXdata")` |
| `@signal` 指向的不是 dataset | `FormatError("... @signal ... does not name a dataset")` |
| 没有可用 `@signal` 且数值 dataset 不唯一 | `FormatError("... has no usable @signal dataset")` |
| 轴 dataset 不存在 / 非 1D / 长度不符 | `FormatError("... axis ...")` |
| 信号 dtype 非数值 | `FormatError("... has non-numeric dtype ...")` |
| 单 dataset 超过 512 MiB | `FormatError("... is too large ...")` |
| `h5py` 缺失 | `MissingExtraError(extra="hdf5", package="h5py")` |

## 已知缺口

- detector 只看到 4 KiB（见上文「检测限制」），`.h5`/`.hdf5` 的 NeXus 文件在
  对象头靠后时可能被通用 HDF5 抢走。
- 只搜索 `NXentry` 的**直接** `NXdata` 子组；嵌套在其它中间组里的 `NXdata` 不读。
- 轴只支持 1 维；NXdata 的 `@indices`（一个轴沿多个信号维变化）未实现。
- 不处理 HDF5 软/硬链接、外部链接、虚拟 dataset、变长或复合 dtype。
- 不做分块/流式读取；超过 512 MiB 直接拒绝。
- 一个文件只把第一个 entry 的第一个 NXdata 设为主 Signal；其余按顺序保留。
- 非单调轴按原样保留，不排序；调用方需自行判断。
- 不写 NeXus。
- `definition` 只进 metadata，不用于分支；未知定义仍按 NXdata 读。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| NeXus 文件是 HDF5；根下至少一个 `NXentry`，其内至少一个 `NXdata` | NeXus 标准 / NXDL 文档（manual.nexusformat.org） | 公开标准 | spec |
| `NXdata` 用 `@signal` + `@axes` + `@units` 描述可绘制数据 | 同上 | 公开标准 | spec |
| `@axes` 每维一项，`"."` 表示数组下标 | 同上 | 公开标准 | spec |
| `entry/definition` 是应用定义名，不改变 NXdata 布局 | 同上 | 公开标准 | spec |
| 轴允许递减（结合能）；数据模型要求升序 | NeXus 标准 + 合成样本 | 公开标准 | verified（合成样本） |
| 旧式 `signal=1` 标记 | NeXus 标准 | 公开标准 | reported |
| HDF5 superblock 签名与 offset 0/512 | HDF5 File Format Specification | 文档事实 | spec |
| 读取依赖 | h5py | BSD-3-Clause | — |
| 结构参考（未引入） | pynxtools | Apache-2.0 | 只读事实 |

实现为本项目自研，未复制 h5py 或 pynxtools 代码；h5py 是可选运行时依赖。
