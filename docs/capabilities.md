# 能力清单：到底能解析哪些文件

按格式逐个列出**实际实现范围**、**明确不支持的部分**和**验证依据**。
支持矩阵（按插件）见 [formats/README.md](formats/README.md)。

验证依据分三档，判据见 [tests/corpus/README.md](../tests/corpus/README.md)：

- **合成样本（L1）**：按规格逐字节构造，测试覆盖全部代码路径；没有用真实仪器文件验证过。
- **真实样本（L2）**：用真实、可合法再分发的文件验证过，关键字段在
  `tests/conformance/test_corpus_l2.py` 中断言。目前 4 个格式属于这一档：
  轴优先光谱表格（2 个真实文件：ATR-FTIR 两列 CSV、XPS 三列 TXT）、NetCDF
  （真实 NetCDF-4 文件，需要 `h5py`，缺依赖时该断言 skip）、Raman Open Database、
  Bruker TopSpin（目录型数据集）。厂商私有文件仍只用
  `SPECTRA_IO_LOCAL_FIXTURES` 在本地验证。
- **L3**：在 L2 之上还要求多来源真实文件或与厂商软件／论文数值对拍，且异常路径有真实
  文件覆盖、默认路由无不稳定项。目前没有格式达到。

每个格式当前处于哪一档，以 [formats/evidence.json](formats/evidence.json) 为准；
本表与它不一致时，以后者为准。

## 汇总

| 格式 | 扩展名 | 读 | 写 | 变体覆盖 | 验证 |
|---|---|---|---|---|---|
| JCAMP-DX | .jdx .dx | ✅ | ✅ | XY（多块）、NTUPLES `(X++(R..R))` | 真实样本（Bruker TopSpin NTUPLES） |
| CSV/TSV | .csv .tsv .txt | ✅ | ✅ | 逗号/制表符/分号/空格 | 合成样本 |
| NumPy | .npy | ✅ | ✅ | v1/v2/v3，一维与二维 | 合成样本 |
| Agilent UV-Probe | .kin | ✅ | — | OLE2，多数据集 | 合成样本 |
| Agilent ChemStation | .ch .uv；`.D/` 目录 | ✅ | — | 179/181、130/30、131、目录多通道 | 合成样本 |
| 轴优先光谱表格 | .csv .tsv .txt .dat .asc .spt .spu | ✅ | — | 通用，前言+表头+数值区 | 真实样本（2 个文件） |
| Spectral Evolution | .sed | ✅ | — | key:value 头 + Data: 表 | 合成样本 |
| Consumer Physics SCiO | .csv | ✅ | — | band 导出 / developer 导出 | 合成样本 |
| Bruker OPUS DPT | .dpt | ✅ | — | 两列 ASCII 文本导出 | 合成样本 |
| EMSA/MAS MSA | .msa | ✅ | — | ISO 22029，XY 与仅 Y 两种数据 | 合成样本 |
| Avantes ASCII | .ttt .trt .tit .tat .irr .txt | ✅ | — | Wave 表 / 两列 IRR | 合成样本 |
| Horiba LabSpec | .txt .dat | ✅ | — | 两列 / 逐谱行 / 地图行 三种布局 | 合成样本 |
| USGS AREF | .txt .asc | ✅ | — | 单列反射率（索引轴） | 合成样本 |
| Shimadzu UVProbe | .txt | ✅ | — | Spectrum Data 标题 + 轴优先表 | 合成样本 |
| ENVI 光谱库 | .sli + .hdr | ✅ | — | 文本头 + float32 载荷，9 种数据类型 | 合成样本 |
| Bruker OPUS | .0–.9 | ✅ | — | 常规块 + 多块 role（sample/background/interferogram） | 合成样本 |
| Thermo GRAMS | .spc .spn | ✅ | ✅ | 0x4B / 0x4C / 0x4D | 合成样本 |
| Thermo OMNIC | .spa .spg .srs .srsx | ✅ | — | 单谱 / 光谱组 / 时间序列 | 合成样本 |
| PerkinElmer | .sp | ✅ | — | 二进制 PEPE + ASCII PEDS | 合成样本 |
| JASCO | .jws | ✅ | — | 单通道 / 多通道 / 迷你流容器 | 合成样本 |
| Renishaw WDF | .wdf | ✅ | — | 单谱 / 多谱 | 合成样本 |
| MATLAB MAT v5/v7/v7.3 | .mat .MAT | ✅ | — | numeric 数组、压缩元素、v7.3 HDF5 路由 | 合成样本 |
| RData | .rdata .RData .rda | ✅ | — | numeric 向量/矩阵/data.frame | 合成样本 |
| HDF5 | .h5 .hdf5 .hdf .he5 | ✅ | — | 通用数值块 + 一维轴，offset 0/512 | 合成样本 |
| NeXus | .nxs .h5 .hdf5（`NX_class`） | ✅ | — | 通用 NXentry→NXdata，`@signal`/`@axes`/`@units` | 合成样本 |
| NetCDF classic / NC4 | .nc .nc4 .cdf .netcdf | ✅ | — | CDF-1/2/5 标准库解析，NC4 走 h5py | 真实样本（真实 NetCDF-4） |
| Parquet | .parquet .pq | ✅ | — | 数值列选轴，其余数值列为谱 | 合成样本 |
| BUCHI NIRCal | .nir | ✅ | — | 光谱块 + 文本波数 | 合成样本 |
| ASD FieldSpec | .asd .ASD | ✅ | — | rev 1/6/7/8 + 内嵌校准 | 合成样本 |
| Excel XLSX | .xlsx .xlsm | ✅ | — | 活动工作表数值列 | 合成样本 |
| Princeton TriVista TVF | .tvf | ✅ | — | 单谱 / 多帧时间序列 / 降序轴 | 合成样本 |
| Raman Open Database | .rod .txt | ✅ | — | CIF 2.0 单谱 loop | 真实样本（1 个文件） |
| OpenSpecy `.rds` | .rds .RDS | ✅ | — | OpenSpecy 三段式列表 / data.frame | 合成样本 |
| Allotrope ASM JSON | .asm.json .json | — | ✅ | 分光光度 ASM 信封，每系列一条 measurement | 合成样本 |
| Allotrope ADF | .adf | ✅ | — | HDF5 data-cube 子集 | 合成样本 |
| DigitalSurf SUR / PRO | .sur .pro | ✅ | — | 光谱/高光谱/轮廓/表面对象 | 合成样本 |
| FGI XML + HDF5 | .xml + .h5/.hdf5 | ✅ | — | XML sidecar + HDF5 payload | 合成样本 |
| Hamamatsu HPD-TA IMG | .img | ✅ | — | ITEX 二维时间分辨 | 合成样本 |
| AnIML XML | .animl | ✅ | — | 单谱 / 共享轴多谱 / 异轴多谱 | 合成样本 |
| mzML (MS1) | .mzml | ✅ | — | MS1 base64+zlib，32/64 位浮点 | 合成样本 |
| FOSS WinISI 文本 | .txt .csv | ✅ | — | 文本矩阵 / 宽 CSV | 合成样本 |
| 光谱矩阵导出 | .csv .txt | ✅ | — | 3 种宽矩阵布局 | 合成样本 |
| VIAVI MicroNIR CSV | .csv | ✅ | — | MicroNIR CSV 矩阵 | 合成样本 |
| SVC / GER SIG | .sig | ✅ | — | 6 种导出布局 | 合成样本 |
| Si-Ware NeoSpectra | .csv | ✅ | — | 轴优先 / 宽矩阵 | 合成样本 |
| Metrohm Vision | .csv | ✅ | — | Vision Air CSV | 合成样本 |
| Felix F-750 | .csv | ✅ | — | DataViewer 宽 absorbance | 合成样本 |
| Si-Ware API | .json .csv | ✅ | — | 单测量 JSON + 伴随 CSV | 合成样本 |
| MFR 太阳光度计 | .out .csv | ✅ | — | MFR-7 固定通道 | 合成样本 |
| Microtops 太阳光度计 | .txt .csv .lev10 .lev15 .lev20 | ✅ | — | AOT + AERONET MAN | 合成样本 |
| Unscrambler CSV | .csv | ✅ | — | CSV 导出 | 合成样本 |
| Ocean Optics 文本 | .txt .csv .jaz .jazirrad .transmission | ✅ | — | 5 类文本布局 | 真实样本（1 个文件） |
| Avantes 二进制 | .trm .abs .roh .drk .ref .raw8 ... | ✅ | — | AvaSoft 6/7/8（含少通道变体） | 合成样本 |
| FOSS WinISI 原生 | .nir .cal | ✅ | — | .nir/.cal + targets | 合成样本 |
| FOSS NSAS DA/CN | .da (.cn) | ✅ | — | 4 种观测几何 | 合成样本 |
| PP Systems UniSpec | .spt .spu | ✅ | — | SC / DC | 合成样本 |
| Ocean Optics ProcSpec | .procspec | ✅ | — | ZIP + XML | 外部语料（仅清单登记） |
| Shimadzu UVProbe 原生 | .spc | ✅ | — | OLE2 + flat | 合成样本 |
| Horiba LabSpec 6 L6M | .l6m | ✅ | — | 单一 map 布局 | 合成样本 |
| ENVI 立方体 | .img .lan（.dat 按二进制探测） | ✅ | — | BSQ/BIL/BIP，data type 1–5/12，大小端 | 合成样本 |
| ERDAS LAN | .lan | ✅ | — | HEAD74 + 128 字节头，uint16 BIL | 合成样本 |
| Bruker BRML | .brml | ✅ | — | ZIP + RawData*.xml / 单 XML 文本 / 单 XML base64 | 合成样本 |
| Bruker AXS RAW v4 | .raw（`RAW4.00` 魔数） | ✅ | — | 段链 range 头，单轴 θ–2θ；v1–v3 明确拒绝 | 合成样本 |
| Varian/Agilent Cary | .dsw .bsw | ✅ | — | 单谱 / 批谱，递减扫描归一 | 合成样本 |
| XRD ASCII | .xy .xye .ras .uxd | ✅ | — | 两列/三列、Rigaku`.ras` 双块、DIFFRAC `.uxd` | 合成样本 |
| PANalytical XRDML | .xrdml | ✅ | — | 命名空间剥离，多扫描多 Signal | 合成样本 |
| Rigaku SmartLab RASX | .rasx（ZIP） | ✅ | — | `root.xml` + `Data*/Profile*.txt`；衰减列保留不应用 | 合成样本 |
| VAMAS / ISO 14976 | .vms | ✅ | — | REGULAR / IRREGULAR，包含/排除列表，按块拆区 | 合成样本 |
| SPECS SpecsLab 2 XML | .xml（内容三元组） | ✅ | — | CORBA XMLSerializer2 值树，每区域一条 Signal | 合成样本 |
| Bruker BES3T / ESP | .par（`.DSC` 按内容） | ✅ | — | `.DSC`+`.DTA`、`.par`+`.spc` 成对 | 合成样本 |
| Bruker TopSpin | `.d/` 目录 | ✅ | — | acqus/procs，处理后谱 + `fid` | 真实样本（目录数据集） |
| Agilent/Varian NMR | `.fid/` 目录 | ✅ | — | `fid` + `procpar`，浮点/int32/int16 | 合成样本 |
| JEOL Delta JDF | .jdf（`JEOL.NMR`） | ✅ | — | 1D 时域 FID，Real/Complex/Real_Complex | 合成样本 + 本地真实文件抽查 |
| VIAVI MicroNIR `.sam` | .sam | ✅ | — | 125 通道 absorbance + 128 原生像素 | 合成样本 + header 反向工程 |

## 逐格式明细

### JCAMP-DX（`spectra-io-jcamp-dx`）

- **读**：`XYDATA=XY`（一个文件多块即多序列）、`XYPOINTS` 范围、`XUNITS`/`YUNITS`、
  `XFACTOR`/`YFACTOR`/`XOFFSET`/`YOFFSET`、`TITLE`/`DATATYPE`；
  未识别的 `##XXX=` 记录原样保留在 metadata。
- **读 NTUPLES**：`DATA TABLE= (X++(R..R))`（Bruker TopSpin 1D NMR 导出），
  Y 为 ASDF 压缩（SQZ 绝对值 / DIF 差分），每页一条序列，轴 = X 列 × `FACTOR`。
- **写**：XY 编码，多序列各写一块并附 `XYPOINTS` 范围；写出 `XUNITS`/`YUNITS`/`TITLE`/`##END`；
  浮点用 `repr` 级精度，float64 无损往返。
- **不支持**：`XYXY`、`XYM`（多路复用）、`XYIR`（红外）编码；`XINCR`/`YINCR` 增量编码；
  `DUP` 压缩与 NTUPLES 的其它表形态（2D NMR 分页、`(XY..XY)` 谱系列、同表多因变量）。
  遇到这些编码抛明确错误（带行号），不猜着解析。

### CSV/TSV（`spectra-io-csv`）

- **读**：首行表头；列名 `x`/`wavenumber`/`wavelength`/`nm`… 识别为 X 轴，其余数值列各成一条序列；
  分隔符自动嗅探；空单元格读作 NaN；没有可识别 X 列时用点序号。
- **写**：首列 x，其余 y0/y1/…；repr 精度。
- **定位**：这是框架的**通用交换格式**——任何格式都能转成它，任何格式都能从它转出。

### NumPy .npy（`spectra-io-npy`）

- **读**：`\x93NUMPY` 魔数、版本 1/2/3、长度前缀的头部（Python 字面量，安全解析）、
  `descr`/`fortran_order`/`shape`；数据按 `dtype` 解析。
- **写出**：float64，头部长度按 numpy 约定（含填充与换行），数据 64 字节对齐。
- **映射**：一维数组 → 一条谱（X 为点序号）；二维数组 → 每行一条谱。

### Agilent UV-Probe .kin（`spectra-io-agilent-uvprobe`）

- **读**：OLE2 复合文档（用 core 的 `spectra_io.ole`，支持嵌套存储与迷你流）。
  数据集路径形如 `DataStorage<K>/DataSetGroup/DataSet<J>/DataSpectrumStorage/Data/`；
  `X Data.1`/`Y Data.1` 是 float64 数组，`Data Header.1` 是 u32 点数 + u32 测量模式
  （1=透过率 %、2=吸光度、4=反射率 %）。X 为波长（nm），读取时按升序排列。
- **元数据**：`DataSetHeaderInfo`、`DataSetHistory` 的可读部分。
- **不支持**：写出；`MethodStorage/PageTextsN` 方法元数据；.NET 序列化结构的完整解码。

### Agilent ChemStation / OpenLab（`spectra-io-agilent-chemstation`）

- **读**：`.ch` 色谱通道 179/181（`0x1800` 头 + 小端 float64，`y = raw × scaling`）与
  130/30（`0x1800` 头 + 大端分段 delta，段内 `0x8000` 重置基准值）；`.uv` DAD 光谱 131
  （`0x1000` 头 + 每保留时间一个 22 字节段，波长 = `low/20 … high/20`，读成
  `(n_wavelength, n_time)` 二维信号）；`.D/` 目录顶层每个 `.ch`/`.uv` 一条 Signal。
  保留时间轴单位 `min`，波长 `nm`。
- **嗅探**：三重命中才认领——类型号（`0x146`）、类型名（`0x15B`）与窗口内至少一个厂商字段；
  只用固定偏移字段（均远小于探测窗口，1.5.0 起 `HEAD_BYTES` 默认 64 KiB），
  长度门槛由 reader 用 `Path.stat().st_size` 判断。
  目录要求后缀 `.d` 且顶层至少一个 `.ch`/`.uv`，`.d` 不写进文件扩展名；
  出现 `acqus`/`procpar` 时让给 NMR。
- **时间轴与缩放**：`.ch` 用头部首/末 RT（毫秒）线性展开成 `min`，首末不可用时退化为
  点序号轴。`.uv` 段头的时间是毫秒计数，头部没有声明单位的字段；reader 在「≥2 段、非负、
  严格递增、末段 ≤ 24 h」四条同时成立时按 `raw / 60000` 换成 `min`
  （`metadata["vendor"]` 写 `time_unit="min"`、`time_scale_source="csv_cross_check"`），
  否则保留原始整数并标 `time_unit_unverified`。
  `.uv` 的 scaling 字段不在头部（`0x127C` 落在 `0x1000` 之后的数据体内），
  因此数值按原样使用，记 `scaling_source="not_in_header"`。
- **不支持**：`.ch` 类型 8/81（明确 `FormatError` 并建议导出 CSV/JCAMP）、`.ms`/MassHunter；
  `.dx`（OpenLab CDS 2.x ZIP）没有读取路径——该后缀目前列在 JCAMP-DX 的扩展名里，
  所以 `.dx` ZIP 会被 JCAMP-DX 按扩展名认领、以缺 `##XYDATA` 的 `FormatError` 收场，
  不是本插件的专用拒绝；空 `.D/`、只有 `.ms` 的 `.D/` 与 Bruker `.d/` 均不认领。
  仅合成样本，`experimental=True`。

### 轴优先光谱表格（`spectra-io-spectral-table`）

- **读**：可选前言（注释行或 `key: value` 元数据）、一行表头（首列是轴）、数值区。
  轴单位从表头后缀（`_nm`/`_um`/`_cm-1`）或 `X Units` 类元数据推断。
  分隔符自动嗅探（逗号/制表符/空白）；非数值行跳过并记进 metadata。
- **定位**：厂商中立的通用读取器，Si-Ware、PP Systems、JASCO、Shimadzu、
  ENVI/ECOSTRESS、USGS、WiTec 等厂商的文本导出都能走这里。
- **按内容识别**：靠 `First Column: X`、轴名表头等特征抢在通用 CSV 之前被选中。

### Spectral Evolution .sed（`spectra-io-spectral-evolution-sed`）

- **读**：`key: value` 头 → `Data:` 行 → 列名行（首列 `Wvl`）→ 每点一行。
  列语义按名字推断（`Reflect. %` → reflectance，`DN` → raw counts）。

### Consumer Physics SCiO（`spectra-io-scio`）

- **读**：band 导出（≥32 个 `band<波长>` 列，每行一条谱）与 developer 导出
  （`num_wavelengths`/`wavelengths_start` 标记，`spectrum_*`/`wr_raw_*`/`sample_raw_*` 分组）。
- **按内容识别**：同为 .csv，靠内容与通用 CSV 区分。

### Bruker OPUS（`spectra-io-bruker-opus`）

- **读**：24 字节文件头（魔数 `0A0AFEFE`、版本、目录起点、目录容量、块数）；
  12 字节目录项（类型位域、长度按 32 位字计、绝对偏移）；参数块（3 字节键 + 类型 + 长度 + 值）；
  数据块为裸 float32 小端。
- **正确性要点**：元素个数取 data-status 的 `NPT`（不是块长度，常多一个 0.0 尾值）；
  `y = CSF × raw[:NPT]`；数据块与 data-status 按类型位域配对，同类型多份时用 `MNY`/`MXY` 数值校验；
  **按目录定位，不顺序扫描**（块之间有旧数据空洞）。
- **X 轴**：文件不存 X 轴，用 `linspace(FXV, LXV, NPT)` 重建；单位取 `DXU`（WN/MI/LGW/PNT）；
  波数常为递减，已规范为升序并在 metadata 记 `x.reversed`。
- **元数据**：仪器/采集/光学/FT/样品来源参数、History 文本、块清单。
- **不支持**：`.dpt` 文本导出格式（缺少权威规格）；
  Compact 数据块（`pos5==4`）；3D 数据系列块（`pos5==2`）；报告块。

### Bruker OPUS DPT（`spectra-io-bruker-dpt`）

- **读**：纯文本两列，先把 `,` 替换成空格再按空白切分，每行只取前两个 token；第三列及以后丢弃。
  X 轴固定为 `cm-1`/`wavenumber`（不从文件读取单位或标题），信号名硬编码 `dpt.signal=absorbance`；
  X 递减时 X 与 Y 一并反转并写 `x.reversed`，非空无效行的条数记 `dpt.skipped_lines`。
- **嗅探**：后缀非空且不是 `.dpt` 时直接拒绝；后缀符合后还要求前 20 行里至少 3 行能解析出两个数字。
- **不支持**：标题、日期、仪器、样品名等前言键值不解析（只当无效行计数）；不校验 X 是否等间距；
  无写出。字节级约定无权威规格，仅有合成样本。

### EMSA/MAS MSA（`spectra-io-emsa-msa`）

- **读**：`#KEY: value` 头部加 `#SPECTRUM`…`#ENDOFDATA` 数据区；数据区按 `,`、`;`、制表符、空白切分，
  `DATATYPE: XY` 取前两列作 x/y，`DATATYPE: Y` 时丢弃文件里的 X 列、轴重算为 `0..n-1`。
  `#XUNITS` 作轴单位，`#YLABEL` 作信号名，重复出现的头部键另存 `msa.<键>.all` 列表；递减轴反转。
- **嗅探**：头部大写后含 `#FORMAT` 才算命中，后缀非 `.msa` 时直接拒绝；但读取器本身不要求该键。
- **不支持**：ISO 22029 的 `#XPER`/`#YPER` 块压缩记录、多个 `#SPECTRUM` 段的拆分、`#NPOINTS` 校验；
  数据行遇第一个非数值 token 即静默截断；头部只按第一个 `:` 切分；无写出。

### Thermo GRAMS / Galactic SPC（`spectra-io-thermo-grams`）

- **读**：
  - 新格式 512 字节头全部字段（`ffirst`/`flast`/`fnpts`/`fnsub`/`fxtype`/`fytype`/`fztype`/
    `fdate`/`fcmnt`/`fcatxt`/`fmethod`/`fzinc`/`fwplanes`/`flogoff`…）；
  - 三个版本：`0x4B` 小端、`0x4C` 大端、`0x4D` 旧格式（256 字节头、32 位定点值两字交换）；
  - 子头 32 字节（`subexp`/`subtime`/`subnpts`/`subwlevel`…）；
  - 唯一目录 `SSFSTC`（每条 12 字节：位置/大小/时间）；
  - 日志块 `LOGSTC`（64 字节头，文本首个 NUL 终止）；
  - Y 值编码：IEEE float32（`fexp`=−128）、int32 定点 ×2^(exp−32)、int16 定点 ×2^(exp−16)（`TSPREC`）；
  - X 轴三种来源：均匀重建、`TXVALS` 显式数组、`TXYXYS` 逐子文件自带；
  - Z 轴：`TMULTI` 均匀（`fzinc`）或有序/随机（`subtime`）。
- **写**：`0x4B`（单谱与多谱）、float32、单位码、日期、轴标签、`XYPOINTS` 等价信息。
- **不支持**：W 平面（4D）映射；旧格式写出；`TXYXYS` 写出；日志块写出。

### Thermo OMNIC（`spectra-io-thermo-omnic`）

- **读**：
  - `.spa`：签名 `Spectral Data File\r\n`、原始文件名、采集时间戳（1899 纪元秒）、
    16 字节目录（键码 + 载荷偏移 + 长度）、谱头（点数/单位/首末 X/扫描数/ZPD…）、
    强度块（float32 小端）、用户注释、History。
  - `.spg`：自包含的光谱组，逐谱各有谱头与数据块，Z 轴为采集时间，谱标题来自 key 107。
  - `.srs`：时间序列，靠锚点特征串定位（数据头=锚点1−152、背景头=锚点2−152、数据区=锚点3+60），
    序列轴为分钟。`.srsx` 按同一签名与载荷读取，标注 `series_variant="srsx"`。
  - 容器按内容判定（`.spa` 单谱 / `.spg` 组 / 序列），扩展名不符只写
    `omnic.extension_mismatch`。
- **不支持**：写出；`ORGN`/`WMAP` 导航轴数值解码；`.srsx` 的独立签名未验证。

### PerkinElmer（`spectra-io-perkinelmer-sp`）

- **读**：
  - 二进制（`PEPE`）：40 字节定长描述 + 递归块树（u16 id + i32 len + 负载）；
    成员块覆盖 `ABSCISSA_RANGE`（首末 X）、`INTERVAL`（步长）、`NUM_POINTS`、
    `X/Y_AXIS_LABEL`、`FILE_TYPE`、`DATA`（f64 数组）、`NAME` 等；
    载荷类型码 `0x7515`/`0x7516`/`0x751D`/`0x7523`/`0x752B`/`0x752C` 等。
  - ASCII（PEDS）：`#GR` 段给单位/首值/步长/点数，`#DATA` 段给 x/y。
- **坐标**：X = `first_x + interval × i`（步长为 0 时退化为 linspace）。
- **不支持**：写出；事件标记块（35714）与历史块载荷解码；多数据集块文件。

### JASCO（`spectra-io-jasco-jws`）

- **读**：文件是 OLE2 复合文档，由项目自带的 OLE2 读取器解析（`ole.py`：
  文件头、DIFAT/FAT 链、目录项、迷你流 mini FAT 全支持，不依赖任何第三方包）。
  `DataInfo` 给通道数、每通道点数、首末 X；`Y-Data` 为 float32，**通道优先**切分；
  `BaseInfo` 给仪器路径（UTF-16BE）；`ModuleInfo`/`SampleInfo`/`UserInfo`/`MeasParam` 进 metadata。
- **单位**：按轴范围启发式（150–2500 判 nm，否则 cm⁻¹）——来自公开描述的启发式，未经厂商文档确认。
- **不支持**：写出；替代流布局（`Data`/`Header`/`XdataValue`）；通道语义的完整推断。

### Renishaw WDF（`spectra-io-renishaw-wdf`）

- **读**：`WDF1` 512 字节文件头（点数 0x3C、容量 0x40、光谱数 0x48、累加次数、x/y 尺寸、
  导航轴数量、应用名与版本、扫描类型、测量类型、激光波数、用户名、标题）；
  块链（16 字节块头：name[4] + uid + size）；`DATA` 为 float32 光谱，
  `XLST` 为 X 轴（数据类型码 + 单位码 + float32 数组），`YLST` 给 Y 单位。
- **单位**：X 轴单位码 1=cm⁻¹、2/3=nm、4=eV…；Y 轴单位码 16=counts。
- **多谱**：一次 DATA 块里连续存放多条光谱 → 2D 数据，序列轴为谱序号。
- **不支持**：写出；`ORGN` 导航轴（空间 X/Y/Z、采集时间）与 `WMAP` 地图描述符的数值解码；
  `WHTL` 白光图像像素。

### MATLAB MAT v5/v7/v7.3 + RData（`spectra-io-matlab`）

- **读**：MAT 128 字节头、端序、`miMATRIX`、numeric/char、`miCOMPRESSED`；
  RData `RDX2/RDX3` + XDR 的 numeric 向量、矩阵和 data.frame；
  MAT v7.3（HDF5）识别后路由到 `mat73.py`，`MATLAB_class` 与反向维度约定还原。
- **选择**：优先轴名 `wavelength`/`wavenumber`/`x`/`axis`；二维矩阵按轴长度转置；
  三维数组展平为 `(n_points, n_series)`；轴递减时翻转。
- **可选依赖**：MAT v7.3 需要 `h5py`，通过 `spectra-io-matlab[hdf5]` 安装。
- **不支持**：MATLAB `table`/`string`/`datetime`/`categorical`、复数 v7.3、sparse；
  RData 的 factor、S4、环境、闭包、ASCII 序列化；写出。

### HDF5（`spectra-io-hdf5`）

- **读**：HDF5 superblock（offset 0 或 512）、最大数值块 + 一维轴 dataset；
  3-D 块展平为 `(points, series)`；轴/单位属性映射。
- **可选依赖**：`h5py`，通过 `spectra-io-hdf5[hdf5]` 安装。
- **不支持**：soft/external link、virtual dataset、复合 dtype、DIMENSION_SCALE
  语义；多块同尺寸时主块选择是启发式。

### NeXus（`spectra-io-nexus`）

- **读**：HDF5 容器中的根 `NXentry` → 直接子组 `NXdata`；`@signal` 选信号，
  `@axes` 每维一项（支持相对、父级相对与绝对路径），`@units` 写单位；1D 与多维
  信号展平为 `(n_points, n_series)`，多个 entry/NXdata 成为多条 Signal。
- **可选依赖**：`h5py>=3.8`，通过 `spectra-io-nexus[hdf5]` 安装；缺失时抛
  `MissingExtraError(extra="hdf5")`。
- **检测限制**：detector 只拿到文件头（`HEAD_BYTES`，默认 64 KiB）与后缀，无法做完整
  `NX_class` 遍历；只用 `NX_class`/`NXentry` 标记预筛，权威判定在 reader。`.nxs`
  靠后缀稳定选中；`.h5`/`.hdf5` 的 `NXentry` 对象头落在 64 KiB 窗口内即可命中
  （1.5.0 起，原 4 KiB 窗口已放宽），超出窗口仍可能落到通用 `spectra-io-hdf5`。
- **不支持**：`@indices` 多轴映射、嵌套在中间组下的 NXdata、非一维轴、复数/字符串
  信号、空或标量信号、单个超过 512 MiB 的 dataset；仅合成 NXxas/NXmpes/NXxps 样本，
  `experimental=True`。

### NetCDF classic / NC4（`spectra-io-netcdf`）

- **读**：CDF-1/CDF-2/CDF-5 用标准库解析 header、record variable、`_FillValue`/
  `missing_value` → NaN、streaming numrecs 推断；NetCDF-4 是 HDF5，走 h5py
  dimension scale；轴单位与降序翻转。
- **可选依赖**：NetCDF-4 需要 `h5py`，通过 `spectra-io-netcdf[nc4]` 安装。
- **不支持**：`NC_STRING`、用户自定义类型、共享多块 dataset、写出。

### Parquet（`spectra-io-parquet`）

- **读**：`PAR1` 魔数 + 后缀；按列名或 schema metadata 找轴列，其余数值列作为谱；
  非数值列忽略；降序轴翻转。
- **可选依赖**：`pyarrow`，通过 `spectra-io-parquet[parquet]` 安装。
- **不支持**：dataset/partition 目录、列裁剪、嵌套/timestamp 列、写出。

### BUCHI NIRCal（`spectra-io-buchi-nircal`）

- **读**：`NIRCAL Project File`、`begin/end` float64 光谱块、`38/{` 光谱计数、
  `N Values` 文本波数。按块长度众数确定点数，按标记数确定光谱数。
- **不支持**：样本 ID、温度、增益、响应变量、校准模型等元数据；大端/压缩布局；
  写出。

### ASD FieldSpec（`spectra-io-asd`）

- **读**：`ASD`/`as2`…`as8`、481 字节公共头、484 偏移、目标光谱、白参考、
  rev ≥6 分类器/依赖变量跳过、rev ≥7 内嵌校准序列。
- **角色**：目标=`sample`，白参考=`reference`，校准=`reference` + `calibration_*` 名称。
- **不支持**：ASCII 导出、独立 `.cal`、分类器内容、rev 8 审计/签名、写出。

### Excel XLSX（`spectra-io-excel`）

- **读**：活动工作表的 x 列 + 多个数值 y 列；表头识别波长/波数/axis；整列非数值忽略；
  空值转 NaN。`openpyxl` 通过 `spectra-io-excel[xlsx]` extra 安装，缺失时给明确提示。
- **不支持**：多 sheet 选择、日期/公式/合并单元格、写出。

### Princeton TriVista TVF（`spectra-io-trivista-tvf`）

- **读**：VistaControl XML 的 `XmlMain/Documents/Document`；`Data` 帧按列堆叠，
  带 `TimeStamp` 时形成时间序列；`xDim` 的 `ValueArray` 提供采样轴与单位；
  `InfoSerialized` 的分组参数写入 `tvf.info`。
- **不支持**：二进制 `.tvb`、Step & Glue 子数据集展开、map/line scan 导航轴、
  完整 Hardware 树；仅合成样本。

### Raman Open Database（`spectra-io-raman-open-database`）

- **读**：CIF 2.0 文本，取第一个含 `_raman_spectrum.raman_shift` 与
  `_raman_spectrum.intensity` 的 `loop_`；引号值、分号文本块、注释与列对齐；
  矿物/化学式/设备/激光/测量条件写入 `rod.*` 与 `sample.*`。
- **不支持**：多个 `data_` 块、多个谱 loop、晶体学内容；位移单位按 cm⁻¹ 假定；
  仅合成样本与公开条目结构对照。

### OpenSpecy `.rds`（`spectra-io-openspecy-rds`）

- **读**：R `saveRDS()` 单对象流；支持 gzip/bzip2/xz/无压缩、XDR 与 native 字节序、
  版本 2/3 头；OpenSpecy 的 `wavenumber` / `spectra` / `metadata` 三段式列表，
  以及带 wavenumber 列的普通 data.frame；`data.table` 外部指针属性跳过。
- **验证**：只有合成样本（`formats/evidence.json` 记为 `synthetic`）；`tests/corpus/`
  里没有 `.rds` 文件、也没有对应的 PROVENANCE 记录，因此这一档不声称真实文件。
  本机若有真实文件，可放进 `SPECTRA_IO_LOCAL_FIXTURES` 做人工抽查，
  那条 `local_fixture` 测试默认 skip，结果不入库、不改变证据级别。
- **不支持**：ASCII `A\n` 序列化、部分 ALTREP、环境/闭包/S4/弱引用/外部指针语义、
  多光谱库级 `.rds`；detector 要求 `.rds`/`.RDS` 后缀。

### Allotrope ASM JSON（`spectra-io-allotrope-asm`）

- **写**：分光光度 ASM 信封，含 `$asm.manifest`、`$asm.tfl`、measurement/data system/
  sample/device 文档与 `spectrum data cube`；每个系列一条 measurement；
  `.asm.json` 与 `.json` 按扩展名选择，任意文件名可显式 `format="allotrope-asm"`。
- **不支持**：读取、其他技术类型、审计/签名块；字段名按公开词表手写，
  未与官方校验器对照。

### Allotrope ADF（`spectra-io-allotrope-adf`）

- **读**：`.adf` HDF5 容器；要求 `/data-cubes`、`/data-description`、`/data-package`、
  `/named-graphs` 四个顶层组，解码 data-cube 数值子集；RDF 只做存在性校验，不展开语义。
- **可选依赖**：`h5py`，通过 `spectra-io-allotrope-adf[hdf5]` 安装。
- **不支持**：data-package/audit/signature 内容、RDF 标题/组件类型/quantity kind、
  非 data-cube 技术；仅合成样本。

### DigitalSurf SUR / PRO（`spectra-io-digitalsurf`）

- **读**：`DIGITAL SURF` / `DSCOMPRESSED` 魔数、512 字节对象头、zlib 流目录；
  光谱、高光谱、轮廓与表面对象转成 Dataset。
- **不支持**：单位换算（如 mm→nm）、未支持对象类型抛 `FormatError`；仅合成样本，
  未用真实 MountainsMap 导出验证。

### FGI XML + HDF5（`spectra-io-fgi-hdf5-xml`）

- **读**：`.xml` 入口中的 `<FGIMeasurement>`、`<Metadata>` 与 `<DataReference path=...>`；
  相对/绝对路径解析 HDF5 载荷，元数据递归进 `fgi.xml.metadata`。
- **可选依赖**：`h5py`，通过 `spectra-io-fgi-hdf5-xml[hdf5]` 安装。
- **不支持**：完整 FGI schema、一个 XML 多个 HDF5 载荷、缺失载荷；仅合成样本。

### Hamamatsu HPD-TA IMG（`spectra-io-hamamatsu-img`）

- **读**：ITEX 64 字节固定头（`IM`）、注释块 `[Application]`/`HPD-TA`、文件类型
  0/2/3（8/16/32 位）、`#offset,count` 标定；二维时间分辨数据表示为 x/y 两维信号。
- **不支持**：压缩 file_type=1、多图/多通道展开、旧注释格式仅有像素轴；仅合成样本。

### AnIML XML（`spectra-io-animl`）

- **读**：`AnIML` 根下的 `SampleSet/Sample` 与 `Experiment/SeriesSet/Series`；
  `IndividualResults/ResultSet/Data` 的前两个数值数组作为 x/y；共享轴堆叠为二维信号，
  异轴拆成独立信号；`Float64/32`、`Int64/32` 数组与 `Unit`/`SIUnit` 标签。
- **不支持**：reference/derived 数组、审计/签名、多维数据立方体；仅合成样本。

### mzML MS1（`spectra-io-mzml`）

- **读**：`mzML`/`indexedmzML` 的 `spectrumList`，只取 `ms level=1`；base64+zlib
  解码，32/64 位浮点；`referenceableParamGroupRef` 展开；扫描起始时间由分钟转秒；
  共享 m/z 轴堆叠为二维信号，异轴拆成独立信号。
- **拒绝**：只有 MS2 及更高等级的文档抛 `KnownButRejectedError`，CLI 给出 `hint`；
  混合 MS1+MS2 文档读取 MS1 并跳过 MS2。
- **不支持**：色谱 `chromatogramList`、`.mzMLb` HDF5 容器；仅合成样本。

### FOSS WinISI 文本（`spectra-io-foss-winisi-text`）

- **读**：`Wavelengths:` 文本矩阵导出；带 metadata/targets 的宽 CSV 导出。
- **不支持**：原生 `.cal`/`.nir`（见 `spectra-io-foss-winisi`）、legacy NSAS `.DA`、`.eqa`；
  目标缺失值规则未实现。

### 光谱矩阵导出（`spectra-io-spectral-matrix`）

- **读**：`Wavelengths:` 块 + `p` 前缀表头；前言后的纯数值表头矩阵；
  Metrohm/VIAVI/NeoSpectra 的厂商矩阵切片走通用路径。
- **不支持**：只有目标的报告（故意抛 `FormatError`）；单一未分型 `sample` 信号。

### VIAVI MicroNIR CSV（`spectra-io-viavi-micronir-csv`）

- **读**：MicroNIR CSV 宽矩阵导出。
- **不支持**：MicroNIR `.xlsx`（Excel 插件）、原生 `.sam`、`.pri`。

### SVC / GER SIG（`spectra-io-svc-ger-sig`）

- **读**：Acer-PDA、laptop firmware、GER 3700 PDA、matched-overlap 头保留、
  HR-1024i field/resampled 轴范围，共 6 种导出布局。
- **不支持**：firmware ≥3.0 校验、逐探测器结构化设置、重叠区重算。

### Si-Ware NeoSpectra（`spectra-io-siware-neospectra`）

- **读**：轴优先 CSV；宽 OSSL CSV 矩阵。
- **不支持**：首行波长的 `.xlsx`（Excel 插件）、原生 Scanner 单测量导出。

### Metrohm Vision（`spectra-io-metrohm-vision`）

- **读**：Vision Air CSV 矩阵导出。
- **不支持**：原生 Vision 项目数据库、OMNIS NIR 导出、`.xlsx`（Excel 插件）。

### Felix F-750（`spectra-io-felix-f750`）

- **读**：F-750 DataViewer 宽 absorbance CSV。
- **不支持**：Raw-Spectra reflectance、Interpolated-Spectra 二阶导数、
  设备/SD 原生存储；不区分导出模式。

### Si-Ware API（`spectra-io-siware-api`）

- **读**：单测量 JSON；伴随的轴优先 CSV 流。
- **不支持**：真实凭证 API 响应校验、schema drift；非数值 prediction 忽略。

### MFR 太阳光度计（`spectra-io-mfr-sun-photometer`）

- **读**：MFR-7 `.OUT` 固定通道文本。
- **不支持**：ARM MFRSR NetCDF、MFR NetCDF。

### Microtops 太阳光度计（`spectra-io-microtops-sun-photometer`）

- **读**：Microtops AOT 文本/CSV；AERONET MAN ASCII（`.lev10/.lev15/.lev20`）。
- **不支持**：Microtops MAN NetCDF；共享轴无法按记录省略缺失通道；STD 仅存 metadata。

### Unscrambler CSV（`spectra-io-unscrambler`）

- **读**：The Unscrambler CSV 导出。
- **不支持**：原生 `.00D` revision 35 二进制、MATLAB VarLabels0/ObjLabels 导出、
  design/model 文件。

### Ocean Optics 文本（`spectra-io-ocean-optics-text`）

- **读**：SpectraSuite / OceanView 文本；OOIBase32 `Master.Transmission`；
  Jaz `.jaz/.JazIrrad` 的 W/D/R/S/P；CRAIC 两列文本（需要 banner）；
  特殊后缀的无表头两列文本。
- **不支持**：`.ProcSpec`（见 `spectra-io-ocean-optics-procspec`）、Ocean `.spc`、
  Ocean JCAMP `.jdx`（JCAMP 插件）。

### Avantes ASCII（`spectra-io-avantes-ascii`）

- **读**：两支布局——首格为 `wave` 的 wave 表（分隔符固定按 `;` → 制表符 → 空白选取），
  以及找不到 `wave` 表头时按逐行空白切分的两列 `.IRR` 轨迹。
  wave 表首列为 X、其余列按列堆叠（单列一维、多列二维），可选的单位行与表头前的 `key: value` 行进 metadata。
- **嗅探**：只看内容，前 40 行内首格（忽略大小写）等于 `wave` 即命中；命中分远高于扩展名，
  因此能压过通用 CSV/表格插件。
- **不支持**：多数据块、以注释符开头的段、带 `#` 指令的导出；两列分支遇前言行直接 `FormatError`；
  无 BOM 处理；数据行列数与表头不符直接报错；无写出。

### Avantes 二进制（`spectra-io-avantes-binary`）

- **读**：AvaSoft 6/7 processed `TRM/ABS`（scope+white+dark 三元组，或单通道变体）、
  raw `ROH/DRK/REF`；AvaSoft 8 单/多子文件容器（`AVS82/AVS84`，载荷向量数按声明长度）。
- **不支持**：legacy integration time、探测器温度、AvaSoft 8 SPC 日期偏移未验证，
  这些键显式记为 `None` + `avantes.unresolved_fields`；仅合成样本。

### FOSS WinISI 原生（`spectra-io-foss-winisi`）

- **读**：`0x380` 字节头、`ISIscan/NIRSystems` ASCII 标记、`NIRS DS` 型号；
  原生 `.nir` 光谱、`.cal` 光谱与 constituent targets；segment table 波长轴；
  删除块跳过。
- **不支持**：无尾部索引文件的 stride 回退会在 metadata 标记；仅合成样本。

### FOSS NSAS DA/CN（`spectra-io-foss-nsas-da`）

- **读**：四种观测几何（700/1050/1700/4200 点）；可选同 basename `.CN` targets；
  记录对齐与 padding 保留。
- **不支持**：3101 点 Vision 文件明确拒绝；仅四种观测几何。

### PP Systems UniSpec（`spectra-io-pp-systems-unispec`）

- **读**：UniSpec SC `.SPT` 通道；UniSpec DC `.SPU` 两通道；显式波长列 +
  preamble key/value 提示。
- **定位**：按内容优先于通用 `spectral-table`。

### Ocean Optics ProcSpec（`spectra-io-ocean-optics-procspec`）

- **读**：ZIP 容器 + `OOIVersion.txt` / `ps_*.xml`；`channelWavelengths`、
  `sourceSpectra`、`darkSpectrum`、`referenceSpectrum`、`processedPixels`；
  处理类型取 core processor 名称；SHA-512 签名状态。
- **不支持**：ASCII SpectraSuite/Jaz 导出（见 `spectra-io-ocean-optics-text`）。

### Shimadzu UVProbe 文本（`spectra-io-shimadzu-uvprobe`）

- **读**：解析委托 core 的 `parse_axis_first_table`；`Spectrum Data` 标题行原文写 `shimadzu.title`，
  其后是轴优先表——首格作轴名、其余数值列各成序列，单列降为一维、多列保持 `(点数, 序列数)`。
  轴单位取表头后缀或 `units` 类元数据，缺失时固定回退 `nm`。
- **嗅探**：头部（探测窗口，默认 64 KiB）内出现 `Spectrum Data` 子串（不区分大小写）即命中，
  与通用表格插件同为内容探测时靠 priority 抢先。
- **不支持**：共享解析器产出的前言元数据与被跳过的坏行都被丢弃，不留告警或计数；
  只认 `Spectrum Data` 一个字面标题（时间扫描、定量等导出不认领）；`.kin` 与原生 `.spc` 不在本插件；无写出。

### Shimadzu UVProbe 原生（`spectra-io-shimadzu-native`）

- **读**：OLE2 容器 `.spc` 的 UVProbe 数据集（降序 X 排序）；flat 仪器记录
  （`0x78` 字节头）。
- **不支持**：Galactic `.spc`（由 `spectra-io-thermo-grams` 处理）；
  flat record 模式 2/3 未分型。

### Horiba LabSpec 文本（`spectra-io-horiba-labspec`）

- **读**：`#key=value` 表头归一后进 `labspec.*`，数值区按固定顺序判定三种布局：两列、
  逐谱行（`series_rows`，形状 `(点数, 谱数)`）、地图行（`map_rows`，去掉前两个空间坐标）。
  轴优先多列逐点表与其它形状都不在分支内，直接 `FormatError`。
- **嗅探**：头部（探测窗口，默认 64 KiB）转小写后按 `#instrument=LabRAM`、`#acq. time` 配合 `#axis`/`#laser`/`#spectro`
  判定；`.txt`/`.dat` 上与通用文本插件靠 priority 抢先。
- **不支持**：`map_rows` 的空间 x/y 与 `series_rows` 的行标签被丢弃（只用于长度校验）；
  只认 `#` 注释，`;`/`//` 注释与 LabSpec XML 导出均无分支；无写出。

### USGS AREF（`spectra-io-usgs-aref`）

- **读**：含 `AREF` 标记且首个 token 不是数字的行作标题（原文进 `title`，其中的 `Record=N` 写 `usgs.record`），
  其余行按逗号/空白取数值、串成同一条 float64 序列。
- **嗅探**：只看前 10 行，任一行满足上述标题条件即命中，内容命中不叠加扩展名分。
- **不支持**：文件不含波长，X 退化为 `0..n-1` 索引轴并注明 `usgs.axis_note`；
  一行多个数字也被拼进同一序列，不拆列；SPECPR 二进制与 `.asc` 光谱库表头解析均无分支；
  `usgs.signal` 硬编码 `reflectance`；无写出。

### Horiba LabSpec 6 L6M（`spectra-io-horiba-l6m`）

- **读**：LabSpec6 签名；`typm/uni/count/data` 标签流；单一 map 布局
  （`Spectr` 轴、`Intens` 矩阵、X/Y 空间轴）。
- **不支持**：`.l6s` 及其他 LabSpec 6 布局；仅合成样本。

### ENVI 光谱库（`spectra-io-envi-sli`）

- **读**：同名 `.hdr` 首行须为 `ENVI`，其余行按第一个 `=` 切键值（以 `{` 开头未闭合的集合跨行拼接）；
  载荷按 `data type`（1/2/3/4/5/12/13/14/15 九种）、`byte order`、`header offset`、`samples`×`lines`
  解码并转成 `(samples, lines)`，一行一条谱。
  `wavelength` 长度等于 `samples` 时作 X，`wavelength units` 作单位，`spectra names` 只进 metadata。
- **不支持**：`interleave` 被忽略，BIL/BIP 布局会按 BSQ 误读且不报错；`wavelength` 数量不符时静默退化为索引轴
  且不写标记；复数 data type 6/9 报错；`.hdr` 只按同名小写后缀查找；无写出。detector 面向头文件首行，
  对二进制 `.sli` 实际不命中，选中只靠扩展名。

### ENVI 立方体（`spectra-io-envi-cube`）

- **读**：同名 `.hdr` 的 `samples`/`lines`/`bands`/`data type`/`interleave`/
  `byte order`/`header offset`/`wavelength`；`interleave = { bsq }` 这类花括号
  单值与 `data type = {4}` 同样接受；BSQ/BIL/BIP 三种交错，data type 1/2/3/4/5/12，
  大小端均可；读成单条 3 维 Signal `(row, col, x)`，缺 `wavelength` 时降级为波段索引
  并在 metadata 标记来源。
- **嗅探**：`.dat` 不与文本插件抢扩展名，只按二进制内容认领；`.img` 走扩展名，
  与 Hamamatsu ITEX 重叠时由对方的内容探测器优先。
- **不支持**：缺 `.hdr` 直接 `FormatError`（不按文件长度猜维度）；复数类型 6/9；
  `class names`/`map info`/`fwhm` 只保留原始键；大立方体一次性读入内存。

### ERDAS LAN（`spectra-io-envi-cube`）

- **读**：`HEAD74` + 128 字节头（band@8、rows@16、cols@20，小端 u32），uint16 BIL
  载荷，读成单条 3 维 Signal，band 轴为索引。
- **不支持**：其他头长度与数据类型；`.spc` 波段中心、`.GIS` 地面真值不自动接入。

### Bruker BRML（`spectra-io-bruker-brml`）

- **读**：ZIP 容器 + `Experiment0/RawData*.xml`；单 XML + `Datum` 文本数据；
  单 XML + 自描述 base64 `BinaryData`。一个文件多扫描即多条 Signal。
- **不支持**：二进制数据容器的真实字节布局仍是合成契约；无真实样本，`experimental=True`。

### Bruker AXS RAW v4（`spectra-io-bruker-xrd-raw`）

- **读**：`RAW4.00` 魔数的单轴 θ–2θ 粉末衍射；61 字节前导后按
  `(uint32 type, uint32 length)` 段链解析，range 头自描述起点、步长、点数与步进时间，
  不依赖固定的第三方偏移；阳极符号映射 Kα1/Kα2/Kβ。
- **不支持**：v1（`RAW `）、v2（`RAW2`）、v3（`RAW1.01`）在解析前明确拒绝并给出导出建议；
  多轴（织构、极图）不读；`.raw` 扩展名只作弱证据，不抢其他厂商 `.raw` 插件；
  仅合成样本，`experimental=True`。

### Varian/Agilent Cary（`spectra-io-agilent-cary`）

- **读**：Pascal 字符串魔数，内容优先于扩展名；单谱 `.DSW` 一条 Signal、批谱 `.BSW`
  多条；256 字节文本元数据保留为 `cary.*`；递减扫描归一为升序。
- **不支持**：谱块定位是启发式（8 字节对齐 + 波长/吸光度/步长约束），极端非单调或
  强噪声文件会明确报错而不是猜；仅合成样本，`experimental=True`。
### XRD ASCII（`spectra-io-xrd-ascii`）

- **读**：`.xy` / `.xye` / `.ras` / `.uxd` 的数值角度-强度表；三列时第三列为 esd；
  Rigaku `.ras` 的 `*RAS_HEADER_*` / `*RAS_DATA_*` 记录与双数据块；Bruker `.uxd` 的
  `_` 头记录。内容探测先于扩展名，但只在这四个扩展名内竞争，不抢 `.csv`/`.txt`。
- **不支持**：非数值表、少于阈值行数的碎片文件（明确 `FormatError`）；仅合成样本。

### PANalytical XRDML（`spectra-io-xrdml`）

- **读**：`xrdMeasurements`/`xrdMeasurement`/`scan`/`dataPoints` 结构，剥离命名空间；
  `positions axis="2Theta"` 与 `intensities` 逐点配对；多扫描各出一条 Signal。
- **不支持**：只有 `2Theta` 以外的轴（如 Q）时按声明轴读但不做单位换算；仅合成样本。

### Rigaku SmartLab RASX（`spectra-io-rigaku-rasx`）

- **读**：`.rasx` ZIP 容器；`root.xml` 的 `DataN` 子元素定位测量目录，
  `DataN/ProfileN.txt` 解析角度/强度/可选衰减列，`DataN/MesurementConditionsN.xml`
  的条件字段写入 metadata；支持 UTF-8 BOM、UTF-16、CP932 与多种分隔符。
- **不支持**：衰减列只保留不校正；只有 `ImageN.bin` 的二维/图像测量跳过；二维图像
  重建、峰识别、背景与 Rietveld 不做；与 ASCII `.ras` 严格按完整后缀区分；
  仅合成 ZIP 样本，`experimental=True`。

### VAMAS / ISO 14976（`spectra-io-vamas-xps`）

- **读**：`experiment`/`block`/`region` 记录；`REGULAR`（起点+步长）与 `IRREGULAR`
  （逐点）两种采样；包含/排除列表；按 block 拆成多个区域信号，`position` 与
  `energy` 列都保留。
- **不支持**：测量模式之外的块类型；仅有合成样本。

### SPECS SpecsLab 2 XML（`spectra-io-specs-xml`）

- **读**：SpecsLab 2 经 CORBA XMLSerializer2 写出的 XPS 区域数据；`RegionGroup` /
  `RegionData` 值树中按区域解析 counts 与结合能轴，每区域一条 Signal。
- **嗅探**：要求 `<?xml` + `XMLSerializer2` + `specs.de` 三个标记全部落在
  `spectra_io.sniff.HEAD_BYTES`（1.5.0 起默认 64 KiB，可用 `SPECTRA_IO_HEAD_BYTES`
  覆盖）内；真实文件的首个 `specs.de` 在 3963 字节附近，原 4 KiB 窗口只是勉强命中，
  现在是稳定命中（见 `tests/conformance/test_detection_window.py`）。
- **不支持**：`compact_cycles` 编码未公开，解析前拒绝并提示导出普通 cycles；`.sle`
  与 Prodigy `.xy` 不在本插件；仅合成样本，`experimental=True`。

### Bruker BES3T / ESP（`spectra-io-bruker-bes3t`）

- **读**：BES3T `.DSC`（`#DESC` + `IKKF`）配 `.DTA`，`BSEQ/IRFMT/XPTS/XMIN/XWID/XUNI`；
  ESP `.par` 配 `.spc`，`DOS` 决定 float32 小端、否则 int32 大端；同目录成对文件自动配对。
- **嗅探**：`.dsc` 不写进 `extensions`，只按内容认领，避免误判热分析；`.spc` 不认领，
  留给 GRAMS / Shimadzu。仅合成样本，`experimental=True`。

### Bruker TopSpin（`spectra-io-bruker-topspin`）

- **读**：`.d/` 目录，要求 `acqus`（以 `##` 开头）与 `fid`/`ser`；`pdata/<n>/1r` +
  `procs` 的处理后谱作为 `sample`（ppm 轴），时域 FID 作为 `fid` role（轴单位 `s`）；
  `BYTORDA` 决定大小端，`NC_proc` 为 `2^n` 强度缩放。
- **不支持**：2D/3D 处理谱与 `ser` 的完整重建；仅合成样本，`experimental=True`。

### Agilent/Varian NMR（`spectra-io-agilent-varian-nmr`）

- **读**：`fid` + `procpar` 目录；`VDataFileHead` 32 字节 + `VDataBlockHead` 28 字节；
  `status` 位区分 float32 / int32 / int16 与 Motorola 字节序；输出 `fid` role，轴 `s`。
- **不支持**：`procpar` 中相位/窗函数不参与处理；仅合成样本，`experimental=True`。

### JEOL Delta JDF（`spectra-io-jeol-jdf`）

- **读**：`JEOL.NMR` 魔数；1360 字节 big-endian 定长头 + 参数表 + 数据段；只接受 JDF
  主版本 1、`dataFormat=One_D`、x 单位 `Second` 的 1D 时域 FID；参数名忽略大小写，
  `t = i / X_SWEEP`，Real 为 1 段、Complex/Real_Complex 为实部+虚部 2 段。
- **不支持**：频域 `Ppm` 处理谱、2D/Small_Two_D、TPPI/Envelope 轴、非 1 主版本、
  非 32/64 位浮点数据、参数条目非 64 字节；数字滤波群延迟只暴露不校正；
  仅合成样本 + 本地真实文件抽查（真实文件不入库），`experimental=True`。

### VIAVI MicroNIR `.sam`（`spectra-io-viavi-micronir-sam`）

- **读**：长度前缀 + `\x04MNIR` 容器；`absorbance`（125 校准通道）与
  `raw_single_beam`（128 原始像素）两条 Signal；波长由首末波长线性插值，metadata 标
  `wavelength_source="interpolated_from_endpoints"`。
- **不支持**：`.pri` 工程文件仍 blocked；头部布局来自社区反向工程，`experimental=True`，
  文档不宣称「已验证」。
