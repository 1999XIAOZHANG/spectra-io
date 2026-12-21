# 二进制格式对外状态审查（FT-IR / Raman 方向）

- 仓库：`1999XIAOZHANG/spectra-io` @ `main`，commit `0e969bd`，版本 1.6.0（已停止 PyPI 发布）
- 审查范围：Bruker OPUS / DPT、Thermo OMNIC、Thermo GRAMS-SPC、PerkinElmer `.sp`、JASCO `.jws`、
  Renishaw `.wdf`、Agilent（cary / chemstation / uvprobe / varian-nmr）、Horiba LabSpec，
  以及与其交叉的 Shimadzu native `.spc`、Ocean Optics `.ProcSpec` 的缺口标注与样本 provenance
- 方法：只读静态比对（README ↔ `docs/formats/*.md` ↔ `docs/capabilities.md` ↔ `constants.py` ↔ `reader.py` ↔ registry/entry-point）。
  本沙箱无网络、无 numpy，`uv sync` 无法解析依赖，因此**未运行 pytest / ruff**，结论均来自代码与文档逐行比对
- 未做任何修改、commit、push；本文件是审查产物，未跟踪、可直接删除

结论速览：**1 个格式完全通过**（Agilent Cary）；3 个只有建议级问题（Agilent Varian NMR、Agilent ChemStation、Renishaw WDF）；
其余 8 个存在实质问题，其中 4 项应优先修
（`.0`–`.9` 扩展名兜底、`PE ` 三字节魔数、`.kin` 厂商归属、OPUS compact 块与文档相反）。

---

## 0. 汇总

| 格式 | 结论 | 主要问题（编号） |
|---|---|---|
| Bruker OPUS | 问题 | P1 状态过标；P2 扩展名兜底抢文件；P3 compact 块与文档相反；P4 `.dpt` 文档自相矛盾 |
| Bruker DPT | 通过（旁及） | 只在 OPUS 文档里被错误描述为“未实现”（P4） |
| Thermo OMNIC | 问题 | P5 `.srsx` 声明不一致；P6 `.srs` 锚点符号写错；P7 key 82 未解码却列入表；P8 `.spg` Z 轴回退未写；P9/P26 实测样本未登记 |
| Thermo GRAMS/SPC | 问题 | P10 格式页写“只读”但插件可写；P11 无检测章节；P12b 未知 `.spc` 归到 Galactic 并报误导错误；P12c `.spn` 无差异处理 |
| PerkinElmer `.sp` | 问题 | P13 README stable ↔ experimental；P14 `PE ` 三字节魔数过宽（可抢非 PEDS 文件） |
| JASCO `.jws` | 问题 | P13b 同类状态冲突；P15 同文档自相矛盾（“无真实文件”↔“三个样本反推”）；P16 单位启发式未标注 |
| Renishaw `.wdf` | 基本通过（1 项） | P18 Y 单位码 16 文档写 `counts`、代码输出 `px` |
| Agilent ChemStation | 通过（2 项建议） | P19 `.uv` 诚实但 `.ch` 同样未核实的 ms 假设无标注；P20 真实样本未登记 |
| Agilent UV-Probe `.kin` | 问题 | P21 厂商归属为 Agilent，证据指向 Shimadzu UVProbe；P22 仍缺 magic/detector |
| Agilent Cary | 通过 | — |
| Agilent Varian NMR | 通过（1 项建议） | P23 目录型插件在矩阵里显示为 `.fid` 扩展名 |
| Horiba LabSpec | 问题 | P13c 同类状态冲突 + README 少列 `.l6s`/`.xml`；P24 capabilities 与插件冲突 |
| Shimadzu native `.spc` | 基本通过（1 项） | P20b `真实文件为降序` 与“未交叉验证”自相矛盾、无清单登记；P1c 状态 |
| Ocean Optics `.ProcSpec` | 通过（1 项） | P25 “Ocean `.spc`”归属表述含糊、重复词 |
| 样本 provenance | 问题 | P26 外部清单缺条目；P27 `PROVENANCE.json` 引用不存在的文档 |
| 状态字段机制 | 问题 | P28 README `Status` 无生成/校验，已多处漂移；P29 扩展名兜底无清单；P30 语义不统一 |

---

## 1. Bruker OPUS（`packages/formats/bruker/opus`）

通过项
- 注册与 sniff 契约正确：[__init__.py:10-19](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/__init__.py#L10-L19) 声明 magic `0A0AFEFE` + `PRIORITY_FORMAT_MAGIC`，
  与 [constants.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/constants.py#L13) 一致。
- 角色/主信号选择与文档一致：[reader.py:368-389](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/reader.py#L368-L389) ↔ [opus.md:49-61](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/opus.md#L49-L61)。
- `NPT` 取点数、`CSF` 缩放、`linspace(FXV,LXV)`：[reader.py:322-353](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/reader.py#L322-L353) ↔ [opus.md:39-45](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/opus.md#L39-L45)。

问题
- **P1（中）README 状态过标**：`Status | stable`（[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/README.md#L15)）但插件未声明 `experimental`、语料里没有任何 OPUS 真实文件
  （[docs/formats/README.md:19](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md#L19) Evidence 为 `-`，[capabilities.md:33](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L33) 写“合成样本”）。
  建议：README 状态字段改为由 `plugin.experimental` 生成的 `stable(synthetic only)` 派生值，或直接写“experimental (synthetic samples only)”。
- **P2（高）`.0`–`.9` 纯扩展名兜底会抢非 OPUS 文件**：[__init__.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/__init__.py#L13) 把 `.0`…`.9` 全部登记为扩展名，而 [sniff.py:114-119](file:///workspace/spectra-io-twcsw55y/packages/core/src/spectra_io/sniff.py#L114-L119)
  在魔数未命中时仍给 `EXTENSION_SCORE=100`，[sniff.py:146-152](file:///workspace/spectra-io-twcsw55y/packages/core/src/spectra_io/sniff.py#L146-L152) 只按 priority 决胜；
  `.0`–`.9` 没有任何 fallback 插件竞争，于是任何 `data.0`/`split.3` 都被判给 bruker-opus，再由
  [reader.py:107-111](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/reader.py#L107-L111) 抛 `FormatError`，用户看到“OPUS 文件损坏”而不是 `UnknownFormatError`。
  建议：加 `detector`（校验 24 字节头 + 目录项合理性、`start>0`、`size_words` 不为负），让扩展名只做辅助证据；
  或在 `docs/formats/bruker/opus.md` 增补“检测规则”一节并明确该兜底行为。
- **P3（高）compact 块（`pos5==4`）与文档相反**：[constants.py:147](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/constants.py#L147) 的 `is_data` 只排除 `pos5 in (2,5)`，
  `pos5==4`（`CODE_5` 的 `compact`，见 [constants.py:84-88](file:///workspace/spectra-io-twcsw55y/packages/formats/bruker/opus/src/spectra_io_bruker_opus/constants.py#L84-L88)）会被当作裸 float32 解成 Signal；
  而 [opus.md:78](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/opus.md#L78) 与 [capabilities.md:176](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L176) 都写“Compact 数据块未实现”。
  建议：`is_data` 排除 `pos5==4`（或显式实现 compact 解码），二者必须一致；当前行为是**静默给出错误数值**。
- **P4（中）`.dpt` 文档自相矛盾**：[opus.md:10](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/opus.md#L10) 说 `.dpt` 由 `spectra-io-bruker-dpt` 读取，
  同文件 [opus.md:77](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/opus.md#L77) 和 [capabilities.md:175](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L175) 又说“`.dpt` 文本格式未实现（缺少权威规格）”。
  实际 `bruker/dpt` 插件已注册且 [dpt.md](file:///workspace/spectra-io-twcsw55y/docs/formats/bruker/dpt.md#L1-L12) 写了规格。
  建议：删掉 `opus.md:77` 与 `capabilities.md:175` 这两条过期缺口。

---

## 2. Thermo OMNIC（`packages/formats/thermo/omnic`）

通过项
- 任务书里“`.spg`/`.srs` 未注册到公开 API”的缺口**已闭合**：[__init__.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/__init__.py#L13) 声明 `.spa/.spg/.srs`，
  [test_registration.py:275-278](file:///workspace/spectra-io-twcsw55y/tests/conformance/test_registration.py#L275-L278) 有回归。
- 容器按内容判定、扩展名不符只写 `omnic.extension_mismatch`：[reader.py:83-123](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/reader.py#L83-L123) ↔ [omnic.md:18-37](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L18-L37)。
- 干涉图作为额外 Signal：[reader.py:195-217](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/reader.py#L195-L217) ↔ [omnic.md:91-93](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L91-L93)。

问题
- **P5（中）`.srsx` 三处声明不一致**：`description` 宣称 `.srsx`（[__init__.py:17](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/__init__.py#L17)）、
  常量接受它（[constants.py:16](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/constants.py#L16)、[constants.py:28](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/constants.py#L28)、[constants.py:33](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/constants.py#L33)），
  但 `extensions` 不含（[__init__.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/__init__.py#L13)），README 也不提（[README.md:11](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/README.md#L11)）。
  [omnic.md:14-16](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L14-L16) 解释了“签名足够所以不写进 extensions”，但 README 没有这层说明；
  同时 [test_registration.py:275](file:///workspace/spectra-io-twcsw55y/tests/conformance/test_registration.py#L275) 名为 `registers_every_readable_extension` 却只断言三个。
  建议：要么把 `.srsx` 加进 `extensions`（签名相同，加了不会扩大误判面），要么改测试名并在 README 增一行说明。
- **P6（中）`.srs` 锚点偏移符号写错**：[capabilities.md:218](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L218) 写“数据区=锚点3+60”，
  代码是 `anchors[2] + ANCHOR_TO_DATA`，而 `ANCHOR_TO_DATA = -60`（[constants.py:92-93](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/constants.py#L92-L93)、
  [reader.py:302-303](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/reader.py#L302-L303)）。建议改为 `锚点3−60`。
- **P7（低）key 82 只进文档不进代码**：[omnic.md:59](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L59) 把 `82`（Experiment Information）列进键码表，
  但 [constants.py:54-61](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/constants.py#L54-L61) 无此键、[reader.py:434-442](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/reader.py#L434-L442) 不读。建议表内标“未解码”。
- **P8（低）`.spg` 的 Z 轴回退未写进文档**：[capabilities.md:217](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L217) 与 [omnic.md:94-95](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L94-L95) 写“Z 轴为采集时间”，
  实际 [reader.py:241-266](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/reader.py#L241-L266) 在 title 载荷 <260 字节或时间戳 ≤1e8 时退回**谱序号**且 `unit=None`。
  建议在“已知缺口”里补这条降级规则。
- **P9（中）真实样本观察未登记**（并入 P26）：[omnic.md:85](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L85)“实测 6000.04 → 649.90”、[omnic.md:96](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L96)“谱头 +0 实测为 3”。

---

## 3. Thermo GRAMS / Galactic SPC（`packages/formats/thermo/grams`）

通过项
- ZIP 误判防护有代码、有测试、有注释：[reader.py:40-62](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/reader.py#L40-L62)、
  [test_detection.py:48-71](file:///workspace/spectra-io-twcsw55y/tests/conformance/test_detection.py#L48-L71)。
- 与 Shimadzu `.spc` 互斥正确：`detect` 排除 ZIP、Shimadzu `detect` 排除 Galactic 版本字节
  （[shimadzu/native/reader.py:86-87](file:///workspace/spectra-io-twcsw55y/packages/formats/shimadzu/native/src/spectra_io_shimadzu_native/reader.py#L86-L87)）。
- 三版本与定点/浮点解码：[reader.py:279-448](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/reader.py#L279-L448) ↔ [grams.md:12-82](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/grams.md#L12-L82)。

问题
- **P10（高）格式页把可写格式写成只读**：[grams.md:3](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/grams.md#L3) `Status: implemented (read)`，
  但插件有 writer（[__init__.py:12](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/__init__.py#L12)）、README 写 `read + write`（[README.md:12](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/README.md#L12)）、
  矩阵写 `write=yes`（[docs/formats/README.md:71](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md#L71)）、[capabilities.md:34](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L34) 写 ✅。
  `grams.md` 全文也没有任何“写出”章节，写出限制（仅 `0x4B` 小端 IEEE float32、不写日志块、不写 `TXYXYS`、`Z` 只取 `dataset.z`）
  只散落在 [capabilities.md:208-209](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L208-L209)。
  建议：`grams.md` 增“写出”一节，Status 改 `implemented (read/write)`，并把 writer 的单位码映射（[writer.py:20-53](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/writer.py#L20-L53)）与读表对齐说明。
- **P11（中）缺“检测”章节**：`grams.md` 没有任何检测规则，而本格式的检测最容易被误解——
  magic 为空、只靠 `detector`（[__init__.py:14](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/__init__.py#L14)），并显式排除 ZIP。
  建议：照 `perkinelmer/sp.md:17-24` 的体例补一节，写明 `.spc` 与 Shimadzu 的分流顺序。
- **P12b（中）未知 `.spc` 被 Galactic 认领且错误信息误导**：扩展名同分时 [sniff.py:146-152](file:///workspace/spectra-io-twcsw55y/packages/core/src/spectra_io/sniff.py#L146-L152) 按 priority 取 `thermo-grams`（10 < 20），
  第三方 `.spc` 会收到 [reader.py:105-109](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/reader.py#L105-L109) 的“byte 01 must be either 4B, 4C or 4D”。
  建议：错误信息里补一句“也可能是 Shimadzu UVProbe 或其它厂商的 `.spc`，可尝试 `format=\"shimadzu-native\"`”。
- **P12c（低）`.spn` 与 `.spc` 无区别对待**：`extensions` 含 `.spn`（[__init__.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/thermo/grams/src/spectra_io_thermo_grams/__init__.py#L13)）、[grams.md:10](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/grams.md#L10) 称其为多点文件，
  但 reader/writer 不为 `.spn` 做任何分支（写出恒为 `.spc` 布局）。建议文档注明“按同一布局读写”。

---

## 4. PerkinElmer `.sp`（`packages/formats/perkinelmer/sp`）

通过项
- 二进制 `PEPE` / ASCII `PEDS` 双变体、块树与载荷类型码与文档一致
  （[reader.py:55-273](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/reader.py#L55-L273) ↔ [sp.md:17-49](file:///workspace/spectra-io-twcsw55y/docs/formats/perkinelmer/sp.md#L17-L49)）。
- 递减轴归一 + `x.reversed`：[reader.py:103-106](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/reader.py#L103-L106)。

问题
- **P13（中）README 状态与插件相反**：[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/README.md#L15) `Status | stable`，
  但 [__init__.py:19](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/__init__.py#L19) `experimental=True`，格式页 [sp.md:3](file:///workspace/spectra-io-twcsw55y/docs/formats/perkinelmer/sp.md#L3) 也写 experimental。
  建议：README 改为 `experimental (synthetic samples only)`。
- **P14（高）`PE ` 三字节魔数过宽**：[constants.py:13](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/constants.py#L13) 把 `MAGIC_ASCII = b"PE "` 作为**格式魔数**注册（[__init__.py:14](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/__init__.py#L14)），
  魔数命中直接给 `MAGIC_SCORE=1000`（[sniff.py:114](file:///workspace/spectra-io-twcsw55y/packages/core/src/spectra_io/sniff.py#L114)），与扩展名无关；
  而 reader 还要求首 200 字节含 `PEDS`（[reader.py:50](file:///workspace/spectra-io-twcsw55y/packages/formats/perkinelmer/sp/src/spectra_io_perkinelmer_sp/reader.py#L50)），
  文档 [sp.md:15](file:///workspace/spectra-io-twcsw55y/docs/formats/perkinelmer/sp.md#L15) 也写“`PE ` **且**首部含 `PEDS`”。
  即：**注册的证据比文档和 reader 都宽**，任何以 `PE ` 开头的文本/二进制都会被本插件抢走并报 `FormatError`。
  建议：把 `MAGIC_ASCII` 从 `magic` 移到 `detector`（`head.startswith(b"PE ") and b"PEDS" in head[:200]`），
  或把魔数拉长到固定横幅前缀（合成样本见 [fixtures_gen/perkinelmer_sp.py:72](file:///workspace/spectra-io-twcsw55y/tools/fixtures-gen/src/fixtures_gen/perkinelmer_sp.py#L72) `PE UV       SUBTECH     SPECTRUM    ASCII       PEDS`），
  并在 [sp.md:51-55](file:///workspace/spectra-io-twcsw55y/docs/formats/perkinelmer/sp.md#L51-L55) 记录这条约束。

---

## 5. JASCO `.jws`（`packages/formats/jasco/jws`）

通过项
- 容器声明方式正确：`container=OLE2` + 无魔数（[__init__.py:14-18](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/__init__.py#L14-L18)），符合 `registry.py:47-53` 的约定，且 [test_detection.py:74-99](file:///workspace/spectra-io-twcsw55y/tests/conformance/test_detection.py#L74-L99) 覆盖与 `.kin` 的互斥。
- 流名/偏移与文档一致：[reader.py:41-96](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/reader.py#L41-L96) ↔ [jws.md:20-35](file:///workspace/spectra-io-twcsw55y/docs/formats/jasco/jws.md#L20-L35)。

问题
- **P13b（中）README 状态与插件相反**：[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/README.md#L15) `stable` ↔ [__init__.py:19](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/__init__.py#L19) `experimental=True`。
- **P15（中）同一格式页自相矛盾**：[jws.md:40](file:///workspace/spectra-io-twcsw55y/docs/formats/jasco/jws.md#L40)“仅合成样本，无真实文件验证”
  vs [jws.md:44](file:///workspace/spectra-io-twcsw55y/docs/formats/jasco/jws.md#L44)“`DataInfo` 布局只由三个样本反推”。若那三个样本是真实文件，
  必须按 [provenance.md:15-17](file:///workspace/spectra-io-twcsw55y/docs/provenance.md#L15-L17) 登记（见 P23）；若只是合成样本，删掉“反推”措辞。
- **P16（中）单位启发式未落进 metadata/provenance**：[reader.py:83](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/reader.py#L83) 用轴范围猜 `nm`/`cm-1`，
  直接写进 `x.unit`（[reader.py:86](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/reader.py#L86)）与 `Axis.unit`（[reader.py:111](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/reader.py#L111)）。
  文档 [jws.md:33-34](file:///workspace/spectra-io-twcsw55y/docs/formats/jasco/jws.md#L33-L34) 承认“未经厂商文档确认”，但数据侧看不出这是猜测。
  建议：写 `metadata["jasco.x_unit_source"]="axis_range_heuristic"` 并进 provenance notes（与 ChemStation 的 `time_unit_unverified` 同一风格）。
- **P17b（低）多通道递减轴不归一**：[reader.py:98-101](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/reader.py#L98-L101) 只在 `y.ndim == 1` 时反转，
  多通道保持递减且不写 `x.reversed`；与 OPUS/WDF/PerkinElmer 的统一约定不一致，文档未说明。
- **P17c（低）`OLE_MAGIC` 与 core 重复**：[constants.py:10](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/constants.py#L10) 复制了 OLE2 签名（core 侧在 `probe.OLE2_SIGNATURE`），
  与“constants.py 是唯一真源”的表述（[constants.py:1-5](file:///workspace/spectra-io-twcsw55y/packages/formats/jasco/jws/src/spectra_io_jasco_jws/constants.py#L1-L5)）冲突；读者可改为导入 core 常量。

---

## 6. Renishaw `.wdf`（`packages/formats/renishaw/wdf`）

通过项
- 块链与头部字段、`DATA`/`XLST`/`YLST` 语义一致：[reader.py:43-135](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/src/spectra_io_renishaw_wdf/reader.py#L43-L135) ↔ [wdf.md:5-61](file:///workspace/spectra-io-twcsw55y/docs/formats/renishaw/wdf.md#L5-L61)。
- `ORGN`/`WMAP` 只登记存在性（`has_navigation`/`has_map`）：[reader.py:240-243](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/src/spectra_io_renishaw_wdf/reader.py#L240-L243) ↔ [wdf.md:65-67](file:///workspace/spectra-io-twcsw55y/docs/formats/renishaw/wdf.md#L65-L67)，**诚实**。
- 多谱序列轴为谱序号：[reader.py:118-120](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/src/spectra_io_renishaw_wdf/reader.py#L118-L120) ↔ [wdf.md:61](file:///workspace/spectra-io-twcsw55y/docs/formats/renishaw/wdf.md#L61)。

问题
- **P18（中）Y 单位码 16 文档与代码不一致**：[wdf.md:54](file:///workspace/spectra-io-twcsw55y/docs/formats/renishaw/wdf.md#L54) 写“Y 轴：16=counts”，
  代码复用 X 表 [reader.py:108](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/src/spectra_io_renishaw_wdf/reader.py#L108)，而 [constants.py:63](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/src/spectra_io_renishaw_wdf/constants.py#L63) 的 `16` 是 `px`，
  即 Y 单位 16 会输出 `y.unit="px"`。建议：要么给 Y 建独立映射表，要么把文档改成与表一致。
- **P1b（低）状态**：`stable`（[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/renishaw/wdf/README.md#L15)）但只有合成样本（[capabilities.md:38](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L38)），无真实 `.wdf`。

---

## 7. Agilent ChemStation `.ch` / `.uv` / `.D`

通过项
- **`.uv` 时间单位的缺口标注是全场最诚实的**：[constants.py:113-122](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/constants.py#L113-L122)（毫秒依据、24 h 上限）、
  [uv.py:251-270](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/uv.py#L251-L270)（四条一致性条件）、
  [chemstation.md:127-144](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L127-L144)+[274-284](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L274-L284)（已知缺口）三层一致；
  无法确认时保留原始整数并标 `time_unit_unverified`（[uv.py:218-219](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/uv.py#L218-L219)）。
- `.uv` scaling 不在头部这一点明确标注（[chemstation.md:276-279](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L276-L279)、[uv.py:211-212](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/uv.py#L211-L212)）。
- 检测三重命中、`.d` 不进 extensions、`acqus`/`procpar` 让位：[__init__.py:22-60](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/__init__.py#L22-L60) ↔ [chemstation.md:161-193](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L161-L193)。
- README 状态与插件一致（experimental）：[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/README.md#L15) ↔ [__init__.py:74](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/__init__.py#L74)。

问题（建议级）
- **P19（中）`.ch` 的“毫秒”假设没有同等保护**：[ch.py:271](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/chemstation/src/spectra_io_agilent_chemstation/ch.py#L271) 无条件 `linspace(first_ms,last_ms,count)/60000`，
  文档把 `0x11A/0x11E` 直接写成“首个/末个保留时间（ms）”（[chemstation.md:49-50](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L49-L50)、[74-75](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L74-L75)），
  [capabilities.md:130-134](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L130-L134) 也只写“单位 min”。既然 `.uv` 的单位靠样本核对才敢写，
  `.ch` 应同样标注依据（或同样加 `time_unit_unverified` 分支）。
- **P20（中）真实样本未登记**（并入 P26）：[chemstation.md:129-131](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L129-L131) 与 [299-300](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L299-L300) 明确说用过一次采集样本做 CSV 核对。

---

## 8. Agilent UV-Probe `.kin`（`packages/formats/agilent/uvprobe`）

通过项
- 检测规则的自我描述准确：[uvprobe.md:12-24](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/uvprobe.md#L12-L24) 与 [__init__.py:10-21](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/src/spectra_io_agilent_uvprobe/__init__.py#L10-L21) 完全对应（无 magic、无 detector、容器门槛、扩展名 100+10 分）。
- 已知缺口写得很细（[uvprobe.md:73-80](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/uvprobe.md#L73-L80)）。

问题
- **P21（高）厂商归属为 Agilent，证据指向 Shimadzu UVProbe**：
  - 对外声明：[README.md:3](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/README.md#L3)、[README.md:10](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/README.md#L10)、[__init__.py:11-12](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/src/spectra_io_agilent_uvprobe/__init__.py#L11-L12)、
    `producer="Agilent UV-Probe"`（[reader.py:114](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/src/spectra_io_agilent_uvprobe/reader.py#L114)）、[uvprobe.md:1](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/uvprobe.md#L1)、catalogue `agilent-uvprobe` vendor=Agilent。
  - 反向证据：本插件与 `shimadzu-native` 用**同一** 存储正则、同一组流名与同一模式码
    （[agilent/uvprobe/reader.py:25](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/uvprobe/src/spectra_io_agilent_uvprobe/reader.py#L25) vs [shimadzu/native/constants.py:21-36](file:///workspace/spectra-io-twcsw55y/packages/formats/shimadzu/native/src/spectra_io_shimadzu_native/constants.py#L21-L36)）；
    且 [shimadzu/native.md:51-52](file:///workspace/spectra-io-twcsw55y/docs/formats/shimadzu/native.md#L51-L52) 把“动力学 `.kin`”列为 **UVProbe** 自己的文件类型（只是本插件不解析）。
  建议：确认 `.kin` 的真实厂商后改名或合并；短期至少在 README/格式页/provenance 里写“厂商归属未核实，疑似 Shimadzu UVProbe”。
- **P22（中）仍缺 magic/detector**：任务书里“Agilent 插件缺少注册与 magic/detector”这一项，`cary` 已补齐（[cary/__init__.py:14-15](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/cary/src/spectra_io_agilent_cary/__init__.py#L14-L15)），
  `uvprobe` 仍是“任意 OLE2 + `.kin`”。建议补一个 detector：要求 OLE2 且目录里出现 `DataStorage*/DataSetGroup/DataSet*` 路径（与 Shimadzu 相同的判据即可），把误判从“内容无关”收紧到“结构匹配”。

---

## 9. Agilent Cary `.dsw` / `.bsw`

通过项
- 状态自洽：[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/cary/README.md#L15) experimental ↔ [__init__.py:20](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/cary/src/spectra_io_agilent_cary/__init__.py#L20) ↔ [cary.md:3](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/cary.md#L3)。
- 魔数足够特异（`\x11Varian UV-VIS-NIR`，[constants.py:15-17](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/cary/src/spectra_io_agilent_cary/constants.py#L15-L17)），且另有 detector 兜底。
- 无真实样本的事实写明（[cary.md:100](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/cary.md#L100)）。**通过**。

---

## 10. Agilent / Varian NMR `.fid/`

通过项
- 目录型契约正确：`supports_files=False` + `directory_entries` + `directory_detector`（[__init__.py:27-40](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/varian-nmr/src/spectra_io_agilent_varian_nmr/__init__.py#L27-L40)），裸 `.fid` 文件不会被抢。
- 状态与“无真实文件”声明一致：[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/agilent/varian-nmr/README.md#L15)、[varian-nmr.md:82](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/varian-nmr.md#L82)。

问题（建议级）
- **P23（低）矩阵里 `.fid` 看起来像文件扩展名**：[docs/formats/README.md:10](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md#L10) 的 Extensions 列写 `.fid`，
  读者会以为 `read_dataset("x.fid")` 可读（实际只有目录）。建议在矩阵里写成 `.fid/`（目录），或由 generator 对 `supports_files=False` 加后缀 `(dir)`。

---

## 11. Horiba LabSpec（`packages/formats/horiba/labspec`，Raman）

通过项
- 三种文本布局 + `.l6s` + XML 分支与格式页一致：[labspec.md](file:///workspace/spectra-io-twcsw55y/docs/formats/horiba/labspec.md) ↔ `__init__.py:8` 的导出集合。

问题
- **P13c（中）README 与插件/矩阵不一致**：README 只列 `.txt` `.dat`（[README.md:11](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/README.md#L11)）、标题叫“text export reader”（[README.md:3](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/README.md#L3)），
  但 [constants.py:17](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/src/spectra_io_horiba_labspec/constants.py#L17) 是 `(".txt",".dat",".l6s",".xml")`，矩阵 [docs/formats/README.md:36](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md#L36) 也列四项。
  另外 `Status | stable`（[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/README.md#L15)）↔ [__init__.py:20](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/src/spectra_io_horiba_labspec/__init__.py#L20) `experimental=True`。
- **P24（低）`capabilities.md` 与插件能力描述冲突**：[capabilities.md:538](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L538) 写“LabSpec XML 导出均无分支”，
  但插件有 `parse_labspec_xml`（[__init__.py:8](file:///workspace/spectra-io-twcsw55y/packages/formats/horiba/labspec/src/spectra_io_horiba_labspec/__init__.py#L8)）且声明 `.xml`。建议对齐。

---

## 12. 交叉项：Shimadzu native `.spc` 与 Ocean Optics `.ProcSpec`

通过项
- `shimadzu-native` 对“`.spc` 与 Galactic 共用”的说明完整且与代码一致：[native.md:12-19](file:///workspace/spectra-io-twcsw55y/docs/formats/shimadzu/native.md#L12-L19) ↔ [reader.py:72-103](file:///workspace/spectra-io-twcsw55y/packages/formats/shimadzu/native/src/spectra_io_shimadzu_native/reader.py#L72-L103)；ZIP/`.spc` 分流有测试。
- `.ProcSpec` 的缺口标注清楚：[procspec.md:1-11](file:///workspace/spectra-io-twcsw55y/docs/formats/ocean-optics/procspec.md#L1-L11)、[capabilities.md:467-468](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L467-L468)。

问题
- **P25（中）`Ocean .spc` 这个说法没有落点**：[ocean-optics/text.md:9-10](file:///workspace/spectra-io-twcsw55y/docs/formats/ocean-optics/text.md#L9-L10) 写“Ocean Optics 二进制（`.ProcSpec`、`.spc`）由独立的独立包负责”
  （“独立的独立”重复，且 `.spc` 实际由 `thermo-grams` 或 `shimadzu-native` 承担，仓库里没有“Ocean `.spc`” 包）。
  [capabilities.md:467-468](file:///workspace/spectra-io-twcsw55y/docs/capabilities.md#L467-L468) 同样把“Ocean `.spc`”列为不支持项。
  建议：改成“`.spc` 由 `spectra-io-thermo-grams`/`spectra-io-shimadzu-native` 承担”，删掉重复词。
- **P20b（中）`shimadzu-native` 真实样本观察未登记**：[native.md:42](file:///workspace/spectra-io-twcsw55y/docs/formats/shimadzu/native.md#L42)“真实文件为**降序**”，
  但 [native.md:55](file:///workspace/spectra-io-twcsw55y/docs/formats/shimadzu/native.md#L55) 又说“真实文件未交叉验证”，措辞冲突，且无清单条目。
- **P1c（低）`shimadzu-native` README 仍写 stable**（[README.md:15](file:///workspace/spectra-io-twcsw55y/packages/formats/shimadzu/native/README.md#L15)），无真实样本。

---

## 13. 样本 provenance

- **P26（高）外部清单缺条目**：[manifest.json](file:///workspace/spectra-io-twcsw55y/tests/corpus/external/manifest.json) 只有 3 条（NIST JCAMP、mzML、RData），
  而 [provenance.md:15-16](file:///workspace/spectra-io-twcsw55y/docs/provenance.md#L15-L16) 与 [fixtures-policy.md:14-15](file:///workspace/spectra-io-twcsw55y/docs/contributing/fixtures-policy.md#L14-L15) 要求“不能入库的外部样本必须登记来源/许可/sha256”。
  当前至少 5 处文档声称用了真实文件却无条目：OMNIC（[omnic.md:85](file:///workspace/spectra-io-twcsw55y/docs/formats/thermo/omnic.md#L85)）、JASCO（[jws.md:44](file:///workspace/spectra-io-twcsw55y/docs/formats/jasco/jws.md#L44)）、
  ChemStation（[chemstation.md:129-131](file:///workspace/spectra-io-twcsw55y/docs/formats/agilent/chemstation.md#L129-L131)）、Shimadzu native（[native.md:42](file:///workspace/spectra-io-twcsw55y/docs/formats/shimadzu/native.md#L42)）、LabSpec/OPUS 的“实测”表述。
  建议：要么补 5 条 `blocker: "vendor-private"` 的清单记录（只需 path/source/license/sha256/notes，不入载荷），要么把文档措辞降级为“未用真实文件”。
- **P27（低）引用不存在的文档**：[tests/corpus/public/PROVENANCE.json:2](file:///workspace/spectra-io-twcsw55y/tests/corpus/public/PROVENANCE.json#L2) 指向 `docs/testing/sample-roadmap.md`，
  仓库里没有 `docs/testing/` 目录（`docs/` 下只有 architecture/assets/contributing/formats/release）。建议补文件或改引用。
- 通过项：`tools/fixtures-gen` 对我负责的 12 个格式都有确定性生成器（`bruker_opus.py`、`thermo_omnic.py`、`thermo_grams.py`、`perkinelmer_sp.py`、`jasco_jws.py`、`renishaw_wdf.py`、`agilent_*.py`、`shimadzu_native.py`、`horiba_labspec.py`），合成样本侧的 provenance 是完整的。

---

## 14. 跨格式机制问题

- **P28（高）README `Status` 字段无生成、无校验，已漂移 3 个包**：`tools/support-matrix/generate.py` 只重写 [docs/formats/README.md](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md)，
  [test_registration.py:281-286](file:///workspace/spectra-io-twcsw55y/tests/conformance/test_registration.py#L281-L286) 只校验矩阵新鲜度，没有任何测试比对包 README 的 `Status` 与 `plugin.experimental`。
  我负责范围内漂移：`perkinelmer-sp`、`jasco-jws`、`horiba-labspec`（另 `shimadzu-uvprobe` 同类）。
  建议：在 `generate.py` 里同时渲染每个包的 README 状态行（或加一条 conformance 断言），一次修掉全部漂移。
- **P29（中）`sniff` 的扩展名兜底是“无声认领”**：README/格式页普遍只写“它是读什么的”，很少写“扩展名单独也能认领我”。
  受影响最大的三个：`.0`–`.9`（OPUS）、`.spc`（GRAMS/Shimadzu 双认领）、`.kin`（UV-Probe）。
  建议在 `docs/architecture/plugin-model.md` 的检测章节补一张“扩展名兜底清单”，或要求每个插件文档显式写“仅扩展名时也会认领”。
- **P30（低）`docs/formats/README.md` 的 Evidence 语义与包 README 的 Status 语义不统一**：矩阵 `-` 表示“未声明 experimental”，
  包 README 却把同一状态写成 `stable`（[docs/formats/README.md:80](file:///workspace/spectra-io-twcsw55y/docs/formats/README.md#L80) 的说明正确，但没有传导到包 README）。

---

## 15. 建议修复顺序

1. **数据正确性优先**：P3（OPUS compact 块被当数据解）、P18（WDF Y 单位 `px`）、P6（`.srs` 锚点符号）。
2. **误判/抢文件**：P14（`PE ` 魔数 → detector）、P2（OPUS 加 detector）、P22（`.kin` 加结构 detector）。
3. **对外归属与状态**：P21（`.kin` 厂商）、P28 + P13/P13b/P13c（README 状态机制化）、P10（GRAMS 写出章节）。
4. **缺口诚实性**：P25、P4、P26/P20b（真实样本措辞与清单）、P7/P8/P19。
5. **细节**：P5、P23、P24、P27、P30。
