# spectra-io 1.6.0 样本与对外证据状态审查

- 审查对象：`1999XIAOZHANG/spectra-io`，`main` = `0e969bd`（1.6.0，已停止 PyPI 发布）
- 方式：只读。复算仓库内全部样本字节、回源比对上游哈希、实跑 `tests/conformance`，未修改任何 reader、未提交、未推送
- 结论摘要：**入库样本本身可靠（10/10 哈希一致、6 个上游全部可回源、许可允许再分发）；对外表述不可靠** —— 真机样本只有 4 个格式，但 5 处对外材料互相矛盾，另有 5 个格式页完全没写样本状态、14 个包 README 把 `experimental` 插件写成 `stable`。Ocean Optics 两个包**没有任何真机样本，也没有外部清单条目**。

---

## 一、逐项结论

### 通过

| # | 检查项 | 结论 | 依据 |
|---|---|---|---|
| 1 | `PROVENANCE.json` 一文件一记录 | 通过 | 10 条记录 ↔ `public/` 下 10 个非文档文件，无缺失、无悬挂、无重复 |
| 2 | sha256 与入库字节一致 | 通过 | 10/10 复算一致 |
| 3 | 路径不越界、`schema_version=1`、必填字段齐全 | 通过 | `test_corpus_provenance.py` 全绿 |
| 4 | 许可落在白名单内 | 通过 | 6 条 `CC-BY-4.0`、1 条 `CC0-1.0`（ROD）、其余 `CC0` 自建；无 GPL/AGPL/EPL 样本 |
| 5 | 记录里的来源是真的（回源比对） | 通过 | ROD `2100051.rod`、Zenodo 5019508 的 `7/{acqus,fid,pdata/1/1r,pdata/1/procs}`、23112932 的 `T09_01_SMu_01.CSV`、25076159 的 `Pristine_vs_K_Poisoned_ZSM5.txt`、25309364 的 `.nc`、4043154 的 `Sample-blood-20.dx` —— 逐个下载上游，sha256 全部一致 |
| 6 | 外部清单不夹带载荷 | 通过 | `external/` 只有 `manifest.json` + README；测试断言目录内无样本文件 |
| 7 | 外部清单的阻塞理由与真实行为一致 | 通过 | 实跑：mzML → `KnownButRejectedError: only contains MS2 spectra`；RDA → `FormatError: unsupported RData SEXP type 5`，与 `blocker` 描述逐字吻合 |
| 8 | 不可再分发的样本挡在库外 | 通过 | NIST WebBook 甲醇 IR（`Coblentz No. 6985`）头三行写明 `All rights reserved`，只登记 `external`，sha256 与记录一致 |
| 9 | 真机样本的 L2 断言可执行、可复现 | 通过 | `test_corpus_l2.py`：5 条正向记录全部通过，1 条负向记录（JCAMP-DX NTUPLES）按预期报 `no ##XYDATA block found`；`tests/conformance` 合计 458 passed / 6 skipped / 1 xfailed |
| 10 | `expect` 数值来自真实读取而非手抄 | 通过 | 断言在 CI 中跑通，说明记录与读取结果一致 |
| 11 | 含真实样本的格式页/矩阵不夸大为"已验证"（反方向） | 通过 | 没有发现把合成样本写成已验证的情形；`docs/capabilities.md` 的 4 个"真实样本"标记与入库事实一一对应 |

### 问题

| # | 检查项 | 结论 | 依据与影响 |
|---|---|---|---|
| P1 | Ocean Optics 是否已有 L2 样本入库 | **没有** | `PROVENANCE.json` 无 `ocean-optics-*` 记录；`external/manifest.json` 也没给它留条目；`docs/formats/ocean-optics/{text,procspec}.md` 均写"真实文件未验证"；两个插件 `experimental=False`，矩阵里显示空白 `-`（看起来比已真机验证的 `spectral-table` 还"干净"）。两条 Ocean Optics 通道因此既无样本也无外部来源记录 |
| P2 | L2 声明在五处对外材料里不一致 | **不一致** | 唯一正确的一处是 `docs/capabilities.md`（"目前有 4 个格式属于这一类：轴优先光谱表格、NetCDF、Raman Open Database、Bruker TopSpin"）。其余四处都与之冲突，见第二节对照表 |
| P3 | 支持矩阵能否反映验证级别 | **不能** | `tools/support-matrix/generate.py` 的 `Evidence` 列只由 `plugin.experimental` 决定（`synthetic samples (experimental)` / `-`），完全不读 `tests/corpus/public/PROVENANCE.json`。结果是已真机验证的 `spectral-table`、`bruker-topspin` 被标成"只有合成样本"，而已真机验证但未标 experimental 的两个格式只显示空白。CI 会 `git diff --exit-code docs/formats/README.md`，所以不改生成器就无法手工修正 |
| P4 | 4 个已真机验证格式的格式页仍是旧文案 | **不一致** | `raman-open-database/rod.md`："验证：合成样本；真实文件未验证"；`standards/netcdf.md` 同句；`bruker/topspin.md`：`Status: experimental（合成样本，未用真实仪器文件验证）` 且"已知缺口"仍写"没有真实仪器文件"；`standards/spectral-table.md`："仅合成样本，无真实文件验证" |
| P5 | 包 README 的 `Status` 与插件 `experimental` 冲突 | **14 个包冲突** | `agilent-uvprobe`、`avantes-ascii`、`bruker-dpt`、`emsa-msa`、`envi-sli`、`horiba-labspec`、`jasco-jws`、`npy`、`perkinelmer-sp`、`scio`、`shimadzu-uvprobe`、`spectral-evolution-sed`、`spectral-table`、`usgs-aref` 的 `README.md` 写 `Status: stable`，而插件声明 `experimental=True`、矩阵标"只有合成样本"。`stable` 在 54 个包中出现，其中 48 个格式的真实证据为零 |
| P6 | 只有合成样本、但格式页完全不提样本状态 | **5 个** | `renishaw/wdf.md`（`Status: implemented (read)`，全文无"合成/未验证/样本"字样）、`bruker/opus.md`、`standards/csv.md`、`thermo/grams.md`、`thermo/omnic.md`（后两者只对某个子特性写"未用真实文件验证"，反向暗示其余部分已验证）。这些格式的插件都不是 `experimental`，矩阵显示空白，读者会默认已用真实文件验证过 |
| P7 | L2 的对外入口文档存在吗 | **指向不存在的文件** | `PROVENANCE.json` 的 `note` 让读者去看 `docs/testing/sample-roadmap.md`，该目录在 1.5.0 已被删除，且 `tools/release/check_clean.py` 明确禁止 `docs/(testing)/` 入库 —— 这条指引永远无法兑现 |
| P8 | 早期/后期级别定义是否可查 | **引用失效** | `tests/corpus/README.md` 让读者"以本文件上半部分为准"查级别定义，但上半部分只有 `public` / `external` 两行通道说明，没有 L1/L2/L3 的定义；同文件要求跑 `tests/conformance/test_sample_gap.py`，该文件不存在（实际存在的是 `test_corpus_routing.py`） |
| P9 | `NOTICE` 与事实是否一致 | **两处不符** | ① "it redistributes no vendor sample data" —— 仓库现在确实提交了厂商仪器原始输出（Bruker TopSpin 目录、Thermo Almega XR 的 ROD 条目、Bruker TopSpin JCAMP 导出）；② "The provenance of every format fact used here, with its source and a confidence level, is recorded in docs/provenance.md" —— `docs/provenance.md` 只有 4 段政策说明，没有逐格式事实的来源与置信度清单 |
| P10 | `public/` 是否只放真实样本 | **混放 1 个合成样本** | `samples/two-column-cc0.csv` 是 7 行手写假数据（作者自建），但 `tests/corpus/README.md` 把 `public/` 定义为"非合成样本的入口"。它不是 L2 用例，只是通道自检，容易被当成第 5 个真机样本计数 |
| P11 | 署名文本是否准确 | **1 处错误** | `.../zenodo-25309364-jwst-netcdf/...nc` 的 `attribution` 写"super-Earth HD 189733 b"，上游记录标题是 "HD 15337 b" |
| P12 | 许可标识是否规范 | **1 处不规范** | `external/manifest.json` 的 NIST 条目写 `"license": "NIST/Combletz, all rights reserved"`，机构名应为 Coblentz，且不是 SPDX 标识（外部清单不校验白名单，故不触发失败，只是读者无法机器识别） |
| P13 | 唯一一条 NetCDF 真机证据的稳定性 | **依赖可选依赖** | 该样本是 NetCDF-4（HDF5 容器），`test_corpus_l2.py` 在缺 `h5py` 时 `pytest.skip`。`capabilities.md` 无条件写"真实样本"，numpy-only 环境下这条证据实际不执行（CI 的 `--require-extras` 那一档能兜住，但对外表述没有说明这个前提） |

---

## 二、五个声明源的对照（谁说了什么）

| 格式（键） | 入库事实 | `PROVENANCE.json` | `docs/capabilities.md` | `docs/formats/README.md`（矩阵） | 格式页 | 包 README |
|---|---|---|---|---|---|---|
| `spectral-table` | 2 个真实文件 + `expect` | L2 用例 | 真实样本 ✅ | synthetic (experimental) ❌ | 仅合成样本 ❌ | stable（与 experimental 冲突）❌ |
| `netcdf` | 1 个真实文件 + `expect` | L2 用例 | 真实样本 ✅ | `-` ⚠️ | 合成样本；真实文件未验证 ❌ | stable ✅（但未写样本） |
| `raman-open-database` | 1 个真实文件 + `expect` | L2 用例 | 真实样本 ✅ | `-` ⚠️ | 合成样本；真实文件未验证 ❌ | stable ✅（但未写样本） |
| `bruker-topspin` | 1 个目录数据集 + `expect` | L2 用例 | 真实样本 ✅ | synthetic (experimental) ❌ | experimental（合成样本）❌ | experimental (synthetic samples only) ❌ |
| `jcamp-dx` | 1 个真实文件，当前读不了 | known-gap 记录 | 合成样本 ⚠️ | `-` | `Status: implemented`，不支持清单未含 NTUPLES `##DATA TABLE= (X++(R..R))` | stable |
| `ocean-optics-text` / `-procspec` | 无 | 无记录 | 合成样本 | `-` | 合成样本 | stable ❌ |

只有 `docs/capabilities.md` 与入库事实一致；`docs/formats/README.md` 是生成物，无法表达 L2。

---

## 三、缺失样本清单

72 个已注册格式键中，**65 个没有任何真实世界证据**（既无入库样本，也无外部清单条目）。有记录的只有 7 个：`raman-open-database`、`bruker-topspin`、`spectral-table`、`netcdf`（L2），`jcamp-dx`（真实缺口），`mzml` / `matlab`（外部清单，均阻塞在读取缺口）。

### A. 插件已标 `experimental=True`，零真实样本（30）

`agilent-cary`、`agilent-chemstation`、`agilent-uvprobe`、`agilent-varian-nmr`、`avantes-ascii`、`bruker-bes3t`、`bruker-brml`、`bruker-dpt`、`bruker-xrd-raw`、`emsa-msa`、`envi-cube`、`envi-sli`、`horiba-l6m`、`horiba-labspec`、`jasco-jws`、`jeol-jdf`、`nexus`、`npy`、`openspecy-rds`、`perkinelmer-sp`、`rigaku-rasx`、`scio`、`shimadzu-uvprobe`、`specs-xml`、`spectral-evolution-sed`、`usgs-aref`、`vamas-xps`、`viavi-micronir-sam`、`xrd-ascii`、`xrdml`

### B. 插件未标 experimental、零真实样本（35，对外最容易被误读为已验证）

`allotrope-adf`、`allotrope-asm`、`animl`、`asd`、`avantes-binary`、`bruker-opus`、`buchi-nircal`、`csv`、`digitalsurf`、`excel`、`felix-f750`、`fgi-hdf5-xml`、`foss-nsas-da`、`foss-winisi`、`foss-winisi-text`、`hamamatsu-img`、`hdf5`、`metrohm-vision`、`mfr-sun-photometer`、`microtops-sun-photometer`、**`ocean-optics-procspec`**、**`ocean-optics-text`**、`parquet`、`pp-systems-unispec`、`renishaw-wdf`、`shimadzu-native`、`siware-api`、`siware-neospectra`、`spectral-matrix`、`svc-ger-sig`、`thermo-grams`、`thermo-omnic`、`trivista-tvf`、`unscrambler`、`viavi-micronir-csv`

### C. 有真实缺口但没写进文档（1）

`jcamp-dx`：Bruker TopSpin 6.0 NTUPLES 导出被拒（`##DATA TABLE= (X++(R..R))`），格式页与能力清单都没提这条现实世界的拒绝路径。

---

## 四、优先补样本清单（Top 10）

排序依据：用户遇到概率 × 补一条样本能带来的结论变化 × 许可风险。

| # | 格式 | 为什么优先 | 需要的文件 | 可替代公开源（许可需逐文件核对） |
|---|---|---|---|---|
| 1 | `ocean-optics-procspec` | 唯一"有文档、无样本、无外部来源"的二进制 ZIP+XML 容器；签名校验、数组截断、核心处理器命名全无真机核对 | 任意 OceanView 导出的 `.ProcSpec`（含 `ps_*.xml`、`OOIVersion.txt`，最好带 `OOISignatures.xml`） | Zenodo/figshare 中标注 CC-BY 的 DRS/反射光谱数据包；厂商 OceanView 安装目录自带的示例档案（许可不明，只能走 `external`） |
| 2 | `ocean-optics-text` | 与 1 同族，是 Ocean Optics 最常见的落盘形式；Jaz 五列与 `Master.Transmission` 变体都无真机文件 | `SpectraSuite Data File` / `Jaz Data File` / `*.Master.Transmission` 各 1 个 | 同上；实验室可自行导出并用 CC-BY 释出 |
| 3 | `envi-sli` | 光谱库格式，公开领域数据最集中；且能同时喂 `envi-cube`、`spectral-matrix` | `.sli` + `.hdr`（float32，含波长表） | USGS Spectral Library v7（美国联邦政府作品，通常视为公有领域），ASCII 与 ENVI 两种形态都有 |
| 4 | `bruker-opus` | 最常见 FTIR 容器、块目录 + 多块 role 逻辑全靠合成契约；插件未标 experimental，读者会当成已验证 | `.0` / `.1` 一组（含 status + data 块，最好一个样品一个背景） | Zenodo 上 CC-BY-4.0 的 FTIR 透射/ATR 数据集（体积可达上百 MB，按最小子集入库） |
| 5 | `thermo-omnic` | `.spa/.spg/.srs` 是 Thermo 主力格式，OMNIC 容器解析无真机核对 | 1 个 `.spa` + 1 个 `.spg`（组） | 公开 IR 教学数据集、Zenodo CC-BY IR 数据包 |
| 6 | `thermo-grams` | 有写支持，`.spc` 生态最广；TXYXYS 目录失效回退路径明确"未用真实文件验证" | 1 个 0x4B 单谱 + 1 个 0x4D 旧格式 | 公开 `.spc` 光谱库（注意 NIST 系 only 不可入库，只能 external） |
| 7 | `renishaw-wdf` | 文档零样本声明 + 包 README `stable` + 矩阵空白，三重"看起来已验证"；WDF 是块链结构，`DATA/XLST/ORGN` 布局只由合成样本支撑 | 1 个单谱 `.wdf` + 1 个地图 `.wdf` | Zenodo CC-BY-4.0 拉曼数据集（生物组织/碳材料类记录常见 WDF 导出）；否则请 Renishaw WiRE 用户按 own-file 方式提供 |
| 8 | `vamas-xps` | ISO 14976 结构复杂（多区域、多变量），合成样本无法证明真机变体 | 1 个多区域 `.vms`（含 `experiment variable` 与 region block） | NPL / VAMAS 公开参考数据（英国 Crown copyright，需核对）；大学 XPS 公开数据集（CC-BY） |
| 9 | `bruker-xrd-raw` | v4 段链 + `datumSize` 未定字段；现在完全靠合成合约 | 1 个 `RAW4.00` 粉末衍射 `.raw` | Zenodo CC-BY 的 PXRD 原始数据（Bruker D8 输出） |
| 10 | `agilent-chemstation` | `.ch`/`.uv` 时间轴单位刚在 1.6.0 改过，却没有真机文件兜底 | 1 个 `.ch`（多信号）+ 1 个 `.uv` | 公开 UV-Vis 动力学数据集；Agilent 用户按 own-file 提供 |

`jeol-jdf`、`jasco-jws`、`horiba-labspec`、`perkinelmer-sp`、`shimadzu-native`、`buchi-nircal`、`felix-f750`、`siware-*`、`svc-ger-sig`、`asd` 属厂商封闭格式，公开源基本不存在，只能靠用户/厂商给文件或走 `external` 清单登记哈希。

---

## 五、需要你或厂商提供的清单

**只有你能做的（own-file 通道）**

1. 任意一台在用仪器导出的原始文件各 1 份，放进 `tests/fixtures/local/` 并把 `SPECTRA_IO_LOCAL_FIXTURES` 指过去 —— 立刻能证明 reader 在真机数据上可用，但**还不能**升级对外表述（不能入库）。
2. 若希望升级为可公开的 L2：确认你可以对该文件做 CC0/CC-BY 释出，并签一份可引用的授权说明（邮件即可），然后走 `public/` + `PROVENANCE.json`。
3. Ocean Optics 用户请优先给 `.ProcSpec` 与 Jaz 五列导出，这是当前最空的一格。

**需要厂商或数据方的**

1. Renishaw（WiRE `.wdf`）、JASCO（`.jws`）、JEOL（`.jdf`）、Büchi（`.nir`）、Si-Ware、SVC/GER：公开示例文件 + 明确的再分发许可。
2. Thermo Fisher（`.spa/.spg/.srs/.spc`）、Bruker（OPUS `.0`、RAW v4、BRML）：官方测试文件或允许引用的公开样例。
3. USGS（splib07）与 NPL/VAMAS：确认样本的版权声明与引用要求。

**建议同时修掉的对外表述（需要改文档，不属于本次只读范围）**

1. `docs/capabilities.md` 之外的三处（矩阵生成器、4 个格式页、2 个包 README）以入库事实为准重写，或直接由 `PROVENANCE.json` 派生。
2. `PROVENANCE.json` 的 `note` 去掉 `docs/testing/sample-roadmap.md`，改指向 `tests/corpus/README.md` 或 `docs/capabilities.md`。
3. 在 `tests/corpus/README.md` 里补 L1/L2/L3 的定义，并把 `test_sample_gap.py` 改成实际存在的文件名。
4. `NOTICE` 补一段"第三方样本署名"并在措辞上区分"不分发厂商原始文件"与"包含许可允许再分发的仪器数据"，同时修正对 `docs/provenance.md` 的承诺。
5. `public/samples/two-column-cc0.csv` 移到 `tests/fixtures/`（它是合成样本），避免与真机样本混计。
6. 14 个包 README 的 `stable` 与插件 `experimental` 二选一对齐。
