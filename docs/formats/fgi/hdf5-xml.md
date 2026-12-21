# FGI XML + HDF5

Format key: `fgi-hdf5-xml` · Plugin: `spectra-io-fgi-hdf5-xml` · Status: **implemented (read)** · 验证：仅合成样本（L1）

FGI 导出把测量元数据放在 XML sidecar，把光谱数据放在同目录的 HDF5 文件。XML 是
入口：它通过 `<DataReference path="...">` 指向 HDF5 载荷。

## 检测

- 扩展名必须是 `.xml`。
- 文件头同时包含 `<FGIMeasurement` 与 `<DataReference` 两个标记。
- priority：`PRIORITY_VENDOR_DETECTOR`。

## XML 结构

```xml
<FGIMeasurement version="1.0">
  <Metadata>
    <instrument>...</instrument>
    <operator>...</operator>
    <sample><name>...</name></sample>
  </Metadata>
  <DataReference path="sample.h5"/>
</FGIMeasurement>
```

- 根元素必须是 `FGIMeasurement`。
- `<DataReference>` 的 `path` 相对 XML 所在目录解析；也可以是绝对路径。
- `<Metadata>` 子元素递归转成嵌套字典，放在 `metadata["fgi.xml"]["metadata"]`。

## HDF5 映射

1. 收集全部数值 dataset（整数/浮点，维度 1–3，非空）。
2. 测量块优先级：名字含 `spectra` / `spectrum` / `values` / `data` / `intensity` /
   `measure`，其次取最大 dataset。
3. 轴优先级：一维、长度等于测量块某一维、名字含 `wavelength` / `wavenumber` /
   `axis` / `lambda` / `energy` / `nm` / `cm-1` / `x`。
4. 轴维度不在第 0 维时 `moveaxis` 到最前；更高维展平成 `(n_points, n_series)`。
5. 轴严格递减时翻转轴和数据。
6. 没有可用轴时用 `arange(n_points)`。
7. 单位来自 dataset 的 `units` / `unit` 属性；`nanometer` → `nm`，
   `wavenumber`/`cm^-1` → `cm-1`。

`metadata` 记录 XML 路径、HDF5 路径、选中的 x/y dataset 名、根属性与每个
dataset 的属性，方便排查启发式选择。

## 可选依赖

- `h5py>=3.8`，通过 `spectra-io-fgi-hdf5-xml[hdf5]` 安装。
- 缺失时抛 `MissingExtraError`（`extra="hdf5"`，`package="h5py"`），不会抛
  `ImportError`。

## 已知缺口

- 只实现了 `<FGIMeasurement>` + `<DataReference>` + `<Metadata>` 的窄子集；
  真实 FGI schema 的更复杂字段未映射。
- 一对 XML 假定只引用一个 HDF5；多测量引用未实现。
- 未验证真实 FGI 导出；测试全部基于合成 XML+HDF5。
- 只读，不写。
- HDF5 内部的外部链接/虚拟 dataset 未解析。
