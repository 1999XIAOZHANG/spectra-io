# 样本路线图（1.6.0：Ocean Optics / OceanView / Agilent ChemStation）

本文件记录 1.6.0 的样本采集结果、许可核对、真实文件暴露的读取缺口，以及后续请求。
全量格式证据见 [sample-gap-matrix.md](sample-gap-matrix.md)（72 个已注册插件）。

## 0. 结论摘要

| 项目 | 结果 |
|---|---|
| 新增公开样本 | 1 份：SpectraSuite 两列 ASCII（Zenodo 4955093 / Dryad g2r32，CC0-1.0） |
| `ocean-optics-text` 等级 | **L2**（2048 点，177.91–879.50 nm，积分时间/平均次数/暗谱标记全部断言） |
| 新增外部通道 | 8 条：OceanView、USB4000、Jaz、Ocean `.spc`、2 份 `.ProcSpec`、Agilent `.uv` 与对照 CSV |
| Ocean 原生 `.spc` | **不是 Shimadzu 容器**；是 Galactic/GRAMS SPC（`fversn=0x4B`），但当前 `thermo-grams` 解码错位 |
| Agilent `.uv` 时间单位 | **毫秒**：`time_raw=777320` → 777.320 s → 12.955333 min，与同机台 CSV 末行 12.9553333333334 min 一致 |
| 未取得 | QE Pro 的 OceanView 导出；可再分发的 `.ProcSpec` / `.uv` 载荷（见 §5、§6） |

## 1. 来源与许可（先核后采）

许可只认**样本本身**的许可；仓库代码许可不等于样本许可（[fixtures-policy.md](../contributing/fixtures-policy.md)）。

| 来源 | 记录/文件 | 许可（核对方式） | 取得内容 | 处置 |
|---|---|---|---|---|
| Zenodo 4955093（原始 Dryad doi:10.5061/dryad.g2r32） | `424nm_75pct_A1.txt` | Zenodo API `metadata.license.id = cc-zero`；Dryad 原始记录同为 CC0 | SpectraSuite ASCII，USB2+F00139，2048 点 | ✅ `tests/corpus/public/` |
| ropensci/lightr（CRAN 2.1.0 / GitHub main） | `inst/testdata/OceanView.txt`、`OOusb4000.txt`、`jazspec.jaz`、`OceanOptics.spc`、`procspec_files/*.ProcSpec` | CRAN `DESCRIPTION`：`License: GPL (>= 2)`；包内测试载荷无独立数据许可 | OceanView、SpectraSuite、Jaz、Ocean SPC、4 份真实 ProcSpec | ⚠️ 仅 `external/`，不提交载荷 |
| ethanbass/chromConverter（GitHub master） | `tests/testthat/testdata/dad1.uv`、`dad1.csv` | `DESCRIPTION`：`License: GPL (>= 3)`；测试载荷无独立数据许可 | 真实 ChemStation DAD `.uv` + 同机台文本导出 | ⚠️ 仅 `external/` |
| NIST Chemistry WebBook | 甲醇 IR JCAMP | 文件头 “All rights reserved” | 仅本地对照（既有条目） | ⚠️ 仅 `external/` |

未采用的渠道：figshare API 返回 403、GitHub code search 返回 403、grep.app 返回 429，均无法在本环境复核许可，未写入清单。
Zenodo 的 Elasticsearch 不索引文件名（`files.key:*.uv` 命中 0），因此采用“元数据检索 + 下载后按内容特征筛选”的方式。

## 2. 采集结果清单

| 文件 | 大小 | 格式键 | sha256（前 16 位） | 说明 | 等级 |
|---|---|---|---|---|---|
| `samples/zenodo-4955093-oceanoptics/424nm_75pct_A1.txt` | 41 212 B | `ocean-optics-text` | `27b5bf6e25e252da` | SpectraSuite，USB2+F00139，2048 点，177.91–879.50 nm | **L2** |
| `lightr/OceanView.txt` | 45 910 B | `ocean-optics-text` | `b85332bd50db4547` | OceanView，USB2+H09794，积分 2.0E-2 s，平均 10 次，2389 点 | 外部 |
| `lightr/OOusb4000.txt` | 53 207 B | `ocean-optics-text` | `14ee6c97c38fb45a` | SpectraSuite，USB4A00428，暗谱+参考都存在，平均 50 次，3648 点 | 外部 |
| `lightr/jazspec.jaz` | 118 329 B | `ocean-optics-text` | `d04252230f8d6418` | Jaz 五列，JAZA1479，2048 点 | 外部（读不了） |
| `lightr/OceanOptics.spc` | 30 185 B | `thermo-grams` | `708fea3e17f3f0fb` | Ocean 原生 `.spc`，3648 点 | 外部（解码错位） |
| `lightr/OceanOptics_Linux.ProcSpec` | 160 571 B | `ocean-optics-procspec` | `058ccab5ba99c8de` | USB4000，integrationTime 200000，平均 5 | 外部（读不了） |
| `lightr/OceanOptics_Windows.ProcSpec` | 103 097 B | `ocean-optics-procspec` | `0234f4134a463c34` | JazUSB，JAZA2982，integrationTime 60000，平均 15 | 外部（读不了） |
| `chromConverter/dad1.uv` | 528 074 B | `agilent-chemstation` | `815a8f002111e15d` | type 131，G1315A，1944 个保留时间 × 101 波长 | 外部（检测不到） |
| `chromConverter/dad1.csv` | 133 334 B | `spectral-table` | `9821056bb1806847` | 同机台导出，保留时间单位 min，1944 行 | 外部（对照） |

## 3. 技术结论（均来自实际读取）

### 3.1 公开样本：SpectraSuite 两列（L2）

`PROVENANCE.json` 记录并在 `test_corpus_l2.py` 断言：`n_signals=1`、`dims=["x"]`、`points=2048`、
`axis_unit="nm"`、`axis_first=177.91`、`axis_last=879.5`、`y_sum=94.81939226000006`；
元数据 `ocean.integration_time_usec="1716 (USB2+F00139)"`、`ocean.spectra_averaged="1 (USB2+F00139)"`、
`ocean.dark_spectrum_present="Yes"`、`ocean.reference_spectrum_present="No"`。
这正是“积分时间 + 平均次数 + 暗/参考信息”这一组字段的真实文件证据，且许可允许再分发。

### 3.2 OceanView 变体：detector 缺口

`OceanView.txt` 有 `>>>>>Begin Spectral Data<<<<<` 和 `Integration Time (sec)`、`Scans to average`，
直接调用读取器可得 2389 点、187.92–2116.50 nm，元数据落为 `ocean.integration_time_sec` /
`ocean.scans_to_average`；但文件里没有 `SpectraSuite` / `OceanView` 等 banner 词，
`detect()` 返回 `False`，默认 `read_dataset` 落到 `spectral-table` 并报
`FormatError: the spectral table has no numeric rows`。
→ 这是**探测器/路由缺口**，不是读取器缺口；按仓库约定应记在 `test_corpus_routing.py` 一侧。

### 3.3 Jaz 五列：数据块里的列名行

真实 Jaz 文件在 `>>>>>Begin Processed Spectral Data<<<<<` 之后先写一行 `W	D	R	S	P`，
读取器把它当数值行，报 `FormatError: line 18 has a non numeric data cell`。
合成样本没有这一行，因此 Jaz 变体一直是“假绿”。

### 3.4 `.ProcSpec`：数组是 `<double>` 子元素，不是文本

真实 `ps_0.xml`（Linux 导出）里：

```xml
<channelWavelengths>
  <double>176.3604183</double>
  <double>176.58156152633933</double>
  ...
</channelWavelengths>
<processedPixels reference="../../../sourceSpectra/.../pixelValues"/>
```

读取器 `_numbers(element.text)` 只取文本节点，得到空数组，报
`FormatError: the .ProcSpec XML holds no channelWavelengths array`。
另外 Windows 导出的 XML 声明 UTF-8，却在 `<groupingSeparator>` 里写了 Latin-1 的 `0xA0`，
ElementTree 报 `not well-formed (invalid token): line 4259, column 39`。
→ 两个都是真实格式差异：需要支持子元素数组、`reference=` 解析与容错解码，之后才能把这两份样本升级为 L2。

### 3.5 Ocean 原生 `.spc`：是 Galactic SPC，不是 Shimadzu

`OceanOptics.spc` 头部（小端）：

| 偏移 | 值 | 含义 |
|---|---|---|
| 0 | `0x80` | `ftflgs` |
| 1 | `0x4B` | `fversn`（Galactic 新格式版本字节） |
| 4 | 3648 | `fnpts` |
| 8 | 176.3604183 | `ffirst` |
| 16 | 893.6943397 | `flast` |

内嵌日志写明 `Processed spectrum from Ocean Optics SpectraSuite ... USB4C00008, Int Time 200000 (USB4C00008), Averages: 5`。
`shimadzu-native` 的 detector 因偏移 1 的 `0x4B` 明确返回 `False`（这是它区分 Galactic 的规则），
`thermo-grams` 返回 `True`；但实测解码错位：`x` 前 5 个是 `1e-41` 级非规格化数，
`y` 前 5 个 `178.13/178.35/...` 实际是波长列。
从字节看，512 起是 3648 个 float32 波长，15136 起是强度。
→ 结论：**Ocean 的 `.spc` 应归 `thermo-grams`，但该变体当前读不对**；`shimadzu-native` 不应抢。

### 3.6 Agilent `.uv`：时间单位是毫秒

`dad1.uv` 头部：type `131`、module `G1315A`、method `ETHAN_PA_SHORT8_2_PREP_30UL.M`、单位 `mAU`；
1944 个段，每段 101 个波长（200–400 nm，步长 2 nm），段头 `time` 从 120 递增到 777 320，步长 400。
`777320 / 60000 = 12.955333 min`，与 `dad1.csv` 末行 `12.9553333333334` 完全一致；CSV 首行 `0.002` 对应 120 ms。
→ `.uv` 段头时间是**毫秒**，换算分钟用 `time_raw / 60000`；`time_unit_unverified` 已有答案。
同时该文件 `0xC40` channel 与 `0xFD7` vial 为空，只有 module/method 非空，`.uv` 分支的 detector 返回 `False`，
默认路由不会认领它（只能显式按格式键读取）。

## 4. L2 / L3 验收口径

| 等级 | 定义 | 1.6.0 现状 |
|---|---|---|
| L1 | 只有 `tools/fixtures-gen` 合成样本 | 61 个插件 |
| L1+外部 | 有真实文件，但许可不允许入库，只登记 manifest | 5 个插件（含本轮的 `agilent-chemstation`、`ocean-optics-procspec`、`thermo-grams`） |
| L1+公开缺口 | 公开文件已入库但当前读不了（`expect_error` / known-gap） | 1 个（`jcamp-dx`） |
| L2 | 公开文件 + `PROVENANCE` + 关键数值断言 | 5 个（含本轮 `ocean-optics-text`） |
| L3 | L2 之上再覆盖字段/单位/轴方向/异常路径，并有第二个独立来源 | 0 个 |

L2 断言字段沿用 `tests/conformance/test_corpus_l2.py`：`n_signals`、`dims`、`points`、`n_series`、
`axis_unit`、`axis_first`、`axis_last`、`y_sum`、`roles`、`metadata`。数值必须来自实际读取。
L3 的增量要求（1.6.0 起执行）：

1. 采集字段：积分时间、平均次数、暗/参考标记、方法名、仪器序列号至少断言 3 个；
2. 单位与轴方向：显式断言单位与升降序（例如 `.uv` 的 `time_raw/60000`、`.ProcSpec` 的 nm 升序）；
3. 异常路径：截断、网格不一致、坏 XML、错误段标签各留一条真实或半真实反例；
4. 独立第二来源：同一格式 ≥2 个厂商/软件版本，或公开源 + 自采源各一。

## 5. Top 10 样本请求

| # | 格式键 | 为什么优先 | 需要什么文件 | 可替代公开源 |
|---|---|---|---|---|
| 1 | `agilent-chemstation`（`.uv`/`.D`） | 1.6.0 目标；时间单位刚确认，但缺可再分发载荷，且 detector 对空 channel/vial 失效 | 一个 `.D` 目录（含 `.uv`、`.ch`）+ `.M` 方法与报告打印 | Zenodo/Dryad 的 Agilent `.D`（逐记录核 CC-BY/CC0）；否则本地 GPL 样本只能验读取 |
| 2 | `ocean-optics-procspec` | 真实 XML 结构与合成样本不同，当前必报错 | OceanView 的 Maya/Apex `.ProcSpec`（ZIP+XML），带积分时间与平均次数 | Zenodo/OSF 公开 `.ProcSpec`（未发现；需逐条核许可） |
| 3 | `ocean-optics-text`（QE Pro） | 已有 USB2000+/USB4000，缺 QE Pro 的 OceanView 导出 | QE Pro 的 `.txt`/`.csv`，含积分时间、平均次数、暗/参考 | Zenodo 4955093（CC0，已用）；Dryad 生态学数据 |
| 4 | `thermo-grams`（Ocean `.spc`） | Ocean `.spc` 解码错位，且与 Shimadzu 冲突 | 一份 Ocean SpectraSuite `.spc` 与一份 Galactic/GRAMS `.spc` | Zenodo 光谱数据集（逐条核许可） |
| 5 | `shimadzu-native` | 无任何真实 `.spc`，检测规则与 Galactic 强耦合 | UVProbe 导出的 `.spc`（OLE2 与 flat 各一） | 厂商公开示例（许可待核） |
| 6 | `bruker-opus` | 使用面广，`.0–.9` 后缀极易误判 | OPUS 保存的 `.0`–`.9` 一套 | Zenodo/Bruker 公开附件（逐条核许可） |
| 7 | `thermo-omnic` | FT-IR 主流，当前零真实证据 | OMNIC `.spa`/`.spg` | Zenodo FT-IR 数据集（CC-BY 常见） |
| 8 | `renishaw-wdf` | 拉曼主流私有容器，解析风险高 | WiRE 导出的 `.wdf` | ROD 只收文本；需自采或厂商 |
| 9 | `horiba-labspec` | `.l6s`/`.txt` 真实导出结构差异大 | LabSpec6 的 `.l6s` 与 `.txt` 各一 | Zenodo 拉曼数据集（逐条核许可） |
| 10 | `jasco-jws` | 私有二进制，无公开规格 | JASCO `.jws` + 同机台 CSV 导出 | 厂商示例（许可待核） |

## 6. 需要你 / 厂商提供什么

**需要你（样本所有者）提供：**

1. 仪器导出的原始文件，不要截图或二次导出：
   - Ocean：QE Pro / Maya / Apex 的 OceanView `.txt`、`.csv`、`.ProcSpec`；如仪器支持，再给一份原生 `.spc`；
   - Agilent：一个完整 `.D` 目录（`.uv`、`.ch`）以及 `.M` 方法与“运行时间”报告打印。
2. 每份文件的书面许可声明：允许以 CC0-1.0 / CC-BY-4.0 再分发（邮件即可），并说明署名文本。
3. 仪器方法打印件：采集时长、积分时间、平均次数、波长范围、是否扣暗/参考。
4. 若不能公开：确认可只登记 `external/manifest.json`（来源、许可、sha256），载荷不入库。

**需要厂商提供：**

1. 公开可再分发的示例数据包（含许可页），特别是 `.ProcSpec`、`.uv`、`.spc`；
2. 格式版本说明（哪些软件版本改变了 XML 编码或数组布局）；
3. 不要提供安装包、SDK 源码或反编译材料（clean-room 约束）。

## 7. 合规与复现

- 未修改任何 reader、探测器或核心契约；本轮只新增语料记录与文档。
- GPL 包的测试载荷只登记 manifest，不提交字节；`external/` 目录不含载荷。
- 校验命令：

```bash
uv run pytest tests/conformance/test_corpus_provenance.py -q
uv run pytest tests/conformance/test_corpus_l2.py -q
uv run pytest tests/conformance/test_sample_gap.py -q   # 仓库尚未提供该文件，见下
```

> 注：`tests/corpus/README.md` 提到的 `test_sample_gap.py` 在当前分支不存在；
> 本轮的矩阵以文档形式交付，未新增测试文件，避免与测试工程师的工作重叠。
