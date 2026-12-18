# NetCDF classic / NetCDF-4

## 状态

- 插件：`spectra-io-netcdf`
- 格式键：`netcdf`
- 扩展名：`.nc`、`.nc4`、`.cdf`、`.netcdf`
- 读：NetCDF classic（CDF-1、CDF-2、CDF-5）纯标准库；NetCDF-4 走 h5py
- 写：不支持
- 可选依赖：NetCDF-4 需要 `h5py>=3.8`，通过 `spectra-io-netcdf[nc4]` 安装
- 验证：CDF-1/2/5 合成样本（stdlib 写入器 + stdlib 解析器）+ NetCDF-4 合成样本

## 检测

- classic 的 magic 是 `CDF` + 版本字节：`\x01`（classic）、`\x02`（64-bit
  offset）、`\x05`（64-bit data，CDF-5），三者进入插件 `magic`。
- NetCDF-4 没有自己的 magic：文件本身就是 HDF5。detector 要求后缀属于上述
  列表且 HDF5 superblock 位于 offset 0 或 512。
- 因此 `.nc4` 不会被 `spectra-io-hdf5` 抢走（后者要求 `.h5`/`.hdf5` 等后缀），
  也不会抢 `.mat` 的 MAT v7.3 文件。
- priority 使用 `PRIORITY_FORMAT_MAGIC`，与通用文本 detector 打平时优先。

## classic 布局

```
magic            "CDF" + version
numrecs          NON_NEG
dim_list         ABSENT | NC_DIMENSION nelems [name NON_NEG]*
gatt_list        ABSENT | NC_ATTRIBUTE nelems [attr]*
var_list         ABSENT | NC_VARIABLE  nelems [var]*

attr             name nc_type nelems [values]      (4 字节对齐)
var              name nelems [dimid]* vatt_list nc_type vsize begin
```

- CDF-1：`begin` 4 字节；CDF-2：`begin` 8 字节；CDF-5：所有 NON_NEG 字段
  （含 `numrecs`、名字长度、维长、属性个数、dimid、`vsize`、`begin`）都是
  8 字节，tag 与 `nc_type` 仍是 4 字节。
- 所有数值大端；属性与名字按 4 字节对齐补零。
- `NC_UNLIMITED` 的维长为 0，真实长度由 `numrecs` 给出。
- 记录变量（第一维是无限制维）按记录交错存放：第 `r` 条记录从
  `begin + r * vsize` 开始，`vsize` 是该变量单条记录的对齐长度。
- 流式写入的文件 `numrecs = 0xFFFFFFFF`，此时按
  `(文件长度 - begin) // vsize` 推断记录数。
- `_FillValue` / `missing_value` 属性存在时，对应数值转 NaN。

## NetCDF-4 布局

- 维是带 `CLASS="DIMENSION_SCALE"` 的 dataset；变量是 dataset，其每一维
  通过 dimension scale 挂接；全局属性在根组，变量属性在各自 dataset 上。
- 读取时用 scale dataset 的值作为该维坐标，scale 名作为维名；没有 scale 的
  维命名 `dim{i}`。

## 轴与序列选择

1. 取最大的 ≥2 维数值变量作为测量块。
2. 轴维依次尝试：维名命中 `wavelength`/`wavenumber`/`x`/`cm-1` 等；该维
   scale 的 `units` 可识别；否则取第 0 维。
3. 轴维不在第 0 维时转置；>2 维展平为 `(n_points, n_series)`。
4. 另一维若有坐标（classic 的坐标变量或 NC4 的 scale），作为 `z`（series）轴。
5. 轴严格递减时翻转，保证 `Axis.is_increasing()`。
6. 没有 ≥2 维变量时，按名字/单位选一维向量作轴，其余一维向量按列堆叠。
7. metadata 记录容器类型、版本名、各维长度、变量名、全局属性与 `numrecs`。

## 已知缺口

- CDF-5 的 8 字节字段按公开规范实现，但只用本项目生成器交叉验证，尚未用
  真实 CDF-5 文件（例如 netCDF-C 4.x 的 `NETCDF3_64BIT_DATA`）复核。
- 不支持 `NC_STRING`（仅 NetCDF-4 允许）、用户自定义类型、压缩与 chunk
  （NC4 由 h5py 透明处理，但未读取 `_ChunkSizes` 等元数据）。
- 字符变量只作为文本收集，不参与数值选择。
- 一个文件只输出一个测量块；多变量组合（例如仪器参比/样品分离）未建模。
- 不写 NetCDF。
- h5py 缺失时读取 NetCDF-4 抛 `MissingExtraError`（`extra="nc4"`）。
- 真实仪器 NetCDF 导出尚未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| classic/cdf 头布局、tag、NON_NEG、记录变量交错 | NetCDF Classic Format Specification（公开文档） | 文档事实 | verified（合成样本，CDF-1/2/5） |
| NetCDF-4 基于 HDF5、维度用 dimension scale 表达 | NetCDF-4 规范 / HDF5 公开文档 | 文档事实 | verified（合成样本） |
| 读取实现依赖（仅 NC4） | h5py | BSD-3-Clause | — |

classic 解析器为本项目自研，未复制 netCDF-C 或任何 GPL/AGPL 实现。
