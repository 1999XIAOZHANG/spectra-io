# HDF5 通用光谱容器

## 状态

- 插件：`spectra-io-hdf5`
- 格式键：`hdf5`
- 扩展名：`.h5`、`.hdf5`、`.hdf`、`.he5`
- 读：文件内最大数值数据块 + 一维自变量
- 写：不支持
- 可选依赖：`h5py>=3.8`，通过 `spectra-io-hdf5[hdf5]` 安装
- 验证：合成样本（h5py 生成）；真实仪器 HDF5 导出尚未交叉验证

## 检测

- HDF5 是容器，不是厂商格式。superblock 签名 `\x89HDF\r\n\x1a\n` 只用于
  detector，**不进入核心 `magic`**，也不进入核心容器表。
- detector 同时要求：
  - 后缀属于 `.h5`、`.hdf5`、`.hdf`、`.he5`；
  - 签名位于 offset 0 或 offset 512（存在 512 字节 user block 的情况）。
- 只加后缀不检查签名同样会选中本插件（`sniff` 的扩展名证据），随后 reader
  报 `FormatError`，不会误读成功。
- priority 使用 `PRIORITY_CONTAINER`：容器证据与通用文本 detector 打平时，
  二进制容器优先，避免 HDF5 被 axis-first 文本表抢走。

## 读取规则

1. `visititems` 收集全部 dataset（h5py 按名称遍历，顺序稳定）。
2. 只保留数值 dtype（有符号/无符号整数、浮点），维度 ≤ 3，长度非零。
3. 选最大的 ≥2 维 dataset 作为测量块。
4. 自变量选择顺序：
   - 名字命中 `wavelength`/`wavenumber`/`x`/`axis`/`lambda`/`wn`/`cm-1` 等；
   - 或带 `units`/`unit` 属性且单位可识别；
   - 或 `axis` 属性为 `X`/`wavelength`/`wavenumber`。
   长度必须等于测量块的某一维；优先第 0 维。
5. 轴维度不在第 0 维时转置；>2 维展平为 `(n_points, n_series)`。
6. 轴严格递减时翻转轴与数据，保证 `Axis.is_increasing()`。
7. 没有可用一维数据集时使用 `arange(n_points)` 作为轴。
8. metadata 记录根属性、全部 dataset 名、数值 dataset 名、被选中的 x/y 及其属性。

## 已知缺口

- 选择是启发式的：多块同尺寸数据时按 `(size, name)` 决定，可能选错主块，
  metadata 保留全部 dataset 名供排查。
- 不解析 HDF5 软/硬链接、外部链接、虚拟数据集、变长数组；复合 dtype（如
  MATLAB 复数）与非数值 dtype 直接跳过。
- 不读 `DIMENSION_SCALE` 语义：NetCDF-4 的维度信息请走 `spectra-io-netcdf`。
- 不写 HDF5。
- `h5py` 缺失时抛 `MissingExtraError`（`extra="hdf5"`，`package="h5py"`）。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| superblock 签名 `\x89HDF\r\n\x1a\n` 及 offset 0 / 512 user block | HDF5 File Format Specification（公开文档） | 文档事实 | verified（合成样本） |
| 读取实现依赖 | h5py | BSD-3-Clause | — |

未复制 h5py 代码；它是可选运行时依赖。
