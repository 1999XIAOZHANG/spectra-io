# OpenSpecy `.rds`（R 序列化）

## 状态

- 插件：`spectra-io-openspecy-rds`
- 格式键：`openspecy-rds`
- 扩展名：`.rds`、`.RDS`
- 读：OpenSpecy 光谱对象（`wavenumber` / `spectra` / `metadata` 三段式列表），
  以及带 wavenumber 列的 data.frame
- 写：不支持
- 状态：experimental；优先覆盖只读场景
- 验证：手写 R 序列化样本；用 MIT `rdata` 1.0 独立解析同一批样本对拍
  （v2/v3 头、gzip/bzip2/xz、data.table 属性、REFSXP 符号引用、ALTREP 紧凑序列）。
  另外用 OpenSpecy 包自带的 `inst/extdata/raman_hdpe.rds`（R 4.3.3 写出、gzip、
  单光谱矩阵）做真实文件对拍：轴 301.04–3198.12 cm⁻¹、964 个点、强度与 `rdata`
  完全一致；该样本不入库，本地回归走 `SPECTRA_IO_LOCAL_FIXTURES`。
  多光谱库级 `.rds`（59k 光谱，需从 AWS 下载）尚未实测

## 容器结构

`saveRDS()` 写出的文件是一个单对象序列化流，没有文件名信息，因此本插件要求
`.rds` 后缀，并在 detector 里解压文件头核对序列化头，避免把普通 gzip 文件当成
光谱数据。

1. 可选压缩包装（`saveRDS(compress=)` 的默认值是 gzip）：
   - gzip：`1f 8b`（默认，也是 OpenSpecy 最常见的形式）
   - bzip2：`42 5a 68`（`BZh`）
   - xz：`fd 37 7a 58 5a 00`
   - 无压缩：直接以序列化头开始
2. 序列化头：`X\n` 表示 XDR（大端），`B\n` 表示写入方本机字节序。
   `A\n` 是 ASCII 序列化，明确不支持。
3. 版本块：3 个 32 位整数（序列化格式版本、写入方 R 版本、最低读取方 R 版本）。
   版本 3 在版本块之后多一个“本机编码名”的长度前缀字符串（例如 `UTF-8`）。
4. SEXP 流：每个对象以一个 32 位 flags 整数开始：
   - 低 8 位是 `SEXPTYPE`；
   - bit 9 为 object 位，bit 10 表示带属性，bit 11 表示 pairlist 带 tag；
   - bit 13-14 是 CHARSXP 的编码级别（native / UTF-8 / Latin-1 / bytes）。
   - `REFSXP`（255）把引用下标打包进高位：`flags >> 8`，为 0 时再读一个整数。

版本 3 的引用表按流中出现顺序记录符号、环境、外部指针等对象；属性名重复出现时
会变成 `REFSXP`。版本 2 没有引用表，也没有编码名。

### OpenSpecy 对象布局

OpenSpecy 把一条或多条光谱保存成三元素列表：

| 组件 | 类型 | 含义 |
|---|---|---|
| `wavenumber` | numeric 向量 | 每一行的波数，长度等于 `spectra` 的行数 |
| `spectra` | `data.table` / matrix | 每一列是一条光谱的强度 |
| `metadata` | `data.table` | 每一行对应 `spectra` 的一列 |

- `spectra` 与 `metadata` 的 `class` 通常是 `c("data.table", "data.frame")`；
  `data.table` 会带一个 `.internal.selfref` 外部指针属性，读取时跳过。
- 顶层列表的 `class` 是 `OpenSpecy`，`names` 是上面三个组件名。
- 若某条光谱的说明挂在列属性上（`attr(spectra$col, "...")`），本插件把标量属性
  收进 `openspecy.column_attributes`。
- 也接受“只有 `wavenumber` + 其它数值列”的普通 data.frame，作为兼容路径。

## 覆盖的 SEXP 类型

| 类型码 | 名称 | 处理 |
|---|---|---|
| 254 / 0 | NILVALUE / NILSXP | 返回空 |
| 1 | SYMSXP | 读符号名并加入引用表 |
| 2 / 3 / 5 / 6 / 17 | LISTSXP / CLOSXP / PROMSXP / LANGSXP / DOTSXP | 按 pairlist 迭代读取（属性→tag→car），保留结构但不解释 |
| 4 | ENVSXP | 读 locked、enclosure、frame、hashtab、属性后跳过 |
| 7 / 8 | SPECIALSXP / BUILTINSXP | 读内建函数名后跳过 |
| 9 | CHARSXP | 按编码级别解码；长度 -1 视为 `NA_character_` |
| 10 / 13 | LGLSXP / INTSXP | 转 float64，`NA` 变 `NaN` |
| 14 | REALSXP | float64 |
| 15 | CPLXSXP | complex128，仅解析不进入 Dataset |
| 16 | STRSXP | 字符串列表 |
| 19 / 20 | VECSXP / EXPRSXP | 列表 |
| 22 | EXTPTRSXP | 读 protected / tag 后跳过（`data.table` 的 selfref） |
| 23 | WEAKREFSXP | 跳过 |
| 24 | RAWSXP | uint8 数组 |
| 25 | S4SXP | 跳过 |
| 238 | ALTREP | 只展开 `compact_intseq` / `compact_realseq`（状态为“长度、首值、步长”） |
| 247 / 248 / 249 | PERSISTSXP / PACKAGESXP / NAMESPACESXP | 读名字后跳过，并加入引用表 |
| 255 | REFSXP | 查引用表 |
| 241 / 242 / 250 / 251 / 252 / 253 | 特殊环境与缺失值标记 | 返回占位节点 |
| 30 / 31 / 99 等 | NEWSXP / FREESXP / FUNSXP 等 | 报 `FormatError`（不支持的类型码） |

## 轴与序列规则

1. 优先按 `wavenumber` 组件取轴；data.frame 路径按
   `wavenumber`、`wavelength`、`raman_shift`、`x`、`axis` 等名字匹配。
2. `spectra` 是 matrix 时按 R 的列优先顺序 `reshape(order="F")` 还原，并读取
   `dimnames[[2]]` 作为序列名；是列表时按列名取，非数值列记入
   `openspecy.skipped_columns`。
3. 轴严格递减时整体翻转（OpenSpecy 的 (FT)IR 库常以递减波数保存），保证
   `Axis.is_increasing()`；轴无序时按稳定排序重排。
4. 只有一条光谱时 `y` 退回一维。

## metadata 键

| 键 | 含义 |
|---|---|
| `rds.compression` | `gzip` / `bzip2` / `xz` / `none` |
| `rds.serialization_version` | 2 或 3 |
| `rds.writer_version` / `rds.min_reader_version` | 写入方 / 最低读取方 R 版本 |
| `rds.native_encoding` | 版本 3 的编码名（版本 2 不写） |
| `rds.object_class` | 顶层对象的 `class` |
| `openspecy.variant` | `openspecy-object` 或 `data-frame` |
| `openspecy.wavenumber_column` | 轴列名 |
| `openspecy.series_names` | 光谱列名，顺序与 `y` 一致 |
| `openspecy.metadata` | `metadata` 组件按列展开的普通值（字符串/浮点/`None`） |
| `openspecy.column_attributes` | 单列上的标量属性 |
| `openspecy.skipped_columns` | 被忽略的非数值列 |

## 已知缺口

- 不支持 ASCII 序列化（`A\n`），会提示用 `saveRDS(..., ascii = FALSE)`。
- 只展开 `compact_intseq` / `compact_realseq` 两种 ALTREP；
  `deferred_string`、`wrap_*`、`mmap` 等会报错。
- 环境、闭包、S4、弱引用、外部指针只跳过不解释；复杂对象（模型等）不作为光谱读取。
- 复数与 raw 列可以解析，但不会进入 Dataset；data.frame 路径只接受数值列。
- `metadata` 里的 factor 列按整数码输出，不映射 `levels`；逻辑列按 0/1 输出。
- 长向量上限 5000 万元素、字符串上限 64 MiB、嵌套上限 64 层，用于防止损坏或
  恶意流。
- detector 要求 `.rds` 后缀；把 OpenSpecy 文件改名成 `.bin` 时不会被自动识别。
  `.rds` 是通用 R 序列化后缀，因此插件按“内容 + 后缀”而不是单一 magic 识别。
- 真实文件只验证了 OpenSpecy 的单光谱矩阵样本（`raman_hdpe.rds`）；库级多光谱
  对象、老版本 R 写出的版本 2 文件、以及带列属性的导出仍待复核。
- 只读：不写 `.rds`，也不改写 OpenSpecy 对象。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| RDS 头 `X\n` / `B\n` / `A\n`、3 个版本整数、版本 3 编码名 | R Internals（Serialization Formats）与 R `serialize.c` 公开格式 | 文档事实 | verified（合成样本 + `rdata` 对拍） |
| SEXP flags、类型码、REFSXP 下标打包、pairlist 迭代布局 | 同上 | 文档事实 | verified（合成样本 + `rdata` 对拍） |
| ALTREP 紧凑序列状态为“长度、首值、步长” | R `altclasses.c` 公开格式 | 文档事实 | verified（合成样本 + `rdata` 对拍） |
| OpenSpecy 三段式对象与 `data.table` 属性 | OpenSpecy 包文档（SOP 与参考手册） | 文档事实 | 结构 verified；真实文件待复核 |
| 读取实现 | 本仓库原创，纯标准库 + numpy | MIT | — |

未复制任何 GPL/AGPL 代码，也没有引入厂商样本。测试样本由
`tools/fixtures-gen/src/fixtures_gen/openspecy_rds.py` 手工构造。
