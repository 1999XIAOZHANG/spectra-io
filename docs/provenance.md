# 格式知识的来源

这是本项目格式知识的审计记录。`docs/formats/` 里的每条断言都应该在这里有一行出处。

## 规则

1. **一行一断言，来源可定位**：每条断言必须有单独一行，写明来源 URL、commit
   （或 tag）、查阅日期与置信度；缺任一项按 `unknown` 处理。
2. **只登记事实**：只写字节、类型、长度、端序、枚举、单位、坐标轴方向等客观事实，
   统一用「字节 / 类型 / 含义」表；不贴源码片段、逐行伪代码，不写对方函数名、
   变量名、类名或注释原文。
3. **置信度按证据分级**：`spec` = 官方/厂商公开说明写明；`reported` = 多个独立社区
   来源互证但未用真实文件确认；`verified` = 真实文件或按规格构造的样本加测试确认；
   `unknown` = 知道存在但布局未定。升级置信度必须补证据，不能只改标签。
4. **copyleft 只读事实**：GPL / AGPL / EPL / CeCILL 源码只允许规格作者阅读并提炼
   事实；实现者只看规格。copyleft 代码不得进入依赖、`uv.lock`、vendored 目录或
   仓库文件，也不做逐行翻译；需要运行时对拍只能走 `tools/oracles/.venv` 隔离环境。
5. **无来源即 unknown**：没有可核验来源的断言一律标 `unknown`，对应插件保持
   `experimental`；厂商样本不入库，公开语料的代码许可与样本许可分开审计，见
   [contributing/fixtures-policy.md](contributing/fixtures-policy.md)。

## 公开语料与外部清单

从 1.0.0 起，仓库允许两类非合成语料，但都必须可审计：

| 通道 | 位置 | 记录方式 | 许可要求 |
|---|---|---|---|
| 公开语料 | `tests/corpus/public/` | 每个文件一条 `PROVENANCE.json`（来源、许可、sha256、署名） | CC0 / CC-BY / MIT / BSD / Apache-2.0 |
| 外部清单 | `tests/corpus/external/` | 只提交 `manifest.json`，载荷不入库 | 记录真实许可，可以是 `unknown` / GPL |

**代码许可 ≠ 样本许可。** 一个仓库是 MIT，不代表它的 `test_data/` 可以搬走；
一个仓库是 AGPL，也不代表它的样本自动变成 AGPL。判断样本能不能入库，只看
样本自身的许可与来源声明。逐文件登记、sha256 校验、署名保留，是公开语料的
最低要求；做不到就走外部清单。

## 置信度

| 级别 | 含义 |
|---|---|
| `spec` | 官方或厂商公开的格式说明中写明 |
| `reported` | 多个独立社区来源互相印证，尚未用真实文件确认 |
| `verified` | 用真实文件或按规格构造的样本确认，并有对应测试 |
| `unknown` | 知道存在，布局未定 |

## 登记表

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Bruker OPUS | 文件头 24 字节：魔数 `0A 0A FE FE`、版本、目录起点、目录容量、块数 | verified | joshduran/brukeropus (MIT) 的 parse.py，并经其实例文件实测 | 2026-12 |
| Bruker OPUS | 目录项 12 字节：类型位域、长度（32 位字数）、绝对偏移 | verified | 同上 + qedsoftware/brukeropusreader (LGPLv3+) | 2026-12 |
| Bruker OPUS | 参数条目：3 字节键 + 1 字节保留 + 类型 + 长度（16 位字）+ 值 | verified | 同上 | 2026-12 |
| Bruker OPUS | 数据块为裸 float32 小端；元素数由 data-status 的 NPT 决定，常多一个 0.0 尾值 | verified | 同上 | 2026-12 |
| Bruker OPUS | y = CSF × raw[:NPT]；X 轴由 FXV/LXV/NPT 重建，文件不存 X 轴 | verified | 同上 | 2026-12 |
| Bruker OPUS | DXU 取值 WN/MI/LGW/PNT | reported | 同上 | 2026-12 |
| Bruker OPUS | .dpt 文本格式 | unknown | 两个参考实现均不支持 | — |
| Thermo GRAMS (.spc) | 新格式头 512 字节，字段偏移与含义 | verified | Galactic 1997 UDF 原文（经 cheminfo/spc-parser 的 docs/spc_format.pdf 转载）+ bsenkel/spc-spectra + kogens/spcfile | 2026-12 |
| Thermo GRAMS (.spc) | 版本字节在偏移 1：0x4B 小端 / 0x4C 大端 / 0x4D 旧格式（256 字节头） | verified | 同上 | 2026-12 |
| Thermo GRAMS (.spc) | 浮点与否由 fexp 决定（0x80 = -128 表示 IEEE float32），不存在「浮点类型字节」 | verified | 同上 | 2026-12 |
| Thermo GRAMS (.spc) | 子头 32 字节；子文件目录 SSFSTC 每条 12 字节（位置/大小/时间） | verified | 同上 | 2026-12 |
| Thermo GRAMS (.spc) | 定点 Y：int32 × 2^(exp-32)；16 位时 int16 × 2^(exp-16) | verified | 同上 | 2026-12 |
| Thermo GRAMS (.spc) | 均匀 X：ffirst + i×(flast-ffirst)/(fnpts-1)，末点取 flast | verified | 同上 | 2026-12 |
| Thermo GRAMS (.spc) | 旧格式 32 位 Y 的两个 16 位字交换 | reported | cheminfo/spc-parser | 2026-12 |
| Thermo OMNIC (.spa) | 文件签名 "Spectral Data File"；偏移 30 为原始文件名，296 为时间戳，304 起为 16 字节目录 | verified | spectrochempy-omnic (CeCILL-B) 的 read_omnic.py | 2026-12 |
| Thermo OMNIC (.spa) | 目录键：2=光谱头位置、3=强度数据、4=用户文本、27=历史、102/103=样品/背景干涉图 | verified | 同上 | 2026-12 |
| Thermo OMNIC (.spa) | 光谱头内 nx@+4、x 单位@+8、数据单位@+12、firstx@+16、lastx@+20 | verified | 同上 | 2026-12 |
| Thermo OMNIC (.spg/.srs) | 目录与序列轴布局 | reported | 同上 + spectrochempy 的 .srs 互操作文档 | 2026-12 |
| Thermo OMNIC (.srsx) | 与 `.srs` 共用 `Spectral Exte File` 签名与序列载荷；导航数组未解码 | unknown | 本项目推断 + 合成样本；无真实 `.srsx` 文件 | 2026-12 |
| Bruker OPUS | 块类型 `pos3=2` 为干涉图、`pos1=2` 为参考光束，用于 signal 角色映射 | reported | joshduran/brukeropus 的块类型说明 + 合成多块样本 | 2026-12 |
| JCAMP-DX | `XYDATA` / `XYPOINTS` / `XUNITS` 语义 | spec | JCAMP-DX 标准 v6 | 2026-01 |
| Renishaw WDF | 文件头 512 字节，块头 16 字节（name[4]/uid u32/size u64） | verified | nirs4all-formats 的 renishaw_wdf.rs（AGPL，仅取结构事实）+ cheminfo/wdf-parser 的 FORMAT.md（MIT） | 2026-12 |
| Renishaw WDF | 文件头字段偏移（点数 0x3C、容量 0x40、光谱数 0x48、测量类型 0x84 …） | verified | 同上 | 2026-12 |
| Renishaw WDF | XLST 载荷：u32 数据类型 + u32 单位码 + float32 轴；DATA 为连续 float32 光谱 | verified | 同上 | 2026-12 |
| Renishaw WDF | ORGN 导航轴步长依赖容量，布局未完全确定 | reported | 同上 | 2026-12 |
| CSV/TSV | 通用表格格式（本项目自有约定） | spec | docs/formats/standards/csv.md | 2026-12 |
| MATLAB MAT v5/v7 | 128 字节头、端序指示、元素标签、`miMATRIX`、`miCOMPRESSED` | verified | MathWorks 公开 MAT-File Format 说明 + scipy.io.loadmat 1.18 对拍 + 合成样本 | 2026-12 |
| MATLAB MAT v7 | 压缩文件头仍声明 `0x0100`；`miCOMPRESSED` 长度含 8 字节零填充 | verified | MathWorks 公开说明 + scipy.io.loadmat 1.18 对拍 + 合成样本 | 2026-12 |
| RData | `RDX2/RDX3`、`X\n`、12 字节版本块、XDR SEXP、`dim`/`names` 属性 | verified | R 官方序列化格式说明 + `rdata` 1.0 对拍 + 合成样本 | 2026-12 |
| OpenSpecy `.rds` | `saveRDS()` 单对象流、版本 2/3 头、XDR/native、`REFSXP`、ALTREP compact seq、OpenSpecy 三段式列表 | verified | R 官方序列化说明 + MIT `rdata` 1.0 对拍 + OpenSpecy `raman_hdpe.rds` 真实文件（不入库） | 2026-12 |
| MAT v7.3 | HDF5 容器、`MATLAB_class` 属性、MATLAB 与 HDF5 维度顺序相反 | reported | MathWorks 公开 MAT-File Format 说明 + h5py 合成样本；未用真实 MATLAB 导出 | 2026-12 |
| HDF5 | superblock 签名 `\x89HDF\r\n\x1a\n` 可位于 offset 0 或 512；容器签名不等于格式 | reported | HDF5 File Format Specification + h5py 合成样本 | 2026-12 |
| NetCDF classic | `CDF\x01/\x02/\x05`、header tag `NC_DIMENSION/NC_VARIABLE`、record variable、`_FillValue`/`missing_value` | reported | NetCDF Classic Format Specification + netCDF-C 生成文件交叉验证 + 合成样本 | 2026-12 |
| NetCDF-4 | HDF5 容器、dimension scale、NetCDF-4 变量/属性映射 | reported | NetCDF-4 规范 + h5py 合成样本 | 2026-12 |
| Parquet | leading/trailing `PAR1`、Thrift footer、column chunk 编码 | reported | Apache Parquet 规范 + pyarrow 合成样本 | 2026-12 |
| Allotrope ADF | HDF5 容器、`/data-cubes`/`/data-description`/`/data-package`/`/named-graphs`、data cube 布局 | reported | Allotrope ADF 公开说明 + h5py 合成样本；RDF 语义未展开 | 2026-12 |
| DigitalSurf SUR/PRO | 512 字节对象头、`DIGITAL SURF`/`DSCOMPRESSED`、zlib 流目录 | reported | Digital Surf 公开格式说明 + RosettaSciIO 文档（仅取结构事实）+ 合成样本 | 2026-12 |
| FGI XML + HDF5 | `<FGIMeasurement>`/`<Metadata>`/`<DataReference path>` 与 HDF5 载荷 | reported | FGI 公开导出结构 + h5py 合成样本 | 2026-12 |
| Hamamatsu IMG | ITEX 64 字节头、`IM`、file_type 0/2/3、`#offset,count` 标定 | reported | Hamamatsu HPD-TA/HiPic 公开文档 + 合成样本 | 2026-12 |
| BUCHI NIRCal | `NIRCAL Project File`、`begin/end`、`38/{`、`N Values`、float64 光谱 | reported | prospectr `read_nircal`（MIT，仅取事实）+ 合成样本 | 2026-12 |
| ASD FieldSpec | `ASD`/`as2`…`as8`、481 字节头、484 偏移、参考/分类器/校准链；分类器 20 字段、校准头 29 字节、VB6 true=`-1` | verified | pyASDReader 1.2.3（MIT，仅取事实）对拍 + 合成样本 | 2026-12 |
| Excel XLSX | OOXML ZIP 容器、Content Types、workbook/worksheet 关系 | verified | ECMA-376 / ISO 29500 + stdlib 合成样本 | 2026-12 |
| FOSS WinISI 文本 | `Wavelengths:` 块与宽 CSV 布局 | reported | nirs4all-formats docs/formats/foss-winisi.md（AGPL，仅取事实）+ 合成样本 | 2026-12 |
| 光谱矩阵导出 | 块 + `p` 前缀表头、数值表头矩阵 | reported | nirs4all-formats docs/formats/spectral-matrix.md + 合成样本 | 2026-12 |
| VIAVI MicroNIR CSV | MicroNIR CSV 矩阵 | reported | nirs4all-formats docs/formats/viavi-micronir.md + 合成样本 | 2026-12 |
| SVC / GER SIG | `.sig` 6 种导出布局 | reported | nirs4all-formats docs/formats/svc-ger-sig.md + 合成样本 | 2026-12 |
| Si-Ware NeoSpectra | 轴优先 / 宽 OSSL CSV | reported | nirs4all-formats docs/formats/siware-neospectra.md + 合成样本 | 2026-12 |
| Metrohm Vision | Vision Air CSV 矩阵 | reported | nirs4all-formats docs/formats/metrohm-vision.md + 合成样本 | 2026-12 |
| Felix F-750 | DataViewer 宽 absorbance CSV | reported | nirs4all-formats docs/formats/felix-f750.md + 合成样本 | 2026-12 |
| Si-Ware API | 单测量 JSON + 伴随 CSV | reported | nirs4all-formats docs/formats/siware-api.md + 合成样本 | 2026-12 |
| MFR 太阳光度计 | MFR-7 `.OUT` 固定通道 | reported | nirs4all-formats docs/formats/mfr-sun-photometer.md + 合成样本 | 2026-12 |
| Microtops 太阳光度计 | AOT 文本 + AERONET MAN | reported | nirs4all-formats docs/formats/microtops-sun-photometer.md + 合成样本 | 2026-12 |
| Unscrambler CSV | CSV 导出布局 | reported | nirs4all-formats docs/formats/unscrambler.md + 合成样本 | 2026-12 |
| Ocean Optics 文本 | SpectraSuite/OceanView/Jaz/CRAIC 文本布局 | reported | nirs4all-formats docs/formats/ocean-optics.md + 合成样本 | 2026-12 |
| Avantes 二进制 | `AVS82/AVS84` 容器 + legacy version 70 | reported | nirs4all-formats docs/formats/avantes-binary.md + 合成样本 | 2026-12 |
| Avantes 二进制 | legacy 处理模式载荷可为单通道（点数个 float32），载荷长度决定布局 | unknown | 本项目合成契约（`fixtures_gen/avantes_binary.py`）+ 边界测试 | 2026-12 |
| Avantes 二进制 | AvaSoft 8 子文件载荷向量数由声明长度界定，`AVS82` 可少于 4 条 | unknown | 本项目合成契约 + 边界测试 | 2026-12 |
| Avantes 二进制 | legacy/AVS8 的积分时间、探测器温度、平均次数偏移未验证 | unknown | 无公开可核验偏移；读取器显式记为 unknown | 2026-12 |
| FOSS WinISI 原生 | `0x380` 头、segment table、deleted blocks | reported | nirs4all-formats docs/formats/foss-winisi.md + 合成样本 | 2026-12 |
| FOSS NSAS DA | 四种观测几何 + 可选 `.CN` | reported | nirs4all-formats docs/formats/foss-nsas-da.md + 合成样本 | 2026-12 |
| PP Systems UniSpec | `.SPT` / `.SPU` 通道布局 | reported | nirs4all-formats docs/formats/pp-systems-unispec.md + 合成样本 | 2026-12 |
| Ocean Optics ProcSpec | ZIP + `OOIVersion.txt` / `ps_*.xml` | reported | nirs4all-formats docs/formats/ocean-optics.md + 合成样本 | 2026-12 |
| Shimadzu 原生 | OLE2 `.spc` + flat `0x78` 头 | reported | nirs4all-formats docs/formats/shimadzu-native.md + 合成样本 | 2026-12 |
| Horiba L6M | LabSpec6 `typm/uni/count/data` 标签流 | reported | nirs4all-formats docs/formats/horiba-l6m.md + 合成样本 | 2026-12 |
| Princeton TriVista TVF | `XmlMain/Documents/Document`、`Data@TimeStamp`、`xDim` 的 `ValueArray`、`InfoSerialized` 分组 | reported | RosettaSciIO 的 TriVista 文档（仅取结构事实）+ 合成样本；未用真实文件 | 2026-12 |
| Raman Open Database | CIF 2.0 `data_`/`loop_`，`_raman_spectrum.raman_shift` 与 `.intensity` 两列 | reported | Raman Open Database 公开条目结构 + 合成样本；未提交真实样本 | 2026-12 |
| Allotrope ASM | `$asm.manifest`、`$asm.tfl`、spectrophotometry aggregate/measurement/data cube 字段名 | reported | Allotrope 公开词表 + 合成样本；未用官方校验器 | 2026-12 |
| AnIML XML | `AnIML/SampleSet`、`Experiment/SeriesSet`、`IndividualResults/ResultSet/Data` 与数组单位 | reported | ASTM E13 AnIML 公开规范 + 合成样本；未用官方 schema 校验器 | 2026-12 |
| mzML | `mzML`/`indexedmzML`、`spectrumList`、`MS:1000511/1000514/1000515/1000521/1000523/1000574/1000016`、base64+zlib | reported | HUPO PSI mzML 1.1 公开规范 + 合成样本；仅 MS1 | 2026-12 |
| Bruker BES3T | `#DESC/#SPL/#DSL` 层、`BSEQ/IKKF/IRFMT`、`XPTS/XMIN/XWID/XUNI`、`.DTA` 裸数组 | reported | DeerLab 公开文档（MIT，仅取格式事实）+ 合成样本；未用真实文件 | 2026-12 |
| Bruker ESP/WinEPR | `.par` `KEY value` 行、`DOS` → float32 LE 否则 int32 BE、`ANZ/JSS/XPTS/XMIN/XWID` | reported | Waters Varian/ESP 数据表 + spc-parser 格式调查（仅取事实）+ 合成样本 | 2026-12 |
| Bruker TopSpin | 目录布局 `acqus` + `fid`/`ser` + `pdata/<n>/{procs,1r}` | reported | Bruker TopSpin 公开手册 + nmrglue 文档（BSD-3，仅取事实）+ 合成样本 | 2026-12 |
| Bruker TopSpin | FID 为 int32 实/虚交错，`TD` 为总点数，时域 `t=i/SW_h` | reported | 同上；`BYTORDA` 0/1 决定大小端 | 2026-12 |
| Bruker TopSpin | ppm 轴 `step=SW_p/(SI·SF)`、`ppm_i=OFFSET−i·step`，`NC_proc` 为 `2^n` 强度缩放 | reported | Bruker TopSpin Processing 手册 + 社区实现交叉印证 + 合成样本 | 2026-12 |
| Agilent/Varian NMR | 目录布局 `fid` + `procpar`；`VDataFileHead` 32 字节、`VDataBlockHead` 28 字节 | reported | Waters Varian NMR 数据表 + nmrglue 文档（BSD-3，仅取事实）+ 合成样本 | 2026-12 |
| Agilent/Varian NMR | `status` 位：0x80 float、0x20 int32、0x400 int16、0x800 Motorola 大端 | reported | 社区实现交叉印证；未用厂商公开文档逐位确认 | 2026-12 |
| Agilent/Varian NMR | `procpar` 每行 `name value ...`，时域 `t=i/sw` | reported | VnmrJ 公开手册 + 合成样本；未用真实文件 | 2026-12 |

## 许可证事实（为什么我们不抄代码）

| 项目 | 许可 | 影响 |
|---|---|---|
| nirs4all-formats | AGPL-3.0 | 不能复制代码进入本项目 |
| rohanisaac/spc | GPL-3.0 | 同上 |
| kogens/spcfile | LGPL-3.0 | 同上 |
| spectrochempy-omnic | CeCILL-B | 同上 |
| brukeropus / spc-spectra / spc-parser | MIT | 可参考；我们仍以格式事实为准 |
| prospectr | MIT（DESCRIPTION 明确） | NIRCal/ASD 规格参考；NIRsoil 数据集仍需单独确认再分发 |
| pyASDReader | MIT | ASD 规格参考；不复制解析代码 |
| openpyxl | MIT | 仅 Excel 可选运行时依赖 |
| rdata | MIT | RData / OpenSpecy `.rds` 对拍解析器，不是运行时依赖 |
| h5py | BSD-3-Clause | HDF5 / MAT v7.3 / NetCDF-4 可选运行时依赖 |
| pyarrow | Apache-2.0 | 仅 Parquet 可选运行时依赖 |
| netCDF-C | BSD-3-Clause | 仅用于生成交叉验证样本，不是运行时依赖 |
| nzhagen/jcamp | MIT | JCAMP-DX 行为参考；不复制代码 |
| allotropy | Apache-2.0 | ADF/ASM 结构参考；保留 NOTICE |
| specio | MIT | ASD/OPUS/SPC/MATLAB 读取范围参考 |
| opusreader2 | MIT | OPUS 块布局参考 |
| py-wdf-reader | MIT | Renishaw WDF 布局参考 |
| horiba-raman | MIT | Horiba 导出文本参考 |
| RosettaSciIO | BSD-3-Clause | TriVista TVF 结构参考；不复制代码 |
| OpenChrom / ChemClipse | EPL-1.0/2.0 | 只读格式行为；不复制代码、不引入依赖 |

## 如何升级为 verified

贡献者用真实文件确认结构后：

1. 把对应行改成 `verified`，补上来源与日期；
2. 在对应插件的 `tests/` 里加一条断言具体数值的测试；
3. 在格式文档里记录这次确认。

### 1.1.0 UV-Vis 二进制：agilent-cary

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Cary DSW/BSW | 偏移 0 为 Pascal 字符串：长度 `0x11` + `Varian UV-VIS-NIR` | reported | parseuv 公开 README「Varian / Agilent Cary Binary Format」章节 | 2026-12 |
| Cary DSW/BSW | 全局头 `0x5D` 终止波长、`0x61` 起始波长（float32 LE）、`0x6D` 点数（int32 LE） | reported | parseuv README + `parser.py` 的 `_parse_header` 行为 | 2026-12 |
| Cary DSW/BSW | 每个谱块前 256 字节为 ASCII 元数据；数据为 little-endian float32 `(wavelength, absorbance)` 对 | reported | 同上 | 2026-12 |
| Cary DSW/BSW | 波长 190–1100 nm、步长 0.001–30 nm 的连续游程可定位谱块 | verified | 合成 fixture + 8 对齐扫描实现；包内测试 | 2026-12 |
| Cary DSW/BSW | 单谱 `.DSW` / 批谱 `.BSW` 的 Signal 拆分与升序归一 | verified | 合成样本测试 | 2026-12 |
### 1.1.0 XRD 二进制：bruker-brml

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Bruker BRML | 三种子形态：ZIP + `RawData*.xml`、单 XML + XML 数据容器、单 XML + 二进制数据容器 | reported | Profex 3.11 文件格式表（IUCr J. 2015 同表）；GSAS-II BRML 导入器的 ContentsValidator | 2026-12 |
| Bruker BRML | ZIP 成员路径 `Experiment0/RawDataN.xml`，每个成员一次扫描 | reported | GSAS-II `G2pwd_BrukerBRML.py` 的成员扫描逻辑 | 2026-12 |
| Bruker BRML | `DataRoutes/DataRoute/ScanInformation@MeasurementPoints` 指示扫描形态；`Datum` 为逗号分隔列，2-theta 在索引 2、计数在索引 3/4 | reported | 同上 | 2026-12 |
| Bruker BRML | 无 `MeasurementPoints` 时用 `ScaleAxes/ScaleAxisInfo` 的 Start/Stop/Increment，计数从 `Datum` 索引 3 开始 | reported | 同上 | 2026-12 |
| Bruker BRML | 二进制容器的 `encoding`/`dtype`/`endian` 自描述契约 | unknown | 公开资料未给字节级规范；本项目合成契约，待真实样本确认 | 2026-12 |
### 1.1.0 成像立方体（envi-cube / erdas-lan）

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| ENVI cube | 头首行 `ENVI`，其后为 `key = value`；`samples`/`lines`/`bands`/`data type`/`interleave`/`byte order` 语义 | reported | 公开 ENVI 头格式描述 + 仓库既有 `envi-sli` 实现 | 2026-12 |
| ENVI cube | data type 1/2/3/4/5/12 与 byte order 0/1 的 numpy 映射 | verified | 合成样本 + 参数化包内测试 | 2026-12 |
| ENVI cube | BSQ/BIL/BIP 三种磁盘顺序与 `(line, sample, band)` 逻辑形状 | verified | 同一条合成立方体三种交错逐元素对拍 | 2026-12 |
| ENVI cube | `wavelength` 缺失或数量不符时退化为 0..bands-1 | verified | 合成样本 + E6 测试 | 2026-12 |
| ERDAS LAN | `HEAD74` + 128 字节头；bands@8、rows@16、cols@20 为小端 u32；uint16 BIL | reported | nirs4all-formats 公开格式页 §2.2 + 合成样本测试 | 2026-12 |
| XRD ASCII | 两列/三列数值表按 `2theta, counts[, esd]` 解析，遇非数值行跳过注释与表头 | reported | 公开导出惯例 + 合成样本；未用真实 `.xy/.xye/.ras/.uxd` | 2026-12 |
| XRD ASCII | Rigaku `.ras` 的 `*RAS_HEADER_START`/`*RAS_DATA_START` 记录 | reported | Rigaku 导出样本的社区描述 + 合成样本；`.ras` 名下的纯数值表回退为列解析 | 2026-12 |
| PANalytical XRDML | `<xrdMeasurements>` / `<xrdMeasurement>` / `<scan>` / `<dataPoints>` 与 `<positions axis="2Theta">` / `<intensities>` | reported | PANalytical XML schema 公开描述 + fairmat-readers-xrd（Apache-2.0，仅作行为对拍）+ 合成样本 | 2026-12 |
| VAMAS / ISO 14976 | `experiment`/`block`/`region` 记录、`REGULAR`/`IRREGULAR`、包含/排除列表、`position/energy` 列 | reported | 社区文档与 CasaXPS 手册的字段描述（ISO 正文未复制）+ pynxtools-xps（Apache-2.0，仅作行为对拍）+ 合成样本 | 2026-12 |
| VIAVI MicroNIR `.sam` | 长度前缀 + `\x04MNIR` 魔数、125 通道、128 原始像素、首末波长线性插值 | reported | nirs4all-formats 公开格式页的反向工程结论；无真实文件，`experimental=True` | 2026-12 |

### 1.2.0 色谱首条：agilent-chemstation

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Agilent ChemStation `.ch` | 固定 `0x1800` 头；类型号 `0x146`、类型名 `0x15B`、单位 `0x104C`、信号串 `0x1075`、scaling `0x127C` | reported | 社区对 ChemStation 头布局的公开描述（只读格式事实，未读 GPL/EPL 解析器代码）+ 合成样本 | 2026-12 |
| Agilent ChemStation `.ch` | 179/181 数据体为小端 float64，`len = 0x1800 + 8·count`，`y = raw × scaling` | verified | 合成样本 + 包内 `test_reads_a_179_fid` 与 count/长度不符用例 | 2026-12 |
| Agilent ChemStation `.ch` | 130/30 数据体为大端分段 delta：段 label 16、`0x8000` 重置基准、int16 累加，数值总数由数据体推出 | verified | 合成样本 + 包内 `test_reads_a_130_segmented_channel` | 2026-12 |
| Agilent ChemStation `.uv` | `0x1000` 头；22 字节段头（label 67、`seg_len`、`time`、`low/high/step` 为波长 ×20）；段体为小端 delta | verified | 合成样本 + 包内 `test_reads_a_131_uv_spectrum` 与波长网格不一致用例 | 2026-12 |
| Agilent ChemStation `.uv` | 保留时间单位未核实；scaling 不在头部（`0x127C` 落在数据体内） | unknown | 社区描述与头部长度矛盾；实现保留原始整数并写 `time_unit_unverified` | 2026-12 |
| Agilent ChemStation `.D/` | 目录只按内容认领（后缀 `.d` + 顶层至少一个 `.ch`/`.uv`），`.d` 不写进 `extensions`；`acqus`/`procpar` 让给 NMR | verified | 检测冲突矩阵：Bruker `.d/`、空 `.D/`、只含 `.ms`、随机字节 | 2026-12 |
| Agilent ChemStation `.ch` | 类型 8/81 布局未公开，在解析数据体前拒绝并给导出建议 | unknown | 社区无字节级描述；包内测试断言 `FormatError` 与建议文本 | 2026-12 |

### 1.3.0 批次 2 文本/容器：SPECS SpecsLab 2 XML

参考实现 `pynxtools-xps` 为 Apache-2.0（轨道 A）。只提取格式事实与检测规则，未复制代码；
解析器为本仓库实现。逐条细节与示例文件实测见 `docs/formats/specs/xml.md`。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| SPECS SpecsLab 2 XML | 检测三元组 `<?xml` + `XMLSerializer2` + `specs.de`（参考实现读 5120 字节） | verified | pynxtools-xps `src/pynxtools_xps/parsers/specs/xml/parser.py`，main `03c2178`（Apache-2.0）+ 示例文件命中 | 2026-12-19 |
| SPECS SpecsLab 2 XML | 根元素 `<any version="1.6">`，`<?xml` 后为含 `XMLSerializer2` 与 `SL` 版本的注释 + DOCTYPE 内联子集 | verified | 公开示例 `examples/specs/xml/In-situ_PBTTT_XPS_SPECS.xml`（仅本地核对，未入库） | 2026-12-19 |
| SPECS SpecsLab 2 XML | 值元素 `sequence`/`struct`/`ulong`/`double`/`string`/`boolean`/`enum`/`any`；字段名在 `name`，类型在 `type_name`/`type_id` | verified | 同上 + pynxtools-xps 解析器的类型分派 | 2026-12-19 |
| SPECS SpecsLab 2 XML | `RegionGroup` / `RegionData`：`name`、`regions`、`region`(RegionDef)、`mcd_head`/`mcd_tail`、`analyzer_info`、`source_info`、`cycles`、`transmission` | verified | 示例文件实测 | 2026-12-19 |
| SPECS SpecsLab 2 XML | counts 按通道步长交错，每通道块首尾各有 `mcd_head`/`mcd_tail` 个填充点，`length = 通道数 × (点数 + head + tail)`（示例 7090 = 5 × (1403+8+7)） | verified | 示例文件实测 + pynxtools-xps 通道切片 | 2026-12-19 |
| SPECS SpecsLab 2 XML | 结合能轴 `BE₀ = excitation_energy − kinetic_energy + kinetic_energy_base + 1`，逐点减 `scan_delta`，采样自高到低 | reported | pynxtools-xps 轴公式；`+1` 由 701→0 eV 的 survey 边界自洽性佐证 | 2026-12-19 |
| SPECS SpecsLab 2 XML | 老版本把 `RegionGroup_*` / `RegionData_*` 前缀写在 `name` 字段文本里 | reported | pynxtools-xps 的路径拼装规则；无样本 | 2026-12-19 |
| SPECS SpecsLab 2 XML | `compact_cycles` 编码未公开，解析前拒绝并提示导出普通 cycles | unknown | 无公开描述；包内测试断言 `FormatError` | 2026-12-19 |

### 1.2.0 规格文档补全（12 个插件）

这 12 个插件此前只有支持矩阵与 `capabilities.md` 的一行说明，补写规格文档时逐条登记
断言与置信度。`unknown` 表示结构来自本项目合成契约、尚未找到公开出处，**不要**对外
当作已验证事实引用。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Agilent UV-Probe `.kin` | OLE2 容器 + `.kin` 扩展名；无 magic、无 detector，`priority = PRIORITY_CONTAINER(30)` | verified | 插件 `reader.py` / `__init__.py` + 包内 OLE2 合成样本测试 | 2026-12 |
| Agilent UV-Probe `.kin` | 流 `X Data.1` / `Y Data.1` 为 float64 LE；`Data Header.1` 前 8 字节为点数与模式两个 u32 LE | unknown | 本项目合成契约；catalogue 指向 cheminfo/spc-parser `src/uvProbe/`（未读代码） | 2026-12 |
| Agilent UV-Probe `.kin` | 存储路径 `DataStorage<K>/DataSetGroup/DataSet<J>/`；模式码 1 透过率 / 2 吸光度 / 4 反射率 | unknown | 同上，社区描述未核实 | 2026-12 |
| Avantes ASCII | 扩展名 `.ttt/.trt/.tit/.tat/.irr/.txt`；detector 在前 40 行找首格 `wave`；`priority = PRIORITY_WEAK_DETECTOR(60)` | verified | 插件 `__init__.py` + 包内检测测试 | 2026-12 |
| Avantes ASCII | 分隔符优先级 `;` → tab → 空白；表头后可有一行单位；数据行列数须等于表头列数 | unknown | 本项目合成契约（`fixtures_gen/avantes_ascii.py`） | 2026-12 |
| Avantes ASCII | 两列 `.IRR` 轨迹：无表头、空白分隔、遇非数值行直接报错 | unknown | 本项目合成契约 | 2026-12 |
| Bruker OPUS `.dpt` | 两列 ASCII（波数 cm-1 + 数值） | unknown | 两个参考实现都不支持该导出，无权威规格（见上文 OPUS `.dpt` 行） | 2026-12 |
| Bruker OPUS `.dpt` | detector 要求后缀 `.dpt` 且前 20 行至少 3 行两列数字；`priority = PRIORITY_VENDOR_DETECTOR(20)` | verified | 插件 `reader.py` + 内容识别测试 | 2026-12 |
| Bruker OPUS `.dpt` | 非数值行跳过并计 `dpt.skipped_lines`；递减轴反转并写 `x.reversed` | unknown | 本项目合成契约（`fixtures_gen/bruker_dpt.py`） | 2026-12 |
| SCiO CSV | band 布局要求 ≥32 个 `band*` 列；developer 布局要求 `num_wavelengths` 与 `wavelengths_start` 同时存在 | verified | 插件 `reader.py` + 检测测试（含普通 CSV 反例） | 2026-12 |
| SCiO CSV | band 布局取列名作波长、`x.unit` 固定 `nm` | unknown | 本项目合成契约（`fixtures_gen/scio.py`）；catalogue 仅给未读线索 | 2026-12 |
| SCiO CSV | developer 布局按 `spectrum` / `wr_raw` / `sample_raw` 前缀分组，X 为点序号却标 `nm` | unknown | 插件 `reader.py` 分支，无生成器与测试 | 2026-12 |
| EMSA/MAS MSA | `#KEY: value` 头 + `#SPECTRUM` / `#ENDOFDATA` 数据区；`#FORMAT` 参与内容识别 | reported | catalogue 条目 + nirs4all-formats 文档（AGPL，仅取事实）；ISO 22029 正文未核对 | 2026-12 |
| EMSA/MAS MSA | `#DATATYPE: Y` 时 X 重算为 0..N-1 | verified | 包内测试内联构造的文件（生成器无该分支） | 2026-12 |
| EMSA/MAS MSA | `#XPER` / `#YPER` 块压缩与多段 `#SPECTRUM` 均不支持 | unknown | 读取器无对应分支；ISO 正文未获取 | 2026-12 |
| ENVI `.sli` | 头首行 `ENVI` + `key = value`；`samples` / `lines` / `data type` / `byte order` 语义 | reported | 公开 ENVI 头描述（同 envi-cube 行） | 2026-12 |
| ENVI `.sli` | data type 1–5 / 12–15 与 byte order 0/1 的 numpy 映射 | verified | 合成样本 + 包内参数化测试 | 2026-12 |
| ENVI `.sli` | detector 匹配 `.hdr` 首行，对二进制 `.sli` 永不命中；识别实际只靠扩展名 | verified | 插件 `reader.py` 的 `detect` + sniff 计分 | 2026-12 |
| Horiba LabSpec 文本 | 三种布局（两列 / 逐谱行 / 地图行）与 `#key=value` 表头 | reported | horiba-raman（MIT）参考 + nirs4all-formats 文档（AGPL，仅取事实） | 2026-12 |
| Horiba LabSpec 文本 | 布局判定顺序（`AxisType[2]/[3]`、行首缩进、列数差）、单位别名表与 `labspec.*` 键名 | unknown | 插件 `reader.py`；无外部出处 | 2026-12 |
| Shimadzu UVProbe 文本 | `Spectrum Data` 标题 + 轴优先表结构 | reported | 社区导出描述 + 合成样本；未用真实文件 | 2026-12 |
| Shimadzu UVProbe 文本 | detector 只匹配 `Spectrum Data` 子串（不区分大小写） | verified | 插件 `reader.py` + 内容识别测试 | 2026-12 |
| Spectral Evolution `.sed` | `key: value` 头 → `Data:` → 列名行 → 逐点行的 ASCII 结构 | reported | nirs4all-formats 文档线索 + 合成样本 | 2026-12 |
| Spectral Evolution `.sed` | 列语义推断：`Reflect. %` → reflectance、`DN` → raw_counts | verified | 包内测试 `test_signal_kinds_are_guessed` | 2026-12 |
| Spectral Evolution `.sed` | 轴单位硬编码 `nm`，不读文件内波长单位字段 | unknown | 插件 `reader.py`；无外部出处 | 2026-12 |
| NumPy `.npy` | `\x93NUMPY` 魔数、v1 头长 u16 / v2–v3 为 u32、Latin-1 头、`descr` / `shape` / `fortran_order` | spec | NumPy 官方 `.npy` 格式说明（`numpy.lib.format`） | 2026-12 |
| NumPy `.npy` | 写端恒定 v1.0、`<f8`、C 顺序、数据 64 字节对齐 | verified | 插件 `writer.py` + 往返测试 | 2026-12 |
| 轴优先表格 | 前言 + 表头（首列为轴）+ 数值区；单位取 `_nm` / `_cm-1` 后缀或 `X Units` 类键 | reported | `spectra_io.table` + 合成样本 + nirs4all-formats 线索 | 2026-12 |
| 轴优先表格 | detector 出现 `axis` 子串即命中（宽泛），靠 priority 让位厂商插件 | verified | `spectra_io.table` 的 `looks_like_axis_first` + 检测测试 | 2026-12 |
| USGS AREF | 一行标题 + 单列反射率，文件不含波长轴 | reported | catalogue 线索 + 合成样本 | 2026-12 |
| USGS AREF | detector：前 10 行含 `AREF` 且首 token 非数字；轴为生成索引 | verified | 包内测试 `test_the_axis_is_a_generated_index` | 2026-12 |

### 1.3.0 批次 2 二进制：Bruker AXS RAW v4

参考实现 `rietx` 1.14.0（MIT）与 `fairmat-readers-xrd` 0.2.0（Apache-2.0）均为轨道 A，
只取格式事实与物理常量，未复制代码。逐条细节见 `docs/formats/bruker/xrd-raw.md`。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Bruker RAW | 魔数 `RAW4.00` / `RAW1.01` / `RAW2` / `RAW `（v1 无公开布局，明确拒绝） | reported | rietx 1.14.0（MIT）的 Bruker RAW 事实表 | 2026-12 |
| Bruker RAW v4 | 61 字节前导后是 `(uint32 type, uint32 length)` 段链；type 0/160 是 range 标记 | reported | 同上 | 2026-12 |
| Bruker RAW v4 | range 头：扫描类型 +32、起点 +72、步长 +80、点数 +88、stepTime(ms) +92、datumSize +136、hdrSize +140、drive 链 +160 | reported | 同上 | 2026-12 |
| Bruker RAW v4 | 每条记录前 4 字节为 float32 强度，其余按 datumSize 跳过；v4 不声明强度单位 | reported | 同上 | 2026-12 |
| Bruker RAW v4 | 阳极符号、Kα1/Kα2/Kβ 查表、单轴 θ–2θ；“阳极在参考布局偏移 `0x01A8`” | reported | fairmat-readers-xrd 0.2.0（Apache-2.0）的 Bruker RAW 读取器 + International Tables C | 2026-12 |

### 1.4.0 批次 2 二进制：JEOL Delta JDF

参考实现 `jeolconverter` 1.0.4、`nmr-parser` `72c926a`（v3.0.3）与 `opennmr` 0.14.0
均为 MIT，走轨道 A：只取偏移、枚举、单位与字段语义，保留 attribution，未复制代码。
真实文件来自 MIT `jeol-data-test` 1.0.0，仅本地抽查，不入库。逐条细节见
`docs/formats/jeol/jdf.md`。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| JEOL JDF | 偏移 0 为 8 字节 ASCII `JEOL.NMR` | verified | opennmr 0.14.0（MIT）的 JEOL reader + 本地真实文件 | 2026-12-19 |
| JEOL JDF | 头固定 1360 字节且始终 big-endian；偏移 8 的 endian 字节只作用于参数表与数据段 | verified | jeolconverter 1.0.4（MIT，npm）的 offset 表 + 本地真实文件 | 2026-12-19 |
| JEOL JDF | 偏移 9 主版本 / 10 uint16 次版本；本地真实文件为 1.2 | verified | 同上 | 2026-12-19 |
| JEOL JDF | 偏移 14 高 2 位数据类型、低 6 位数据格式（1=One_D、2=Two_D、12=Small_Two_D） | verified | 同上 | 2026-12-19 |
| JEOL JDF | 偏移 24 的 8 个轴类型：0 None、1 Real、2 TPPI、3 Complex、4 Real_Complex、5 Envelope | verified | nmr-parser `72c926a`（MIT）+ jeolconverter | 2026-12-19 |
| JEOL JDF | 偏移 32 的 8 个单位描述，每个 2 字节：前缀/power + 有符号基本单位码 | verified | jeolconverter + 本地真实文件 | 2026-12-19 |
| JEOL JDF | 参数表：16 字节头 + 64 字节条目（4 跳过、int16 scaler、5×2 单位、16 值、int32 类型、char[28] 名） | verified | jeolconverter + 本地真实文件（entrySize 恒 64） | 2026-12-19 |
| JEOL JDF | 值类型 0 String / 1 Integer / 2 Float / 3 Complex / 4 Infinity | verified | jeolconverter | 2026-12-19 |
| JEOL JDF | 参数名大小写混用，查表须忽略大小写 | verified | opennmr + 本地真实文件（`X_SWEEP` 与 `solvent` 并存） | 2026-12-19 |
| JEOL JDF | 1D 数据从 dataStart 起按文件字节序存 float32/float64；Real 1 段，Complex/Real_Complex 2 段（实部后虚部） | verified | opennmr + jeolconverter + 合成样本测试 | 2026-12-19 |
| JEOL JDF | 1D FID 的 x 单位为 Second，`t = i / X_SWEEP`，`X_ACQ_TIME = 点数 / X_SWEEP` | verified | opennmr + 本地真实文件（32768 / 10016.0256 = 3.27155712 s） | 2026-12-19 |
| JEOL JDF | 已处理频域谱的 x 单位为 Ppm，轴需 dataOffsetStart/Stop 裁剪 | reported | nmr-parser `72c926a`；本项目未实现，遇到即拒绝 | 2026-12-19 |
| JEOL JDF | 2D 数据按 32×32（Two_D）或 4×4（Small_Two_D）分块 | reported | opennmr 0.14.0；本项目未实现，遇到即拒绝 | 2026-12-19 |
| JEOL JDF | TPPI/Envelope 轴在 1D 下的段数两份参考不一致 | unknown | jeolconverter 与 opennmr 的段数规则不同；本项目拒绝而不猜 | 2026-12-19 |

### 1.4.0 批次 3 XRD：Rigaku `.rasx`

参考实现 DARA `dara.xrd`（MIT）与 rietx pattern-files 文档（MIT）走轨道 A，只取
ZIP 布局与列语义；SudachiTech 转换说明、Toney Group 笔记与 FileXT 仅作事实线索，
代码许可待核实。真实 SmartLab 文件未入库，全部样本为合成 ZIP。逐条细节见
`docs/formats/rigaku/rasx.md`。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| Rigaku `.rasx` | `.rasx` 是 ZIP，含 `root.xml`、`DataN/MesurementConditionsN.xml`、`DataN/ProfileN.txt`；`Mesurement` 为厂商拼写 | reported | SudachiTech 转换说明（代码许可待核实，仅取事实） | 2026-12-19 |
| Rigaku `.rasx` | `root.xml` 的直接子元素 `DataN` 给出测量目录；`ProfileN.txt` 为 UTF-8 BOM、制表符分隔三列（角度、强度、衰减） | reported | 同上 + DARA `dara.xrd`（MIT） | 2026-12-19 |
| Rigaku `.rasx` | `Profile*.txt` 列语义为 scan_angle、intensity、attenuation；读取器保留衰减列但不应用 | reported | rietx pattern-files 文档（MIT） | 2026-12-19 |
| Rigaku `.rasx` | 条件 XML 的 `Axes/Axis` 含 `Name`/`State`/`Position`/`Unit`/`Offset`/`Resolution`，`ScanInformation` 含 `Step`/`Speed` | reported | SudachiTech 转换说明（仅取事实） | 2026-12-19 |
| Rigaku `.rasx` | 图像/二维测量可能只有 `ImageN.bin`；读取器跳过无 `ProfileN.txt` 的目录 | reported | FileXT RASX、Toney Group RASX 笔记（仅事实） + 合成样本 | 2026-12-19 |
| Rigaku `.rasx` | detector 要求完整后缀 `.rasx` 且文件头以 `PK\x03\x04` 开头；与 ASCII `.ras` 互不认领 | verified | 插件 `reader.py` + 双向边界测试 | 2026-12-19 |

### 1.4.0 批次 3 容器：NeXus

参考实现 `h5py` 3.16.0（BSD-3-Clause）只作为可选运行时依赖；`pynxtools`
（Apache-2.0）只读结构事实，不引入。NeXus 标准与 NXDL 文档为公开规范。全部
样本为 h5py 合成，真实文件不入库。逐条细节见
`docs/formats/standards/nexus.md`。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| NeXus | 文件是 HDF5；根下至少一个 `NXentry`，其内至少一个 `NXdata` | spec | NeXus 标准 / NXDL 文档（manual.nexusformat.org） | 2026-12-19 |
| NeXus | `NXdata` 用 `@signal` 选信号 dataset，`@axes` 每维一项，`@units` 给单位；`"."` 表示数组下标 | spec | 同上 | 2026-12-19 |
| NeXus | `entry/definition` 是应用定义名（`NXxas`/`NXmpes`/`NXxps`/未知），不改变 NXdata 布局 | spec | 同上 | 2026-12-19 |
| NeXus | 轴可递减（如结合能）；数据模型要求升序，读取时反转并记 `axis_reversed` | verified | NeXus 标准 + 合成 `NXxps` 样本测试 | 2026-12-19 |
| NeXus | 旧式 `signal=1` dataset 属性可替代组级 `@signal` | reported | NeXus 标准；合成样本覆盖 | 2026-12-19 |
| NeXus | HDF5 superblock 签名 `89 48 44 46 0d 0a 1a 0a` 位于 offset 0 或 512 | spec | HDF5 File Format Specification | 2026-12-19 |
| NeXus | detector 只拿到文件头（`HEAD_BYTES`，1.5.0 起 64 KiB），`NX_class`/`NXentry` 标记只是前筛，不是完整树遍历 | verified | 本插件实现与包内检测测试 | 2026-12-19 |
| NeXus | detector 在 `h5py` 缺失时返回 False；reader 抛 `MissingExtraError(extra="hdf5")` | verified | 包内无 h5py 路径测试 | 2026-12-19 |

### 1.5.0 批次 文本/XML 深度：FOSS、Horiba LabSpec、VAMAS

本批次不引入新依赖或新契约，全部样本为合成样本。Horiba 的结构事实来自
SPECTROview（GPL-3.0-or-later）与 RosettaSciIO（GPL-3.0）的公开文档与读取器结构，
只取字节布局、标志位与 `ID` 语义，未复制代码、未进入依赖或 `uv.lock`。VAMAS 仍只写
ISO 14976 的公开结构事实，不复制付费标准正文。逐条细节见各格式文档。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| FOSS WinISI | 记录跨度有两个候选（块、块 + 16 字节索引项）；两者都整除时必须用索引项内容消歧 | verified | 本插件实现 + 合成 32/33 块边界测试 | 2026-12-19 |
| FOSS WinISI | 索引项重复块的样本号与序号；不匹配则不按有索引解释 | verified | 同上 | 2026-12-19 |
| FOSS WinISI | 尾部索引缺失或截断时退化为完整块，剩余字节记入 `unaligned_tail_bytes` | verified | 本插件实现 + 截断索引测试 | 2026-12-19 |
| FOSS NSAS | 支持 700/1050/1700/4200 点几何，波长起止必须与点数成对 | verified | 本插件实现 + 四几何参数化测试 | 2026-12-19 |
| FOSS NSAS | 3101 点 Vision 几何明确拒绝，错误信息包含 `Vision` | verified | 本插件实现 + 边界测试 | 2026-12-19 |
| FOSS NSAS | `.CN` 每行 32 个 f32 槽位，只有前 `成分数` 个有效；0 是合法值，非有限值报错 | verified | 本插件实现 + 零值/NaN 槽位测试 | 2026-12-19 |
| FOSS NSAS | 成分为 0 时忽略同名 `.CN`，记录 `reference_file_ignored` | verified | 本插件实现 + 测试 | 2026-12-19 |
| Horiba LabSpec | `.l6s` 与 `.l6m` 共用 `LabSpec6` 容器；20 字节前缀，`u32 @0x0c` 为标志位（`0x01` 压缩、`0x04` 重排） | reported | SPECTROview 开发者文档与 `L6sReader` 结构事实（GPL-3.0-or-later，仅事实） | 2026-12-19 |
| Horiba LabSpec | `.l6s` 单光谱容器含 `Spectr` 轴与 `Intens` 强度块；压缩/重排容器拒绝 | verified | 本插件实现 + 合成 `.l6s` 测试 | 2026-12-19 |
| Horiba LabSpec | XML 导出由 `LSX_Tree`/`LSX_Matrix`/`LSX_Row` 组成，标签无语义，`ID` 属性决定含义 | reported | RosettaSciIO `JobinYvon` 读取器（GPL-3.0，仅结构事实） | 2026-12-19 |
| Horiba LabSpec | XML 轴/元数据 `ID`：`0x7B697861` 轴根、`0x1` 信号轴、`0x7D6CD4DB` 数组、`0x7C696E75` 单位、`0x2`/`0x3` 导航轴 | reported | 同上 | 2026-12-19 |
| Horiba LabSpec | XML 元数据键 `0x6D6D616E`、显示值 `0x7D6C61DB`、校准值 `0x8736F70` | reported | 同上 | 2026-12-19 |
| Horiba LabSpec | XML 导出与 `.l6m`、文本、通用 XML/表格互不认领；`.l6s` 只认 `LabSpec6` 签名 | verified | 双向边界与并发注册测试 | 2026-12-19 |
| VAMAS | 一个块按谱区拆分，多变量块每变量一条 Signal；REGULAR 与 IRREGULAR 规则一致 | verified | 本插件实现 + 合成多变量/多区域测试 | 2026-12-19 |
| VAMAS | 声明谱区数与块数不一致时只记录 mismatch，不丢块 | verified | 本插件实现 + 合成 NORM 头测试 | 2026-12-19 |
| VAMAS | 序数个数为 0、序数非有限、横坐标非单调均拒绝 | verified | 本插件实现 + 异常块测试 | 2026-12-19 |
### 1.5.0 补登记：JASCO `.jws` 与 PerkinElmer `.sp`

这两个格式此前在登记表里没有任何行。补登记只依据仓库既有的规格文档与 `catalogue.json`
线索：没有可核验的公开 URL/commit，也没有入库样本，因此全部断言按规则 1 与规则 5 记 `unknown`。
逐条细节见 `docs/formats/jasco/jws.md` 与 `docs/formats/perkinelmer/sp.md`。
同一批补登记 `bruker-dpt`：插件与测试早已存在，本次只补 catalogue 独立键；
`.dpt` 的断言仍见上文 Bruker OPUS `.dpt` 行，置信度未升级。

| 格式 | 断言 | 置信度 | 来源 | 日期 |
|---|---|---|---|---|
| JASCO .jws | 容器为 OLE2 复合文档；流 `DataInfo` / `Y-Data` / `BaseInfo`，另有可选 `ModuleInfo` / `SampleInfo` / `UserInfo` / `MeasParam` | unknown | 仓库 `docs/formats/jasco/jws.md` 的既有逆向结论；`catalogue.json` 的 `reference_doc` 指向 nirs4all-formats `docs/formats/jasco-jws.md`（AGPL-3.0，本次未访问、未读其代码），无 URL、无 commit | 2026-12-19 |
| JASCO .jws | `DataInfo` 偏移 12/20 为 u32 通道数/点数、24/32 为 f64 首/末 X；`Y-Data` 为 float32 LE 通道优先；`BaseInfo` 偏移 20 为 u16 BE 长度、24 为 UTF-16BE 路径 | unknown | 同上；规格文档自述「由三个样本反推」，样本未入库、未登记 `tests/corpus/external/manifest.json`、无 sha256，无法复核 | 2026-12-19 |
| JASCO .jws | X 轴 `linspace(first, last, pts)`；单位启发式 `150 ≤ x ≤ 2500` 判 `nm` 否则 `cm-1`；通道语义靠 BaseInfo 与 hint 流关键字 | unknown | 规格文档自述「来自参考实现，未经厂商文档确认」，参考实现名称与版本均未登记 | 2026-12-19 |
| PerkinElmer .sp | 二进制变体前 4 字节 `PEPE` + 40 字节定长描述，随后 `u16 id + i32 len + payload` 块序列；顶层块 120 = DataSet、121 = History | unknown | 仓库 `docs/formats/perkinelmer/sp.md`；`catalogue.json` 的 `reference_doc` 指向 nirs4all-formats `docs/formats/perkin-elmer.md`（AGPL-3.0，本次未访问），无 URL、无 commit | 2026-12-19 |
| PerkinElmer .sp | 成员块 35697–35714 的名称；载荷首 2 字节类型码 `0x7515` / `0x7516` / `0x751A`–`0x751D` / `0x7523` / `0x752B`–`0x752E` | unknown | 同上；规格文档全文无来源、URL 或样本出处，未用真实 `.sp` 文件对照 | 2026-12-19 |
| PerkinElmer .sp | ASCII（PEDS）变体首 3 字节 `PE ` 且首部含 `PEDS`；`#GR` 段给单位/首点/步长/点数，`#DATA` 后两列数据；二进制轴 `first + interval × i` | unknown | 同上；只有合成样本（`fixtures_gen/perkinelmer_sp.py`），无真实文件 | 2026-12-19 |
