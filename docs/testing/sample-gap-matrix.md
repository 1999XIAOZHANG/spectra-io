# 样本缺口矩阵（sample gap matrix）

生成方式：`spectra_io.list_formats()` 导出 72 个已注册插件，evidence 逐条对照 `tests/corpus/public/PROVENANCE.json` 与 `tests/corpus/external/manifest.json`。

等级口径见 [sample-roadmap.md](sample-roadmap.md)：**L1** 只有合成样本；**L1+外部** 有真实文件但许可不允许入库，只登记清单；**L2** 公开语料里有 `expect` 断言；**L3** 在 L2 之上再覆盖字段/单位/异常路径与第二个独立来源。

| 格式键 | 厂商 | 扩展名 | 当前证据等级 | 真实样本 | 可获取渠道 | 许可风险 | 下一步 |
|---|---|---|---|---|---|---|---|
| `agilent-cary` | Varian / Agilent | .dsw .bsw | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `agilent-chemstation` | Agilent | .ch .uv | L1+外部（待入库） | 有：仅本地 1 份 | 仅本地（GPL chromConverter 1 份 .uv） | GPL 载荷不可入库 | 找可再分发 .uv；detector 需接受空 channel/vial |
| `agilent-uvprobe` | Agilent | .kin | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `agilent-varian-nmr` | Agilent/Varian | .fid | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `allotrope-adf` | Allotrope Foundation | .adf | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `allotrope-asm` | Allotrope Foundation | .asm.json .json | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `animl` | ASTM E13 / IUPAC | .animl | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `asd` | ASD | .asd .ASD | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `avantes-ascii` | Avantes | .ttt .trt .tit .tat .irr .txt | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `avantes-binary` | Avantes | .trm .abs .roh .drk .ref .raw8 .irr8 .rwd8 .abs8 .trm8 .rfl8 .rir8 .rmn8 .rmd8 | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `bruker-bes3t` | Bruker | .par | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `bruker-brml` | Bruker AXS | .brml | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `bruker-dpt` | Bruker | .dpt | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `bruker-opus` | Bruker | .0 .1 .2 .3 .4 .5 .6 .7 .8 .9 | L1（仅合成） | 无 | 无 | 未核 | 需 OPUS .0–.9 真实文件 |
| `bruker-topspin` | Bruker | .d | L2（公开语料） | 有：public 1 份可读 | 公开：Zenodo 5019508（CC-BY-4.0）1 套 | 已核 CC-BY-4.0 | 补 2D/多脉冲序列真实目录 |
| `bruker-xrd-raw` | Bruker AXS | .raw | L1（仅合成） | 无 | 无 | 未核 | 需 DIFFRAC .raw 真实文件 |
| `buchi-nircal` | BUCHI | .nir | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `csv` | open standard | .csv .tsv .txt | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `digitalsurf` | Digital Surf | .sur .pro | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `emsa-msa` | EMSA / MAS | .msa | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `envi-cube` | ENVI / ERDAS | .img .lan | L1（仅合成） | 无 | 公有领域候选：NASA AVIRIS/EMIT | 未核 | 核对 NASA 产品许可 |
| `envi-sli` | ENVI | .sli | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `excel` | Microsoft | .xlsx .xlsm | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `felix-f750` | Felix Instruments / CID Bio-Science | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `fgi-hdf5-xml` | FGI | .xml | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `foss-nsas-da` | FOSS | .da | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `foss-winisi` | FOSS | .nir .cal | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `foss-winisi-text` | FOSS NIRSystems | .txt .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `hamamatsu-img` | Hamamatsu | .img | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `hdf5` | HDF Group | .h5 .hdf5 .hdf .he5 | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `horiba-l6m` | Horiba | .l6m | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `horiba-labspec` | Horiba | .txt .dat .l6s .xml | L1（仅合成） | 无 | 无 | 未核 | 需 LabSpec6 导出 .txt/.l6s |
| `jasco-jws` | JASCO | .jws | L1（仅合成） | 无 | 无 | 未核 | 需 JASCO .jws 真实文件 |
| `jcamp-dx` | open standard | .jdx .dx | L1+公开缺口（known-gap） | 有：public 1 份读不了 | 公开缺口：Zenodo 4043154（CC-BY-4.0 NTUPLES）；外部：NIST | CC-BY 已核；NIST 保留所有权利 | 补 ##XYDATA 正常路径公开样本；修 NTUPLES |
| `jeol-jdf` | JEOL | .jdf | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `matlab` | MATLAB / R | .mat .MAT .rdata .RData .rda | L1+外部（待入库） | 有：仅本地 1 份 | 外部：Zenodo 25243685（CC-BY-4.0） | 已核 CC-BY-4.0 | 等 RData SEXP 类型支持 |
| `metrohm-vision` | Metrohm | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `mfr-sun-photometer` | Solar Light / YES Inc. | .out .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `microtops-sun-photometer` | Solar Light / YES Inc. | .txt .csv .lev10 .lev15 .lev20 | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `mzml` | HUPO PSI | .mzml | L1+外部（待入库） | 有：仅本地 1 份 | 外部：Zenodo 24635618（CC-BY-4.0） | 已核 CC-BY-4.0 | 补 MS1 公开样本 |
| `netcdf` | Vendor-neutral | .nc .nc4 .cdf .netcdf | L2（公开语料） | 有：public 1 份可读 | 公开：Zenodo 25309364（CC-BY-4.0） | 已核 CC-BY-4.0 | 补 CF/ACDD 真实产品 |
| `nexus` | NeXus | .nxs .h5 .hdf5 | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `npy` | NumPy | .npy | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `ocean-optics-procspec` | Ocean Optics | .procspec | L1+外部（待入库） | 有：仅本地 2 份 | 仅本地（GPL lightr 2 份） | GPL 载荷不可入库 | 真实 XML 用 <double> 子元素，读取器需支持后再升 L2 |
| `ocean-optics-text` | Ocean Optics / Ocean Insight | .txt .csv .jaz .jazirrad .transmission | L2（公开语料） | 有：public 1 份可读 | 公开：Zenodo 4955093（CC0，Dryad g2r32）1 份；本地：GPL lightr 3 份 | 已核 CC0；GPL 仅清单 | 补 QE Pro/OceanView 变体；解 Jaz 列名行与无 banner 检测 |
| `openspecy-rds` | OpenSpecy (R) | .rds .RDS | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `parquet` | Apache | .parquet .pq | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `perkinelmer-sp` | PerkinElmer | .sp | L1（仅合成） | 无 | 无 | 未核 | 需 FT-IR .sp 真实文件 |
| `pp-systems-unispec` | PP Systems | .spt .spu | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `raman-open-database` | Raman Open Database | .rod .txt | L2（公开语料） | 有：public 1 份可读 | 公开：ROD 2100051（CC0） | 已核 CC0 | 补 785/532 nm 与基线校正样例 |
| `renishaw-wdf` | Renishaw | .wdf | L1（仅合成） | 无 | 无 | 未核 | 需 WiRE .wdf 真实文件 |
| `rigaku-rasx` | Rigaku | .rasx | L1（仅合成） | 无 | 无 | 未核 | 需 SmartLab .rasx 真实文件 |
| `scio` | Consumer Physics | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `shimadzu-native` | Shimadzu | .spc | L1（仅合成） | 无 | 无 | 未核 | 需 UVProbe .spc；与 Galactic 明确区分 |
| `shimadzu-uvprobe` | Shimadzu | .txt | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `siware-api` | Spectro Inc. / Si-Ware | .json .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `siware-neospectra` | Si-Ware | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `specs-xml` | SPECS | .xml | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `spectral-evolution-sed` | Spectral Evolution | .sed | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `spectral-matrix` | Generic / Foss / Metrohm / VIAVI | .csv .txt | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `spectral-table` | generic | .csv .tsv .txt .dat .asc .spt .spu | L2（公开语料） | 有：public 2 份可读 | 公开：Zenodo 2 份（CC-BY-4.0） | 已核 CC-BY-4.0 | 补带表头/多列真实导出 |
| `svc-ger-sig` | Spectra Vista (SVC) / GER | .sig | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `thermo-grams` | Thermo Fisher | .spc .spn | L1+外部（待入库） | 有：仅本地 1 份 | 仅本地（GPL lightr 1 份 Ocean .spc） | GPL 载荷不可入库 | Ocean SPC 解码错位；需 Galactic 样本与许可 |
| `thermo-omnic` | Thermo Fisher | .spa .spg .srs | L1（仅合成） | 无 | 无 | 未核 | 需 OMNIC .spa/.spg 真实文件 |
| `trivista-tvf` | Teledyne Princeton Instruments | .tvf | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `unscrambler` | CAMO / The Unscrambler | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `usgs-aref` | USGS | .txt .asc | L1（仅合成） | 无 | 公有领域候选：USGS splib07 AREF | 未核 | 核对 USGS splib07 分发条款 |
| `vamas-xps` | VAMAS / ISO 14976 (surface chemical analysis) | .vms | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `viavi-micronir-csv` | VIAVI Solutions | .csv | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `viavi-micronir-sam` | VIAVI Solutions (MicroNIR) | .sam | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `xrd-ascii` | Bruker AXS / Rigaku / PANalytical (XRD ASCII exports) | .xy .xye .ras .uxd | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |
| `xrdml` | PANalytical (Malvern Panalytical) | .xrdml | L1（仅合成） | 无 | 未建立；见 §4 Top 10 | 未核 | 登记样本请求 |

统计：L1+公开缺口（known-gap） 1；L1+外部（待入库） 5；L1（仅合成） 61；L2（公开语料） 5。
