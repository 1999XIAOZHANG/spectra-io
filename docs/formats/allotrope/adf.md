# Allotrope Data Format (ADF)

Format key: `allotrope-adf` · Plugin: `spectra-io-allotrope-adf` · Status: **implemented (read, data-cube subset)**

ADF 是 Allotrope Foundation 的 HDF5 容器：数值数据以 data cube 存放，语义元数据
以 RDF 描述。本插件读取 ADF 的 data-cube 子集。

## 检测

- 扩展名必须是 `.adf`。
- 文件前 0 或 512 字节处出现 HDF5 superblock 签名 `\x89HDF\r\n\x1a\n`。
- priority：`PRIORITY_VENDOR_DETECTOR`。

只匹配扩展名不匹配签名不会选中本插件（与通用 `hdf5` 插件的策略不同，避免把
普通 HDF5 误认为 ADF）。

## 必需结构

ADF 文档必须同时包含四个顶层组：

```
/data-cubes
/data-description
/data-package
/named-graphs
```

缺少任意一个即抛 `FormatError`。

## Data cube 映射

```
/data-cubes/<cube-id>/
    measures/<measure-id>   # 数值 dataset
    scales/<scale-id>       # 一维数值 dataset
```

1. 每个数值 `measures` dataset 产生一个 `Signal`。
2. 在 `scales` 中找一维、长度等于该 measure 某一维的 dataset 作为 x 轴；
   名字含 `wavelength` / `wavenumber` / `time` / `retention` / `mass` / `shift` /
   `energy` / `index` / `scale` / `x` 的优先。
3. 轴维度不在第 0 维时 `moveaxis` 到最前；更高维展平成 `(n_points, n_series)`。
4. 轴递减时翻转轴与数据。
5. 没有匹配 scale 时用 `arange(n_points)`。
6. 单位来自 scale 的 `unit` / `units` 属性；`nanometer` → `nm`，
   `wavenumber`/`cm^-1` → `cm-1`，`seconds`/`s` → `s`。
7. 主信号取数据量最大的 measure。

`metadata["adf.cubes"]` 记录 cube id、属性、每个 measure 的 id/形状/单位/轴、
每个 scale 的 id/长度/单位；`metadata["adf.rdf_decoded"]` 恒为 `False`。

## RDF 说明

ADF 的语义层使用 RDF/OWL，映射面很宽。本插件**不**解码 `/data-description` 中的
dictionary/quads：宁可保留 dataset 名和 HDF5 属性，也不根据猜测定性单位或标题。
这是明确的保守取舍，不是遗漏。

## 可选依赖

- `h5py>=3.8`，通过 `spectra-io-allotrope-adf[hdf5]` 安装。
- 缺失时抛 `MissingExtraError`（`extra="hdf5"`，`package="h5py"`）。

## 已知缺口

- 只读，不写。
- 只覆盖 data-cube 子集；plate、audit、signature、embedded、annotations 未解析。
- RDF 语义（标题、组件类型、数量单位）未解析。
- 未验证真实厂商 ADF 导出；测试全部基于合成 ADF。
- 不处理 HDF5 外部链接、虚拟 dataset、变长/复合 dtype。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| ADF 基于 HDF5，含 data description / data cube / data package | Allotrope Foundation 公开技术概览与 ADF Data Cube API 规范 | 公开文档 | reported |
| 四个顶层组与 `/data-cubes/<id>/{measures,scales}` 布局 | nirs4all-formats `allotrope-adf` 公开文档，并与 Allotrope 规范交叉核对 | AGPL-3.0 仅作格式事实参考 | 结构 reported（合成样本） |

未复制 Allotrope SDK、nirs4all-formats 或任何 AGPL 代码；未提交厂商样本。
测试样本由 `tools/fixtures-gen/src/fixtures_gen/allotrope_adf.py` 生成。
