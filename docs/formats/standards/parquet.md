# Parquet 光谱表

## 状态

- 插件：`spectra-io-parquet`
- 格式键：`parquet`
- 扩展名：`.parquet`、`.pq`
- 读：一个数值列作自变量，其余数值列作光谱
- 写：不支持
- 可选依赖：`pyarrow>=14`，通过 `spectra-io-parquet[parquet]` 安装
- 验证：合成样本（pyarrow 生成）；真实 NIRS Parquet 导出尚未交叉验证

## 检测

- 文件头 4 字节 `PAR1` 是格式 magic，直接写入插件 `magic`；带其他后缀的
  Parquet 文件同样能被识别。
- detector 额外要求后缀属于 `.parquet`/`.pq` 且头部为 `PAR1`，让内容证据与
  扩展名证据一致，避免被通用文本 detector 抢走。
- 文件尾部也应有 `PAR1`，但 sniff 只读头部（探测窗口，默认 64 KiB），尾部校验交由
  pyarrow 在读取时完成。

## 读取规则

1. `pyarrow.parquet.ParquetFile` 读取整张表。
2. 只保留整数与浮点列；其余列（字符串、二进制、嵌套）跳过；整列 NaN 跳过。
3. 自变量列选择：
   - 列名命中 `wavelength`/`wavenumber`/`x`/`cm-1` 等；
   - 或 schema metadata 中该列带可识别的单位键（`<列名>.units` 等）；
   - 否则第一列。
4. 其余数值列按 schema 顺序堆叠为 `y`；单列输出 1D。
5. 轴严格递减时翻转轴与数据。
6. metadata 记录列名、系列列名、轴列名、行数、`created_by` 与 schema metadata。

## 已知缺口

- 只读单个 row group 视图（`read()` 全表）；大文件的内存布局未优化，无列裁剪。
- 嵌套类型、字典编码的字符串列、timestamp 列不参与数值选择。
- 多表/多文件数据集（数据集目录）未支持。
- 不写 Parquet。
- `pyarrow` 缺失时抛 `MissingExtraError`（`extra="parquet"`，`package="pyarrow"`）。
- 真实仪器/管线导出的 Parquet 尚未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `PAR1` 头尾 magic、列式布局、schema metadata | Apache Parquet 格式规范（公开文档） | 文档事实 | verified（合成样本） |
| 读取实现依赖 | pyarrow | Apache-2.0 | — |

未复制 pyarrow 代码；它是可选运行时依赖。
