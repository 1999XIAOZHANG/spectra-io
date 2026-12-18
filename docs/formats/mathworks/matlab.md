# MATLAB MAT v5/v7/v7.3 与 RData

## 状态

- 插件：`spectra-io-matlab`
- 格式键：`matlab`
- 扩展名：`.mat`、`.MAT`、`.rdata`、`.RData`、`.rda`
- 读：MAT v5/v7（含 `miCOMPRESSED`）、MAT v7.3（HDF5）与 RData 数值数据
- 写：不支持
- 可选依赖：MAT v7.3 需要 `h5py>=3.8`，通过 `spectra-io-matlab[hdf5]` 安装
- 验证：合成样本；MAT v5/v7 已与 scipy.io.loadmat 1.18 对拍；
  RData 已与 MIT `rdata` 包对拍；MAT v7.3 为合成 HDF5 样本，真实导出尚未验证

## MAT v5/v7 布局

- 文件头 128 字节：116 字节描述、8 字节子系统偏移、2 字节版本（`0x0100`）、
  2 字节端序指示（`IM` 小端 / `MI` 大端）。
- 数据元素：8 字节标签（类型 u32、字节数 u32），数据按 8 字节对齐。
- 顶层 `miMATRIX`（类型 14）包含：
  - array flags：class 与 complex 位；
  - dimensions：int32 数组；
  - name：变量名；
  - 数据元素：double/single/有符号或无符号整数。
- MATLAB 数组按列优先存储，读取后用 `order="F"` 还原。
- `miCOMPRESSED`（类型 15）用 zlib 解压后递归解析。v7 压缩文件的头部版本仍为
  `0x0100`；压缩元素的字节数**包含** 8 字节零填充，与 MATLAB 写出的文件一致。
- 当前支持 numeric 与 char；cell、struct、sparse、table 未展开。

## RData 布局

- gzip 包装（常见）后是 `RDX2\n` 或 `RDX3\n`，再是 `X\n`，随后是 3 个 big-endian
  整数（序列化版本、写入方 R 版本、最低读取版本）和 XDR 序列化流。
- 当前支持：
  - `REALSXP`、`INTSXP`、`LGLSXP`、`CPLXSXP`、`STRSXP`、`RAWSXP`；
  - `VECSXP` 列表与 `data.frame` 的 numeric 列；
  - `dim` 属性还原矩阵。
- 不支持：ASCII RData、factor、S4、环境、闭包、外部指针。
- 只从顶层 pairlist / data.frame 中挑选数值数组；非数值对象忽略。

## MAT v7.3 布局

- MAT v7.3 是 HDF5 文档，没有 `MATLAB 5.0 MAT-file` 头；识别与路由留在本插件，
  解析在 `mat73.py` 中通过 h5py 完成。
- detector 要求 HDF5 superblock（offset 0 或 512）**且**后缀为 `.mat`；
  因此 `.h5` 文件仍归 `spectra-io-hdf5`，`.nc4` 仍归 `spectra-io-netcdf`。
- 关键约定：
  - 顶层 dataset 即 MATLAB 变量；`MATLAB_class` 属性记录 MATLAB 类型；
  - 维度顺序与 MATLAB 相反（MATLAB 列优先、HDF5 行优先），读取后转置还原；
  - `char`、`cell`、`struct`、`logical`、复数（复合 dtype）等非数值变量跳过并
    记录到 `mat.skipped_variables`。
- 变量挑选复用 MAT v5 的启发式（`_select_arrays`），轴与序列规则完全一致。

## 轴与序列选择

1. 优先找名为 `wavelength`、`wavenumber`、`x`、`axis`、`lambda`、`wn` 的一维数组；
2. 若没有，找长度与二维矩阵某一维相同的唯一一维数组；
3. 二维矩阵按轴长度决定是否转置；三维数组展平为 `(n_points, n_series)`；
4. 轴递减时翻转轴与数据，保证 `Axis.is_increasing()`。

## 已知缺口

- MAT v7.3 只做识别与路由：读取委托给 h5py，缺失时抛 `MissingExtraError`
  （`extra="hdf5"`，`package="h5py"`）。MATLAB 的 `table`、`string`、`datetime`、
  `categorical` 与复数数组不展开。
- RData 只覆盖数值向量/矩阵/data.frame；`saveRDS` 的单个对象与 `load()` 的 workspace
  都走同一解析器，但复杂对象不保证。
- 变量选择是启发式；多变量 MAT 文件可能选错主矩阵，metadata 保留全部变量名供排查。
- 真实 MATLAB/R 导出尚未验证；合成 MAT v5/v7 已与 scipy.io.loadmat 对拍，
  RData 已与 MIT `rdata` 包对拍（R 实机待复核）。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| MAT v5/v7 头、元素标签、`miMATRIX` 布局 | MathWorks 公开的 MAT-File Format 说明 | 文档事实 | verified（合成样本 + scipy 对拍） |
| `miCOMPRESSED` 使用 zlib；v7 头版本 `0x0100`，长度含 8 字节填充 | MathWorks 公开说明 + scipy.io.loadmat 1.18 | 文档事实 | verified（合成样本 + scipy 对拍） |
| RData `RDX2/RDX3`、12 字节版本块、XDR、SEXP 类型码 | R 官方序列化格式说明 + `rdata` 1.0 | 文档事实 | verified（合成样本 + rdata 对拍） |
| MAT v7.3 为 HDF5、`MATLAB_class` 属性、维度顺序相反 | MathWorks 公开的 MAT-File Format 说明 | 文档事实 | verified（合成 HDF5 样本） |
| MAT v7.3 读取实现依赖 | h5py | BSD-3-Clause | — |

未复制任何外部实现代码；测试样本由 `tools/fixtures-gen/src/fixtures_gen/matlab.py` 生成。
