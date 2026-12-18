# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- 核心：§Dataset§ 模型、插件注册表（entry points）、格式嗅探（魔数支持带偏移）、
  §read_dataset§ / §write_dataset§ / §convert§ / §list_formats§。
- 核心：§Dataset§ 数据操作 —— §to_table§、§to_dataframe§、§select§、§mean§、§normalized§。
- 格式插件：
  - §spectra-io-jcamp-dx§（JCAMP-DX，读 + 写）
  - §spectra-io-csv§（CSV/TSV 表格，读 + 写；通用交换格式）
  - §spectra-io-bruker-opus§（Bruker OPUS §.0/.1/...§）
  - §spectra-io-thermo-grams§（GRAMS §.spc/.spn§，读 + 写）
  - §spectra-io-thermo-omnic§（OMNIC §.spa/.spg/.srs§）
  - §spectra-io-perkinelmer-sp§（PerkinElmer §.sp§，二进制 + ASCII 两种变体）
  - §spectra-io-jasco-jws§（JASCO §.jws§，OLE2 复合文档）
  - §spectra-io-renishaw-wdf§（Renishaw WiRE §.wdf§）
  - §spectra-io-agilent-uvprobe§（Agilent UV-Probe §.kin§，OLE2 嵌套存储）
  - §spectra-io-npy§（NumPy §.npy§，v1/v2/v3，读 + 写）
  - §spectra-io-spectral-table§（通用轴优先光谱表）
  - §spectra-io-spectral-evolution-sed§（Spectral Evolution §.sed§）
  - §spectra-io-scio§（Consumer Physics SCiO §.csv§）
  - §spectra-io-bruker-dpt§（Bruker OPUS §.dpt§ 两列 ASCII）
  - §spectra-io-emsa-msa§（EMSA/MAS §.msa§，ISO 22029）
  - §spectra-io-avantes-ascii§（Avantes §.ttt/.trt/.irr/...§）
  - §spectra-io-horiba-labspec§（Horiba LabSpec §.txt/.dat§，三种布局）
  - §spectra-io-usgs-aref§（USGS AREF §.txt/.asc§）
  - §spectra-io-shimadzu-uvprobe§（Shimadzu UVProbe §.txt§）
  - §spectra-io-envi-sli§（ENVI 光谱库 §.sli§ + §.hdr§）
- 命令行：§spectra-io formats|info|inspect|read|convert|export§。
- 工具链：合成样本生成器 §tools/fixtures-gen§、新插件脚手架 §tools/new-plugin.py§、
  支持矩阵生成器 §tools/support-matrix§。
- 一致性测试：§tests/conformance/test_plugin_contract.py§ 对所有格式跑同一套契约
  （轴升序、float64、往返表格格式、读取确定性），并强制「运行时只依赖 numpy」这条约束。
- 自带最小 OLE2 复合文档读取器（JASCO .jws 需要），因此不依赖 olefile；
  读取器已上移到核心（`spectra_io.ole`），支持嵌套存储路径与迷你流。
- 插件级内容探测器（`FormatPlugin.detector`）：扩展名被多家厂商共用时按内容区分。
- 核心新增通用轴优先表格解析（`spectra_io.table`），多个厂商插件共用。
- 文档：架构说明、每格式字节级规格、格式知识溯源表、参考实现调研报告。

### Docs
- 格式目录 §docs/formats/catalogue.json§ 与支持矩阵对齐：ISO 22029 的 §.msa§ 已由
  §spectra-io-emsa-msa§ 实现，计数改为 20 已实现 / 36 待实现。

### Notes
- 所有测试样本都是**合成**的，仓库不包含任何厂商原始文件。
- 格式知识来自公开的格式说明与开源实现的**结构事实**，未复制任何厂商代码。