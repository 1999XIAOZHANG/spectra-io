# Format support matrix

## 已实现

| Format | Vendor | Extensions | Read | Write | Evidence | Package |
|---|---|---|---|---|---|---|
| agilent-cary | Varian / Agilent | .dsw .bsw | yes | no | synthetic samples (experimental) | `spectra-io-agilent-cary` |
| agilent-chemstation | Agilent | .ch .uv | yes | no | synthetic samples (experimental) | `spectra-io-agilent-chemstation` |
| agilent-uvprobe | Agilent | .kin | yes | no | synthetic samples (experimental) | `spectra-io-agilent-uvprobe` |
| agilent-varian-nmr | Agilent/Varian | .fid | yes | no | synthetic samples (experimental) | `spectra-io-agilent-varian-nmr` |
| allotrope-adf | Allotrope Foundation | .adf | yes | no | synthetic samples (not declared) | `spectra-io-allotrope-adf` |
| allotrope-asm | Allotrope Foundation | .asm.json .json | no | yes | synthetic samples (not declared) | `spectra-io-allotrope-asm` |
| asd | ASD | .asd .ASD | yes | no | synthetic samples (not declared) | `spectra-io-asd` |
| avantes-ascii | Avantes | .ttt .trt .tit .tat .irr .txt | yes | no | synthetic samples (experimental) | `spectra-io-avantes-ascii` |
| avantes-binary | Avantes | .trm .abs .roh .drk .ref .raw8 .irr8 .rwd8 .abs8 .trm8 .rfl8 .rir8 .rmn8 .rmd8 | yes | no | synthetic samples (not declared) | `spectra-io-avantes-binary` |
| bruker-bes3t | Bruker | .par | yes | no | synthetic samples (experimental) | `spectra-io-bruker-bes3t` |
| bruker-brml | Bruker AXS | .brml | yes | no | synthetic samples (experimental) | `spectra-io-bruker-brml` |
| bruker-dpt | Bruker | .dpt | yes | no | synthetic samples (experimental) | `spectra-io-bruker-dpt` |
| bruker-opus | Bruker | .0 .1 .2 .3 .4 .5 .6 .7 .8 .9 | yes | no | synthetic samples (not declared) | `spectra-io-bruker-opus` |
| bruker-topspin | Bruker | .d | yes | no | real samples (corpus) | `spectra-io-bruker-topspin` |
| bruker-xrd-raw | Bruker AXS | .raw | yes | no | synthetic samples (experimental) | `spectra-io-bruker-xrd-raw` |
| buchi-nircal | BUCHI | .nir | yes | no | synthetic samples (not declared) | `spectra-io-buchi-nircal` |
| unscrambler | CAMO / The Unscrambler | .csv | yes | no | synthetic samples (not declared) | `spectra-io-unscrambler` |
| scio | Consumer Physics | .csv | yes | no | synthetic samples (experimental) | `spectra-io-scio` |
| digitalsurf | Digital Surf | .sur .pro | yes | no | synthetic samples (not declared) | `spectra-io-digitalsurf` |
| emsa-msa | EMSA / MAS | .msa | yes | no | synthetic samples (experimental) | `spectra-io-emsa-msa` |
| envi-cube | ENVI / ERDAS | .img .lan | yes | no | synthetic samples (experimental) | `spectra-io-envi-cube` |
| envi-sli | ENVI | .sli | yes | no | synthetic samples (experimental) | `spectra-io-envi-sli` |
| felix-f750 | Felix Instruments / CID Bio-Science | .csv | yes | no | synthetic samples (not declared) | `spectra-io-felix-f750` |
| fgi-hdf5-xml | FGI | .xml | yes | no | synthetic samples (not declared) | `spectra-io-fgi-hdf5-xml` |
| foss-nsas-da | FOSS | .da | yes | no | synthetic samples (not declared) | `spectra-io-foss-nsas-da` |
| foss-winisi | FOSS | .nir .cal | yes | no | synthetic samples (not declared) | `spectra-io-foss-winisi` |
| foss-winisi-text | FOSS NIRSystems | .txt .csv | yes | no | synthetic samples (not declared) | `spectra-io-foss-winisi-text` |
| hamamatsu-img | Hamamatsu | .img | yes | no | synthetic samples (not declared) | `spectra-io-hamamatsu-img` |
| horiba-l6m | Horiba | .l6m | yes | no | synthetic samples (experimental) | `spectra-io-horiba-l6m` |
| horiba-labspec | Horiba | .txt .dat .l6s .xml | yes | no | synthetic samples (experimental) | `spectra-io-horiba-labspec` |
| mzml | HUPO PSI | .mzml | yes | no | external corpus (manifest) | `spectra-io-mzml` |
| jasco-jws | JASCO | .jws | yes | no | synthetic samples (experimental) | `spectra-io-jasco-jws` |
| jeol-jdf | JEOL | .jdf | yes | no | synthetic samples (experimental) | `spectra-io-jeol-jdf` |
| matlab | MATLAB / R | .mat .MAT .rdata .RData .rda | yes | no | external corpus (manifest) | `spectra-io-matlab` |
| metrohm-vision | Metrohm | .csv | yes | no | synthetic samples (not declared) | `spectra-io-metrohm-vision` |
| ocean-optics-procspec | Ocean Optics | .procspec | yes | no | synthetic samples (not declared) | `spectra-io-ocean-optics-procspec` |
| ocean-optics-text | Ocean Optics / Ocean Insight | .txt .csv .jaz .jazirrad .transmission | yes | no | synthetic samples (not declared) | `spectra-io-ocean-optics-text` |
| openspecy-rds | OpenSpecy (R) | .rds .RDS | yes | no | synthetic samples (experimental) | `spectra-io-openspecy-rds` |
| perkinelmer-sp | PerkinElmer | .sp | yes | no | synthetic samples (experimental) | `spectra-io-perkinelmer-sp` |
| pp-systems-unispec | PP Systems | .spt .spu | yes | no | synthetic samples (not declared) | `spectra-io-pp-systems-unispec` |
| trivista-tvf | Teledyne Princeton Instruments | .tvf | yes | no | synthetic samples (not declared) | `spectra-io-trivista-tvf` |
| raman-open-database | Raman Open Database | .rod .txt | yes | no | real samples (corpus) | `spectra-io-raman-open-database` |
| renishaw-wdf | Renishaw | .wdf | yes | no | synthetic samples (not declared) | `spectra-io-renishaw-wdf` |
| rigaku-rasx | Rigaku | .rasx | yes | no | synthetic samples (experimental) | `spectra-io-rigaku-rasx` |
| shimadzu-native | Shimadzu | .spc | yes | no | synthetic samples (not declared) | `spectra-io-shimadzu-native` |
| shimadzu-uvprobe | Shimadzu | .txt | yes | no | synthetic samples (experimental) | `spectra-io-shimadzu-uvprobe` |
| siware-api | Spectro Inc. / Si-Ware | .json .csv | yes | no | synthetic samples (not declared) | `spectra-io-siware-api` |
| siware-neospectra | Si-Ware | .csv | yes | no | synthetic samples (not declared) | `spectra-io-siware-neospectra` |
| mfr-sun-photometer | Solar Light / YES Inc. | .out .csv | yes | no | synthetic samples (not declared) | `spectra-io-mfr-sun-photometer` |
| microtops-sun-photometer | Solar Light / YES Inc. | .txt .csv .lev10 .lev15 .lev20 | yes | no | synthetic samples (not declared) | `spectra-io-microtops-sun-photometer` |
| specs-xml | SPECS | .xml | yes | no | synthetic samples (experimental) | `spectra-io-specs-xml` |
| spectral-evolution-sed | Spectral Evolution | .sed | yes | no | synthetic samples (experimental) | `spectra-io-spectral-evolution-sed` |
| animl | ASTM E13 / IUPAC | .animl | yes | no | synthetic samples (not declared) | `spectra-io-animl` |
| csv | open standard | .csv .tsv .txt | yes | yes | synthetic samples (not declared) | `spectra-io-csv` |
| excel | Microsoft | .xlsx .xlsm | yes | no | synthetic samples (not declared) | `spectra-io-excel` |
| hdf5 | HDF Group | .h5 .hdf5 .hdf .he5 | yes | no | synthetic samples (not declared) | `spectra-io-hdf5` |
| jcamp-dx | open standard | .jdx .dx | yes | yes | real file rejected (known gap) | `spectra-io-jcamp-dx` |
| netcdf | Vendor-neutral | .nc .nc4 .cdf .netcdf | yes | no | real samples (corpus) | `spectra-io-netcdf` |
| nexus | NeXus | .nxs .h5 .hdf5 | yes | no | synthetic samples (experimental) | `spectra-io-nexus` |
| npy | NumPy | .npy | yes | yes | synthetic samples (experimental) | `spectra-io-npy` |
| parquet | Apache | .parquet .pq | yes | no | synthetic samples (not declared) | `spectra-io-parquet` |
| spectral-matrix | Generic / Foss / Metrohm / VIAVI | .csv .txt | yes | no | synthetic samples (not declared) | `spectra-io-spectral-matrix` |
| spectral-table | generic | .csv .tsv .txt .dat .asc .spt .spu | yes | no | real samples (corpus) | `spectra-io-spectral-table` |
| svc-ger-sig | Spectra Vista (SVC) / GER | .sig | yes | no | synthetic samples (not declared) | `spectra-io-svc-ger-sig` |
| thermo-grams | Thermo Fisher | .spc .spn | yes | yes | synthetic samples (not declared) | `spectra-io-thermo-grams` |
| thermo-omnic | Thermo Fisher | .spa .spg .srs | yes | no | synthetic samples (not declared) | `spectra-io-thermo-omnic` |
| usgs-aref | USGS | .txt .asc | yes | no | synthetic samples (experimental) | `spectra-io-usgs-aref` |
| viavi-micronir-csv | VIAVI Solutions | .csv | yes | no | synthetic samples (not declared) | `spectra-io-viavi-micronir-csv` |
| viavi-micronir-sam | VIAVI Solutions (MicroNIR) | .sam | yes | no | synthetic samples (experimental) | `spectra-io-viavi-micronir-sam` |
| vamas-xps | VAMAS / ISO 14976 (surface chemical analysis) | .vms | yes | no | synthetic samples (experimental) | `spectra-io-vamas-xps` |
| xrd-ascii | Bruker AXS / Rigaku / PANalytical (XRD ASCII exports) | .xy .xye .ras .uxd | yes | no | synthetic samples (experimental) | `spectra-io-xrd-ascii` |
| xrdml | PANalytical (Malvern Panalytical) | .xrdml | yes | no | synthetic samples (experimental) | `spectra-io-xrdml` |

`Evidence` 列取自 [evidence.json](evidence.json)，它是每个格式验证级别的唯一真源，逐条对应 `tests/corpus/` 下可复核的字节或清单；级别定义见 [tests/corpus/README.md](../../tests/corpus/README.md)。

- `real samples (corpus)`：真实文件已入库，关键字段由 `tests/conformance/test_corpus_l2.py` 断言。
- `real file rejected (known gap)`：真实文件已入库，但读取器当前明确拒绝，不计入 L2。
- `external corpus (manifest)`：只在 `tests/corpus/external/manifest.json` 里登记来源、许可与 sha256，载荷不入库，不构成 L2。
- `synthetic samples (experimental)`：只有 `tools/fixtures-gen` 生成的合成样本，插件用 `experimental=True` 声明了这一点。
- `synthetic samples (not declared)`：同样只有合成样本，但插件没有声明 `experimental`；这不代表已用真实文件验证过。
- `not declared`：没有登记任何验证级别。

## 不读取的格式

已覆盖的格式由上面的插件承担；标记为拒绝的格式抛出 `KnownButRejectedError`，并在错误信息里给出导出建议。

| 状态 | 格式 | 厂商 | 扩展名 | 说明 |
|---|---|---|---|---|
| 已覆盖 | Ocean Optics / Ocean Insight | Ocean Optics / Ocean Insight | `.txt`, `.csv`, `.jaz`, `.JazIrrad`, `.Master.Transmission`, `.ProcSpec` (also `.jdx`, `.spc` via sibling readers) | 主体由文本与 ProcSpec 两个包覆盖；QE Pro/Maya/Apex 等变体没有样本。 |
| 已覆盖 | Sun Photometer Text Exports | Solar Light / YES Inc. | `.OUT`, `.TXT`, `.csv`, `.lev10`, `.lev15`, `.lev20` (text); `.nc` (NetCDF, behind `fmt-hdf5`) | 主体由 MFR + Microtops 两个包覆盖；厂商专有的 .nc 变体没有样本。 |
| 已拒绝 | ANDI/MS NetCDF | ASTM / vendor-neutral | `.cdf`, `.nc` | 已按设计完成：按 mass_values/intensity_values/scan_acquisition_time 判定并拒绝。 |
| 已覆盖 | Rapitec / NSAS calibration workflow | FOSS NIRSystems | .DA .CN | 由 foss-nsas-da 的 .DA 光谱 + 可选 .CN 覆盖。 |
| 已拒绝 | WiTec WIP / WID | WiTec | `.wip`, `.wid` | 已按设计完成：FormatRejection 抛 KnownButRejectedError，并提示导出 TXT/CSV。 |
