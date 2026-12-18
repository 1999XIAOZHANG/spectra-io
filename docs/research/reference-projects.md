# 参考实现调研

本文记录我们为了实现各厂商格式而阅读的开源项目：它们解析了什么、方法是什么、
有没有样本数据、以及在许可上我们能带走什么。

**前提**：我们只依据这些项目描述的**格式事实**重新实现，不复制它们的代码；
格式结构是可观察的事实，不受版权保护，代码则受。

## 总览

| 项目 | 语言 | 许可 | 解析格式 | 样本数据 |
|---|---|---|---|---|
| GBeurier/nirs4all-formats | Rust + Py/R/WASM 绑定 | AGPL-3.0 | ≥40 个 native reader、约 58 个格式族；含 OPUS、OMNIC、SPC、JASCO、PerkinElmer、BUCHI、JCAMP | **有 committed fixture corpus**；逐文件许可与来源需确认 |
| l-ramirez-lopez/prospectr | R | MIT | BUCHI NIRCal `.nir`、ASD `.asd` | `NIRsoil` 光谱数据集；需署名并确认再分发条款 |
| KaiTastic/pyASDReader | Python | MIT | ASD v1–v8 | 自带测试数据；未复制入库 |
| rohanisaac/spc | Python 2 | GPL-3.0 | SPC（.spc） | **入库 30+ 个真实文件**，来源未声明 |
| m-ad/spc | Python | GPL-3.0 | 同上（fork） | 随上游 |
| kogens/spcfile | Python | LGPL-3.0 | SPC 0x4B/0x4C | **无真实样本**，自带合成生成器 |
| bsenkel/spc-spectra | Rust | MIT | SPC 读写 | **故意留空**，真实样本走环境变量 |
| cheminfo/spc-parser | TypeScript | MIT | Galactic SPC、PerkinElmer .sp、UV-Probe | 入库 48 个，逐文件 PROVENANCE |
| spectrochempy(-omnic) | Python | 混合 / CeCILL-B | OMNIC .spa/.spg/.srs、JCAMP-DX | 随主仓 |
| qedsoftware/brukeropusreader | Python | LGPLv3+ | OPUS .0 | 无 |
| joshduran/brukeropus | Python | MIT | OPUS .0 | examples/file.0 是真实仪器文件 |
| mzmine/ThermoRawFileParser | C# | Apache-2.0 | Thermo .raw 质谱 → mzML/MGF | 无 |

## 逐项要点

### nirs4all-formats（最强竞品）

- **方法**：Rust 核心 + Python/R/WASM 三套绑定；每种格式一个模块；统一的 records 模型；
  有 conformance 测试套件（`tests/conformance/`，含 `tolerances.toml` 与 `known_skips.toml`）。
- **样本**：仓库确实提交了 fixture corpus，规模与覆盖范围超过早期判断；但 AGPL 只覆盖代码，
  厂商样本的版权与再分发权仍需逐文件确认，不能直接批量搬入本仓库。
- **许可**：AGPL-3.0，不能拷贝代码；商用闭源无法链接。这也是我们的机会点。
- **可借鉴**：合成样本脚本、conformance、`PROVENANCE.json` 标注上游、公开征集厂商文件的做法；
  我们只吸收“公开语料 + 逐文件许可登记”的机制，不复制其代码或样本。

### rohanisaac/spc

- **方法**：Python 2 时代的 struct 解析，把 header 拆成逐字段成员；支持多 subfile、
  显式 X / 隐式 X。
- **样本**：`test_data/` 下有 30+ 个真实 .spc（RAMAN.SPC、NMR_FID.SPC、4d_map.spc 等），
  **README 未声明来源与授权**，不能随我们再分发。
- **许可**：GPL-3.0，不能抄代码。

### kogens/spcfile

- **方法**：现代 Python API；`tests/fixtures_synthetic.py` 用一张字段表 + `struct.pack`
  拼出完整 512 字节头与 32 字节子头。
- **样本**：**没有真实样本**，全部合成。
- **我们做了什么**：直接借鉴它的字段表思路，写了 `tools/fixtures-gen/src/fixtures_gen/thermo_grams.py`。

### bsenkel/spc-spectra

- **方法**：零依赖 Rust，读 + 写；`SpcBuilder` 在内存里逐字节拼装合法文件；
  `tests/common/mod.rs` 里的生成器给每个平时为 0 的字段赋不同值，能立刻暴露「字段串位」类 bug。
- **样本**：`tests/data/README.md` 写明「Instruments files cannot live in this repository」，
  真实文件靠 `SPC_SAMPLE_DIR` 外部引入；并提醒提交前先 dump `fcmnt`/`fsource`/日志块，
  因为仪器常把操作员姓名、样品标签、采集路径写进去。
- **许可**：MIT。

### cheminfo/spc-parser（最有价值的规范来源）

- **方法**：TypeScript；`docs/spc_format.pdf` **收录了 Galactic 1997 年原版格式说明（含 SPC.H 头文件全文）**，
  `docs/galactic-spec.md` 是作者整理的逐字段规范。
- **样本**：`PROVENANCE.md` 为每个文件记录 sha256 + 来源 URL + 许可 + 署名要求，
  这是我们最想抄的**合规范式**：样本进库必须带出处。
- **许可**：MIT。

### spectrochempy-omnic

- **方法**：`read_omnic.py`（CeCILL-B）逐块走 `.spa` 的 16 字节目录，公开了 `.srs` 的互操作说明。
- **我们做了什么**：据此实现了 `spectra-io-thermo-omnic` 的 .spa 读取器；
  `.spg`/`.srs` 尚未实现。

### brukeropus / brukeropusreader

- **方法**：joshduran 版动态读目录（`directory_start`/`max_blocks`）并做数据块与 data-status
  块的类型配对；qed 版硬编码 504 字节目录，脆弱。
- **样本**：`examples/file.0` 是真实仪器文件（VERTEX 80V / OPUS 8.1），内含样品名、
  采集路径、许可证号与 UID，**不建议再分发**。

### mzmine/ThermoRawFileParser

- **方法**：C#，工业级，把 Thermo 质谱 `.raw` 转成 mzML/MGF。
- **意义**：证明质谱方向的工业需求存在，我们可以把它列为 .raw 的实现参照。

## 格式覆盖对比

我们在格式**数量**上不是最多的（nirs4all-formats 有 56 个含已验证变体的格式，
我们当前实现 24 个），但在**单格式深度、插件化架构、许可与默认零第三方依赖**上领先。
完整覆盖对比见 [支持矩阵](../formats/README.md)，逐格式能力见
[能力清单](../capabilities.md)。

## 许可红线

| 类别 | 项目 | 结论 |
|---|---|---|
| MIT | brukeropus、spc-spectra、spc-parser | 可参考代码，但我们的实现仍以「格式事实」为准 |
| AGPL / GPL / LGPL | nirs4all-formats、rohanisaac/spc、spcfile、brukeropusreader、spectrochempy-omnic | **不复制代码**；只依据其描述的格式事实 |
| 样本：真实仪器文件 | rohanisaac 的 test_data、brukeropus 的 file.0 | 不再分发 |
| 样本：CC-BY / public domain | cheminfo 的部分 corpus | 可以，但必须署名并登记 sha256 |
| 样本：GPL | rohanisaac 衍生的那批 | 不再分发 |

## 我们采用的策略

1. 所有测试样本**自己合成**，生成器放在 `tools/fixtures-gen/`，可复现、可校验。
2. 真实样本走 `SPECTRA_IO_LOCAL_FIXTURES` 环境变量，本地跑、不入库。
3. 格式知识全部写进 `docs/formats/` 与 `docs/provenance.md`，注明出处与置信度。
4. 许可一律 MIT/Apache-2.0。