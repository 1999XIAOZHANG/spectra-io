# spectra-io 接手评估报告

> 评估对象：`1999XIAOZHANG/spectra-io`（默认分支 `main`，提交 `37da027`）
> 评估日期：2026-12-18
> 范围：只做调研与评估，未修改任何代码（仅新增本报告）。

---

## 0. 结论（先看这一段）

**仓库不是空的，而且质量明显高于"另一个 agent 随手写了一半"的水平。** 它是一个结构完整、可安装、可测试的 Python 单仓多包项目：1 个核心包 + 1 个 CLI + 20 个格式插件 + 1 个厂商合集包，约 9,000 行 Python、1,236 行测试、1,937 行文档；我本地执行 `uv sync --all-packages` 后 `uv run pytest` **174 个测试全部通过**（1.17s）。

但**不建议按现状"继续完善"**，也不建议"推倒重写"。建议做一次**受控重构（v0.1 硬化）**：

| 判断 | 内容 |
|---|---|
| 保留 | `FormatPlugin` 契约、entry point 插件发现、统一 `Dataset` 入口、`FormatError` 体系、零第三方运行时依赖、合成样本策略、20 个 reader 的解析主体 |
| 重做 | ① 格式检测层（已有确定性误判）② 数据模型（无法表达多信号/多维）③ 注册与打包方式（新增格式要改 8 处）④ 测试与文档的自动生成 |
| 理由 | 用户的长期目标是"持续接入越来越多厂商格式"，而当前的扩展成本不在写 reader，而在**复制包结构 + 手工改 5 处注册 + 手写检测器**；且检测层现在就有会读错文件的 P0 缺陷 |
| 时机 | 现在只有 20 个插件、0 个外部用户、未发布、MIT，是重构成本最低的时刻；等格式上到 50 个再改，等于重写两遍 |

一句话：**架构方向是对的，外壳需要换一次；reader 是资产，注册/检测/模型是负债。**

---

## 1. 仓库现状核实

### 1.1 关于"页面看起来是空的"

实际读取结果：**非空**。

| 检查项 | 结果 |
|---|---|
| 分支 | 仅 `main`（远端 `git ls-remote --heads --tags` 只返回 `refs/heads/main`，**没有其他分支、没有 tag**） |
| 提交历史 | 本地为浅克隆（`.git/shallow` 存在，`grafted`），**只有 1 个提交**：`37da027 docs: align format catalogue with implemented plugins and complete changelog` |
| 工作区 | 干净（`git status` 无改动） |
| 受版本控制文件 | 187 个 |
| 规模 | Python 源码约 8,998 行（含 tools）、测试 1,236 行、Markdown 1,937 行 |
| 可运行性 | `uv sync --all-packages` 成功；`uv run pytest -q` → **174 passed in 1.17s** |
| GitHub 侧 | 0 star，最近提交在当天（2026-12-18） |

两点需要提醒接手方：

1. **"看起来空"很可能是单提交 + 浅克隆造成的观感问题**，不是仓库没有内容。
2. **单提交是真实风险**：全部代码压在一个 `docs:` 提交里，无法追溯"哪个格式是谁、依据什么写的"。而本项目的卖点恰恰是"独立实现、不抄代码"——历史不可审计会直接影响这个主张的可信度，也会让后续 code review / 许可追溯失去依据。**接手第一步建议打一个 `v0.0.1` 基线 tag，并从此要求一个格式一个 PR。**

### 1.2 目录结构

```
spectra-io/
├─ packages/
│  ├─ core/                     spectra-io           模型 / 注册表 / 嗅探 / API / OLE2 / 字节游标
│  ├─ cli/                      spectra-io-cli       formats|info|inspect|read|convert|export
│  ├─ formats/                  20 个格式插件（按 厂商/格式 分层）
│  │  ├─ standards/{jcamp-dx,csv,npy,spectral-table}
│  │  ├─ bruker/{opus,dpt}      thermo/{grams,omnic}
│  │  ├─ perkinelmer/sp         jasco/jws            renishaw/wdf
│  │  ├─ agilent/uvprobe        shimadzu/uvprobe     horiba/labspec
│  │  ├─ avantes/ascii          spectral-evolution/sed
│  │  ├─ consumer-physics/scio  envi/sli             emsa/msa        usgs/aref
│  └─ bundles/thermo/           spectra-io-thermo    厂商合集（纯依赖，无代码）
├─ tools/
│  ├─ fixtures-gen/             合成样本生成器（确定性、按字节构造）
│  ├─ new-plugin.py             新插件脚手架
│  └─ support-matrix/           从插件 + catalogue.json 生成支持矩阵
├─ tests/conformance/           跨插件一致性 / 检测 / 往返
└─ docs/                        架构、能力清单、逐格式规格、溯源、调研
```

### 1.3 模块划分（core）

| 模块 | 职责 | 评价 |
|---|---|---|
| [model.py](../packages/core/src/spectra_io/model.py) | `Axis` / `Metadata`（点号路径）/ `Provenance` / `Dataset` | 简洁；但只能表达 1 个 x 轴 + 1 个 y 矩阵 |
| [registry.py](../packages/core/src/spectra_io/registry.py) | `FormatPlugin`（frozen dataclass）、`Registry`、entry point 发现、`detect()` | 契约清晰；`detect()` 把打分完全交给 sniff |
| [sniff.py](../packages/core/src/spectra_io/sniff.py) | 读头部 4 KiB，按 detector(5000) / magic(1000+len) / 扩展名(100) 打分 | **问题集中区**，见 §3.6 |
| [api.py](../packages/core/src/spectra_io/api.py) | `read_dataset` / `write_dataset` / `convert` / `list_formats` / `default_registry` | API 面友好；`lru_cache` + `override=True` + 吞异常有隐患 |
| [binary.py](../packages/core/src/spectra_io/binary.py) | `ByteReader`：带边界检查与偏移报错的游标 | **写好了但 0 个插件使用**（见 §3.6） |
| [table.py](../packages/core/src/spectra_io/table.py) | 轴优先文本表解析（前言、表头、单位推断） | 设计正确，但只有 2 个插件复用 |
| [ole.py](../packages/core/src/spectra_io/ole.py) | 自研 OLE2 复合文档读取（FAT/DIFAT/miniFAT） | 质量不错，是真实资产 |
| [errors.py](../packages/core/src/spectra_io/errors.py) | `SpectraIOError` 层级 + `FormatError(offset, format_name)` | 设计正确，可惜 offset 很少被填 |

---

## 2. 参考项目调研（GitHub）

### 2.1 对比总表

star 与最近提交通过 shields.io 徽章接口读取（GitHub API 匿名额度已耗尽），格式数来自各项目官方文档页（已实际抓取）。

| 项目 | 链接 | star / 活跃度 | 支持格式数 | 架构方式 | 许可 |
|---|---|---:|---|---|---|
| **nirs4all-formats** | [GBeurier/nirs4all-formats](https://github.com/GBeurier/nirs4all-formats) | 26 star；2026-05 建库，最近提交 2026-12-12，v0.5.0，2 open issue | 目录 **66 项**（约 58 个格式家族，官方口径 "40+ readers"） | Rust 单 crate + `readers/*.rs` 一格式一文件；`register_readers!` 宏集中注册；Cargo feature 做可选重依赖（`fmt-hdf5`/`fmt-matlab`/`fmt-parquet`）；内容嗅探 + companion 声明；`SpectralRecord` 多信号模型；Python/R/WASM/C/Java/C#/Julia 绑定 | **CeCILL-2.1 OR AGPL-3.0-or-later**（GitHub 标 AGPL-3.0） |
| RosettaSciIO | [hyperspy/rosettasciio](https://github.com/hyperspy/rosettasciio) | 79 star；2026-12 活跃 | **42 种**（偏电镜/EDS，含 Renishaw WDF、Horiba、MSA、TriVista） | 一格式一模块（`file_reader`/`file_writer` + `_specifications`），全局 registry，支持 lazy 加载；从 HyperSpy 拆出 | GPL-3.0 |
| HyperSpy | [hyperspy/hyperspy](https://github.com/hyperspy/hyperspy) | 593 star；2026-11 | 复用 RosettaSciIO | 多维数据 + 轴模型（与 ours 的 `Dataset` 直接可比） | GPL-3.0 |
| SpectroChemPy | [spectrochempy/spectrochempy](https://github.com/spectrochempy/spectrochempy) | 193 star；当天有提交 | 十余种 + 独立插件（NMR：Bruker/Varian/JEOL/SIMPSON；PerkinElmer；OMNIC；JCAMP；CSV；NetCDF） | `NDDataset`（坐标/单位/掩码/历史）+ `scp.read()` 分发 + **entry point 插件自动发现**（与 ours 同思路） | CeCILL-B |
| nmrglue | [jjhelmus/nmrglue](https://github.com/jjhelmus/nmrglue) | 281 star；最近提交本周 | 4–6 个 NMR 厂商家族（Varian/Bruker/NMRPipe/Sparky…） | 厂商一模块（`bruker`/`varian`/`nmrpipe`…），`guess_udic` 做探测，dict + ndarray | BSD-3-Clause |
| pyteomics | [levitsky/pyteomics](https://github.com/levitsky/pyteomics) | 164 star；昨天有提交 | 多种质谱/组学格式（mzML、mzXML、MGF、PEFF…） | 格式一模块 + 统一 `read()`，偏"解析器库"而非注册表 | Apache-2.0 |
| fabio | [silx-kit/fabio](https://github.com/silx-kit/fabio) | 66 star；最近提交本周 | 数十种探测器图像格式 | 格式一模块 + 工厂函数 + 统一 `fabio.open()` | MIT（GitHub 未自动识别） |
| Renishaw WiRE 读取器 | [alchem0x2A/py-wdf-reader](https://github.com/alchem0x2A/py-wdf-reader) | 50 star；**2023-01 后无提交** | 1（Renishaw `.wdf`） | 单格式，`WDFReader` 类 + 便捷函数 | MIT |
| brukeropus | [joshduran/brukeropus](https://github.com/joshduran/brukeropus) | 40 star；2025-11 | 1（OPUS `.0`） | 单格式，动态读目录 + 块类型配对 | MIT |
| brukeropusreader | [qedsoftware/brukeropusreader](https://github.com/qedsoftware/brukeropusreader) | 68 star；**2023-06 后停滞** | 1（OPUS `.0`） | 硬编码 504 字节目录（脆弱） | LGPL-3.0 |
| spc-parser | [cheminfo/spc-parser](https://github.com/cheminfo/spc-parser) | 4 star；2026-10 | 3（Galactic SPC、PerkinElmer `.sp`、Agilent UV-Probe） | TypeScript，格式一模块；**文档里收了 Galactic 1997 原始规格 PDF** | MIT |
| spc（Python 2 时代） | [rohanisaac/spc](https://github.com/rohanisaac/spc) | 100 star；**2019-01 后停滞** | 1（SPC） | 单文件 struct 解析 | GPL-3.0 |
| spcfile / spc-spectra | [kogens/spcfile](https://github.com/kogens/spcfile) / [bsenkel/spc-spectra](https://github.com/bsenkel/spc-spectra) | 2 / 0 star；仍在维护 | 1（SPC） | 合成样本生成器驱动的单格式库 | LGPL-3.0 / MIT |
| nirs4all（上游生态） | [GBeurier/nirs4all](https://github.com/GBeurier/nirs4all) | 46 star；本周活跃 | 通过 nirs4all-formats 接入 | NIRS 建模引擎 | AGPL-3.0 |

### 2.2 关于"nirs4all-formats 支持的格式最多"的核实

**结论：在"专注光谱/近红外文件读取"这一类库里，这个说法成立。**

- 它的 `docs/SUPPORTED_FORMATS.md` 实际有 **66 行目录项**（我逐行核对过），按"家族"归并约 58 个，覆盖 OPUS/SPC/OMNIC/JCAMP/ASD/FOSS WinISI/BUCHI/Avantes/Ocean Optics/SVC-GER/VIAVI/Spectral Evolution/ENVI 高光谱/PerkinElmer/JASCO/Renishaw/Horiba/WiTec/Shimadzu/USGS/EMS-MSA 等，并明确标注每个变体的成熟度（Supported / Scoped / Partial / Adjacent / Sourcing / Out of scope）与"拒绝解析"的情况。
- 对比：RosettaSciIO 有 42 种但偏向电子显微镜；SpectroChemPy 是多技术处理框架，格式数在十余种量级；nmrglue/pyteomics/fabio 各自只覆盖一个仪器门类。
- 但它**不是**"star 最多"或"生态最大"的：26 star，远低于 HyperSpy(593)、nmrglue(281)、SpectroChemPy(193)。它是"覆盖最宽的新项目"，不是"最主流"。

**它证明了一件对本项目最重要的事**：格式广度本身不是护城河——一个 26 star 的项目已经把 58 个家族做完了。护城河只能是**单格式深度（真实仪器验证）+ 许可（AGPL 不能进闭源商业工具）+ 集成体验**。这三点恰好写在 spectra-io 的 README 里，方向没错。

### 2.3 架构范式归纳（四个可借鉴结论）

1. **"格式 = 一个文件 + 一行注册"是可做到的**：nirs4all 用 `register_readers!` 宏把"新增格式"压缩成"新增 `readers/xxx.rs` + 在宏里加一行"；RosettaSciIO 用"一格式一模块 + 全局 registry"。两者都不需要改 21 个 `pyproject.toml`。
2. **检测（sniff）必须是独立一层，而不是"魔数表"**：nirs4all 明确用"内容 + 文件名 + 声明的 companion 文件"三者共同判定，并把"容器格式"（HDF5/ZIP）与"业务格式"分开。
3. **数据模型要允许"一个文件多条信号、每条信号自己的轴"**：nirs4all 的 `SpectralRecord` → `SpectralArray`（`dims`/`coords`/`role`/`signal_type`/`source`）就是为了让"反射率 + 白参考 + 暗电流"、"高光谱立方体切片"能进同一个模型。这是 spectra-io 当前最大的结构性短板（详见 §3.6）。
4. **许可分层是真实存在的竞争维度**：AGPL/CeCILL 的 nirs4all 与 SpectroChemPy、GPL 的 RosettaSciIO/nmrglue，都无法被闭源商业工具直接链接；MIT + 零第三方依赖的 spectra-io 在这里有明确空位。

---

## 3. 现有实现梳理

### 3.1 插件契约

```python
@dataclass(frozen=True)
class FormatPlugin:
    name: str; vendor: str
    extensions: tuple[str, ...]
    magic: tuple[bytes | tuple[int, bytes], ...]
    reader: Callable[[Path], Dataset] | None
    writer: Callable[[Path, Dataset], None] | None
    detector: Callable[[bytes, str], bool] | None
    priority: int = 100
    experimental: bool = False
    api_version: int = PLUGIN_API_VERSION
```

- 发现：`importlib.metadata.entry_points(group="spectra_io.formats")`；
- 检测：`sniff.py` 打分（detector 5000 / magic 1000+长度 / 扩展名 100），同分按 `priority` 再按 `name` 字典序；
- 统一出口：`read_dataset()` → `Dataset`，并覆写 `provenance.format_name`。

这个契约是**正确的骨架**：命名空间隔离（每插件一个顶层包）、core 不含厂商知识、第三方可自行发插件包，都是对的。

### 3.2 20 个插件的实现方式（三类）

| 类型 | 插件 | 实现方式 | 规模（src 行） |
|---|---|---|---|
| 二进制块结构 | bruker-opus、thermo-grams、thermo-omnic、perkinelmer-sp、renishaw-wdf | `path.read_bytes()` + `struct.unpack_from` + `constants.py` 存偏移/类型码 | 857 / 542 / 520 / 390 / 353 |
| 容器格式 | jasco-jws、agilent-uvprobe | 复用 core 的 `ole.CompoundFile` 遍历流 | 171 / 200 |
| 文本导出 | avantes-ascii、horiba-labspec、shimadzu-uvprobe、usgs-aref、scio、sed、bruker-dpt、spectral-table、emsa-msa、envi-sli | 自写 `split`/正则/前言解析；**只有 shimadzu 复用了 `core.table`** | 91–220 |
| 标准格式 | jcamp-dx、csv、npy | 手写解析 + writer | 254 / 184 / 177 |

共 4 个插件带 writer：`csv`、`jcamp-dx`、`npy`、`thermo-grams`。

代码质量整体不错：`constants.py` 确实承担了"唯一真源"（偏移、类型码、单位表都在里面），reader 里注释解释了"为什么按目录定位而不是顺序扫描"这类坑，报错信息带上下文。**这部分是应该保留的资产。**

### 3.3 新增一个厂商格式，实际要改哪些地方

文档说"只需要填 `constants.py` 和 `reader.py`"。实测需要 **8 处**：

| # | 位置 | 是否可自动 | 说明 |
|---|---|---|---|
| 1 | `packages/formats/<vendor>/<fmt>/`（pyproject + src + tests） | 脚手架可生成 | `tools/new-plugin.py` 能生成骨架 |
| 2 | 根 `pyproject.toml` 的 `[tool.uv.sources]` | **否** | 少一条 workspace 源，装不上 |
| 3 | 根 `pyproject.toml` 的 `[tool.pytest.ini_options] pythonpath` | **否** | 少一条，本地测试 import 不到 |
| 4 | 包内 `pyproject.toml` 的 entry point（组 `spectra_io.formats`） | 脚手架可生成 | — |
| 5 | `constants.py` + `reader.py` | 否 | 真正的格式工作 |
| 6 | `magic=` / `detector=`（否则检测不到或误判） | 否 | 见 §3.6 的检测缺陷 |
| 7 | `tools/fixtures-gen/.../<vendor>_<fmt>.py` **+ 在 `GENERATORS` 字典注册** | **否** | 不注册就不进契约测试（Agilent 就是这样漏掉的） |
| 8 | `docs/formats/<vendor>/<fmt>.md` + `docs/provenance.md` + 跑 `support-matrix` 重生成 `docs/formats/README.md` | 半自动 | 矩阵能生成，其余靠人 |

结论：**"新增格式"的真实成本 = 1 份 reader + 4 处手工注册 + 1 份生成器注册 + 2 份文档**。其中 2、3、7 是纯重复劳动，且**没有任何测试会因为遗漏而失败**（Agilent 漏了 GENERATORS，OMNIC 漏了 `.spg/.srs` 扩展名，都照样全绿）。

### 3.4 测试与示例

| 层次 | 现状 |
|---|---|
| 单元测试 | 19 个包有 `tests/`；**`jcamp-dx` 没有包内测试**（只靠 conformance 往返覆盖） |
| 契约测试 | `tests/conformance/test_plugin_contract.py` 参数化 `GENERATORS`，**只覆盖 18/20 个插件**（缺 `agilent-uvprobe`、`csv`） |
| 检测测试 | 3 条，只覆盖 OPUS / SPC 的魔数不被误判 |
| 往返测试 | JCAMP-DX 读写 + 全格式 → CSV → 读回 |
| 真实样本 | **0**。`docs/capabilities.md` 自述"所有格式都还没有真实仪器文件验证" |
| 本地样本钩子 | `pytest` 声明了 `local_fixture` marker、文档承诺 `SPECTRA_IO_LOCAL_FIXTURES`，但**全仓库 0 处代码引用**，功能不存在 |
| 示例 | 无 `examples/`；只有 README 里 5 行快速上手 |
| CLI | **无测试**；`spectra-io` 有 formats/info/inspect/read/convert/export 六个子命令 |
| 类型 | 只有 core 有 `py.typed`，20 个插件都没有，下游拿不到类型 |
| 基准/Fuzz | 无 |

### 3.5 文档

文档量不小（1,937 行），但**与实际实现有明显漂移**：

| 位置 | 声明 | 实际 |
|---|---|---|
| [README.md](../README.md#L127) | OLE2 读取器在 `packages/formats/jasco/jws/.../ole.py` | 已上移到 `core/src/spectra_io/ole.py`；文中还是 `§...§` 未渲染的占位符 |
| [overview.md](../docs/architecture/overview.md#L9-L16) | 目录树只列 5 个格式 | 实际 20 个 |
| [plugin-model.md](../docs/architecture/plugin-model.md#L35) | "读文件头 64 字节" | `sniff.py` 读 4096 字节 |
| [capabilities.md](../docs/capabilities.md) | 20 个格式逐个说明 | 缺 `npy` 之外的部分标准格式细节，且与 freshly 列的 20 个不完全对齐 |
| [provenance.md](../docs/provenance.md) | "`docs/formats/` 里每条断言都应在这里有一行出处" | 登记表只覆盖 6 个格式（OPUS/SPC/OMNIC/JCAMP/WDF/CSV），**14 个格式无出处** |
| [provenance.md](../docs/provenance.md#L26-L31) | OPUS/WDF 置信度标 `verified` | 定义为"用真实文件确认"；但 `capabilities.md` 说没有任何真实文件 → **自相矛盾** |
| [reference-projects.md](../docs/research/reference-projects.md#L87-L89) | "nirs4all 有 56 个格式，我们是 8 个"；链接 `format-coverage-comparison.md` | 实际 20 个；被链接文件不存在 |
| [docs/formats/README.md](../docs/formats/README.md#L55) | 生成的支持矩阵 | 第 55 行单元格错位（OpenSpecy 那行重复了"Extensions/Feature flag"），生成器没有转义 `|` |
| `docs/formats/` | 每个格式一份字节级规格 | **只有 8 份**，20 个插件中 12 个没有格式文档 |
| [catalogue.json](../docs/formats/catalogue.json) | 56 项路线图 | `generated_from` 字段自证：**直接由 nirs4all-formats 的 54 份文档 + spc-parser 抓取生成**，不是自身需求排序 |

### 3.6 已有架构问题（按严重度）

#### P0 — 会导致读错文件或读不出来

**P0-1 把"容器魔数"当成"格式魔数"，造成确定性误判。**
`jasco-jws` 的 `magic=(OLE_MAGIC,)`（[__init__.py:14](../packages/formats/jasco/jws/src/spectra_io_jasco_jws/__init__.py#L14)），而 `agilent-uvprobe` 没有任何 magic（`magic=()`）。OLE2 是容器，不是 JASCO 专有特征。实测：

```
/tmp/x.kin（合法 Agilent UV-Probe 文件）→ 检测为 jasco-jws
read_dataset(x.kin) → FormatError: the .jws file has no DataInfo stream
```

即**一个受支持的格式，用默认的自动检测路径直接读失败**，且错误信息指向错误的格式。同理，任何 OLE2 文件（`.xls`、旧版 `.doc`、其他仪器）都会被 JASCO 抢走并报"不是 jws"。

**P0-2 检测打分没有"特异性"概念，同分时按字母序决定胜负。**
`sniff()` 在同分时 `sorted(key=(-score, priority, name))`（[sniff.py:55-67](../packages/core/src/spectra_io/sniff.py#L55-L67)），而所有插件的 `priority` 都是默认 100（全仓库 `priority=` 0 处赋值）。于是：

```
Horiba LabSpec 风格的 .txt  → avantes-ascii
USGS AREF 风格的 .txt       → avantes-ascii
两列 .dat                   → horiba-labspec
```

原因是多个插件的 `detector` 同时返回 `True`（都是 5000 分），最后 `avantes-ascii` 因为字典序靠前获胜。**detector 只看"像不像我"，没有"更像我"和"必须不是我"的表达能力**，也没有任何测试守护真实文件的检测结果。

**P0-3 数据模型无法表达"一个文件多条信号 / 多维数据"。**
`Dataset` 固定为 1 个 x 轴 + `y(n_points, n_series)` + 可选 1 个 z 轴（[model.py:77-102](../packages/core/src/spectra_io/model.py#L77-L102)）。这直接卡住三类真实场景：

- OPUS/OMNIC 的 **样品谱 + 背景谱 + 干涉图**（同一文件多条角色不同的信号）；
- 高光谱立方体（ENVI `.sli`/`.dat`）、Raman/WDF map（x、y、光谱三个维度的坐标）；
- 每条信号有**自己的轴**（不同分辨率、不同点数），当前模型强制共用一根 x 轴。

对比 nirs4all 的 `SpectralRecord → SpectralArray(dims, coords, role, signal_type, source)`，这是两代模型的差距。而"能持续接入越来越多厂商格式"必然很快撞上高光谱与多通道仪器。

#### P1 — 会让"加格式"越来越贵

- **P1-1 打包粒度过细**：21 个发行包、21 个 `version = "0.0.1"`、21 条 `uv.sources`、21 条 `pythonpath`。而全部代码只有约 9,000 行、运行时只依赖 numpy——"按需安装"的收益接近于零，发布与依赖矩阵的成本却是线性的。厂商合集包只有一个（thermo），说明这条路也没走通。
- **P1-2 底层工具写了但没人用**：`ByteReader`（带边界检查、偏移报错、`cstring`、`array`）**全仓库 0 处引用**；20 个 reader 全部直接 `read_bytes()` + `struct.unpack_from`，越界错误变成 `struct.error` 或静默截断。文档却写着"插件应当使用它，以便每个错误都带偏移"。
- **P1-3 文本格式重复实现**：`avantes` 自己写了一套 `_split`/`_collect_preamble`/数字行解析，与 `core.table` 高度重复；`scio`、`sed`、`horiba`、`usgs`、`dpt` 各写各的。只有 `shimadzu` 复用了 `core.table`。
- **P1-4 metadata 无 schema**：键名各写各的——`opus.*`、`spc.*`、`avantes.*`、`uvprobe.*`、`x.reversed`、`y.unit`、`table.axis_label`。文档规定 `acq./inst./file./sample./proc.` 前缀，实际几乎没人遵守。跨格式做统一分析（"给我所有格式的分辨率"）无法实现。
- **P1-5 版本与兼容策略缺失**：`PLUGIN_API_VERSION` 只有一个整数，没有弃用流程、没有 core↔插件兼容矩阵；所有包版本都是 `0.0.1`，无法独立演进（README 承诺的"版本独立演进"实际上没发生）。

#### P2 — 工程卫生

- **P2-1 进程级注册表**：`default_registry` 用 `lru_cache(maxsize=1)`，并用 `override=True` 注册、捕获所有异常后只往 `warnings` 里塞一条字符串（[api.py:13-22](../packages/core/src/spectra_io/api.py#L13-L22)）。插件加载失败时用户看到的是"未知格式"，而不是"某插件坏了"。
- **P2-2 无真实样本验证**：`capabilities.md` 诚实承认了，但 `provenance.md` 又把 OPUS/WDF 标成 `verified`；两处口径必须统一。真实仪器文件的回归体系（不入库、CI 可选跑）完全没落地。
- **P2-3 单提交历史**：见 §1.1。
- **P2-4 覆盖率不均**：CLI 无测试、`jcamp-dx` 无包内测试、契约测试漏 2 个插件、12 个格式无文档、无 fuzz/截断测试（`FormatError` 的 `offset` 基本没人填）。
- **P2-5 构建/CI 细节**：CI 只跑 ruff + pytest + 脚手架 + 矩阵 diff；没有 `build` 校验（21 个包能否各自打 wheel 未验证）、没有多 Python 版本的安装验证、没有 CHANGELOG 与版本的一致性检查。

---

## 4. 判断与建议

### 4.1 结论：受控重构

| 维度 | 继续完善 | **受控重构（推荐）** | 推倒重写 |
|---|---|---|---|
| 现有 20 个 reader | 保留 | **保留解析主体，换外壳** | 丢弃（不可接受） |
| 检测层缺陷 | 逐个打补丁 | 重做为独立一层 | 重做 |
| 数据模型 | 打补丁（加 3D？） | 新增 v2 模型 + 保留 v1 视图 | 重做 |
| 新增格式成本 | 8 处手工改动 | **1 个文件 + 1 行注册** | 1 个文件 |
| 风险 | 低，但越走越贵 | 中，可控（20 个插件、0 用户） | 高，且浪费已有资产 |

**为什么不是"继续完善"**：P0-1/P0-2 是正确性缺陷，P0-3 是能力边界缺陷，P1-1/P1-2 是扩展成本缺陷——这四类问题**全部位于"持续加格式"的必经路径上**。补丁式修复会让 21 个包的结构固化，格式越多越难动。用户的目标恰恰是"持续接入越来越多"，所以这不是"要不要重构"，而是"现在改还是以后改"。

**为什么不是"推倒重写"**：`FormatPlugin` 契约、entry point 发现、`FormatError` 体系、`Dataset` 出口、合成样本策略、`constants.py` 单一真源、`ole.py`——这些判断都是对的，而且实现质量在线。真正要换的是**注册方式、检测层、数据模型、打包粒度**这四件"外壳"。

### 4.2 目标架构

设计目标只有一句：**新增一个厂商格式 = 新增一个文件 + 一行注册，其余（测试、文档、CLI、支持矩阵、发布）自动发生。**

#### (1) 一个发行包 + 格式子模块（打包收敛）

```
spectra-io/                       # 唯一发行包，numpy 是唯一运行时依赖
  src/spectra_io/
    core/                         # model / registry / detect / api / errors
    kit/                          # cursor, text, units, time, ole2, container
    formats/
      bruker_opus.py              # 一格式一模块：META + probe + read
      thermo_grams.py
      ...
    formats/__init__.py           # 自动 import 全部内置格式（或延迟加载）
```

- 内置 20 个格式全部是 numpy-only，总量 9k 行，**没有必要拆成 20 个发行包**；
- 第三方的格式包继续走 entry point（组名不变），契约不变；
- 若确需"按厂商安装"，用 `extras`（`spectra-io[thermo]`）做薄元包，而不是 20 个独立版本号。

#### (2) 单源清单 + 装饰器注册

```python
@register(
    key="bruker-opus",
    vendor="Bruker",
    extensions=(".0", ".1", ...),
    container="ole2",                 # 或 None
    probe=probe_opus,                 # 返回 Detection
    reader=read_opus,
    writer=None,
    maturity="experimental",
    spec="docs/formats/bruker/opus.md",
)
```

注册即自动获得：注册表条目、契约测试参数、支持矩阵、CLI `formats` 输出、文档索引、"是否覆盖了全部格式"的 CI 检查。**`GENERATORS` 那种手工字典必须消失**——改为约定：`tools/fixtures/<key>.py` 存在即自动发现，缺失则契约测试直接失败。

#### (3) 检测层（替换 sniff.py）

```python
@dataclass(frozen=True)
class Detection:
    score: float          # 0..1 置信度
    specificity: int      # 证据特异性，同分时用这个，不用字母序
    evidence: tuple[str, ...]   # "magic@0", "ext=.spa", "header contains 'Spectral Data File'"

@dataclass(frozen=True)
class Probe:
    containers: tuple[str, ...] = ()      # 只是容器，不足以判定格式（ole2/zip/hdf5）
    requires: tuple[Signature, ...] = ()  # 必须命中
    forbids: tuple[Signature, ...] = ()   # 命中则否决
    check: Callable[[bytes, str], Detection] | None = None
```

关键规则：
1. **容器魔数不计分**。OLE2/ZIP/HDF5 只能作为 `containers`，必须再命中格式级证据；
2. **同分看 specificity，禁止按字母序**；
3. **检测结果可解释**：`spectra-io inspect --explain` 打印每个探针的分数与证据；
4. **检测语料库测试**：每个格式放 3–5 个"易混淆样本"（同扩展名、同容器、改名文件），CI 断言检测结果，防止再次出现 `.kin → jasco`。

#### (4) 数据模型 v2（兼容 v1）

```python
@dataclass(frozen=True)
class Axis:
    values: np.ndarray; unit: str | None; kind: str | None; order: str   # ascending/descending/non-monotonic

@dataclass
class Signal:
    name: str                      # "sample" / "background" / "reflectance"
    role: str                      # sample|reference|dark|derived
    axis: Axis                     # 光谱轴
    values: np.ndarray             # 可为 N 维，shape 与 dims 对应
    dims: tuple[str, ...] = ("x",)
    coords: dict[str, Axis] = {}   # 非光谱维（y、time、pixel）
    unit: str | None = None

@dataclass
class Record:
    signals: list[Signal]
    metadata: Metadata
    provenance: Provenance         # + source_sha256 + per-assertion confidence
    quality: dict[str, object]     # 饱和/截断/缺样等标志
```

- `read_record(path) -> Record` 是新入口；`read_dataset()` 保留并返回"第一条主信号"的 v1 `Dataset` 视图；
- 现有 20 个 reader 可先返回 `Dataset`（走适配器），再逐个升级为 `Record`；
- 迁移期间两套并存，**不破坏 CLI 与既有测试**。

#### (5) 共享工具层（kit）

把现在"写了没人用"和"各写各的"的东西真正用起来：

| 模块 | 作用 |
|---|---|
| `kit/cursor.py` | 现有 `ByteReader` 修复 + mmap + 端序 + 越界必定 `FormatError(offset=...)` |
| `kit/text.py` | 前言/键值/表头/数值区解析（吸收 `core.table` + avantes/horiba/usgs/scio/sed/dpt 的重复逻辑） |
| `kit/units.py` | 单位码表、轴单位与 kind 判定、升/降序归一 |
| `kit/time.py` | OLE 日期（1899 纪元）、SPC DOS 日期、Unix 时间统一 |
| `kit/container.py` | OLE2/ZIP/HDF5 容器识别与流枚举（`ole.py` 上移后的自然归宿） |

#### (6) 测试与文档分层

| 层 | 内容 | 是否必须 |
|---|---|---|
| L1 单元 | 合成样本、损坏/截断输入、边界值 | 必须 |
| L2 契约 | 对所有注册插件自动参数化（含 writer 往返、`Dataset` 不变式） | 必须，禁止手工列表 |
| L3 检测 | 易混淆语料（改名/同扩展名/同容器） | 必须 |
| L4 真实样本 | `SPECTRA_IO_LOCAL_FIXTURES` 指向私有目录，CI 可选跑，记录 sha256 与断言 | 强烈建议 |
| 文档 | 支持矩阵、能力清单、provenance 全部由注册表生成，CI `git diff --exit-code` | 必须 |

### 4.3 迁移步骤（每阶段都有可验收的出口）

**Phase 0 — 止血与基线（不动结构）**
1. 打 `v0.0.1` tag；
2. 修 P0-1（JASCO 去掉容器魔数，改为 `container="ole2"` + 流名探针）；
3. 修 P0-2（同分改为 specificity；给 `.txt/.dat/.csv` 家族加"必须命中"的格式证据）；
4. 补 `thermo-omnic` 的 `.spg/.srs` 扩展名（当前 `extensions=(".spa",)`，与 README 承诺不符）；
5. 把 `agilent-uvprobe`、`csv` 纳入契约测试；
6. 纠正文档漂移（OLE 路径、64/4096 字节、8/20 个格式、`format-coverage-comparison.md` 死链、矩阵第 55 行）。
   验收：`pytest` 全绿 + 新增 3 条检测回归 + 文档 diff 为 0。

**Phase 1 — 单源注册**
把所有格式的元信息抽到一处（`@register` 或 `formats/manifest.toml`），删除 5 处手工注册；支持矩阵/契约测试/CLI 从注册表生成。
验收：新增一个示例格式，**只改 1 个文件 + 1 行注册**即可通过全部 CI。

**Phase 2 — 检测层重做**
引入 `Probe/Detection/containers`；建立检测语料库。
验收：`inspect --explain` 可用；语料库 100% 正确；改名文件仍可识别。

**Phase 3 — 数据模型 v2**
新增 `Record/Signal`，`read_dataset` 保留为 v1 视图；先迁移 OPUS（样品/背景/干涉图）与 ENVI（立方体）验证模型表达力。
验收：这两个格式能通过 `Record` 读到多信号或多维；v1 API 与全部旧测试不回归。

**Phase 4 — 打包收敛**
21 个发行包 → 1 个核心包 + `extras`（或 1 个内置格式包 + 薄厂商元包）；验证 wheel 构建与安装矩阵。
验收：`pip install spectra-io[thermo]` 可读 Thermo 全部格式；`uv build` 全部产物可安装。

**Phase 5 — 真实样本与发布**
落地 `SPECTRA_IO_LOCAL_FIXTURES`、sha256 登记、每格式 1 个真实样本断言；建立版本发布流程。
验收：CI 有"私有样本可选任务"；CHANGELOG/版本一致；每个格式有 `verified` 证据或明确标注 `synthetic only`。

### 4.4 如果最终决定"继续完善"，至少补齐这些

1. 修 P0-1/P0-2（否则自动检测不可信）；
2. `thermo-omnic` 补 `.spg/.srs`；`agilent-uvprobe`/`csv` 补契约测试；
3. 引入 `Record/Signal`（哪怕只读不写），否则高光谱与多通道仪器永远进不来；
4. 让 `ByteReader`/`core.table` 真正被复用，否则每加一个文本格式就多一套重复解析；
5. 建立真实样本回归（不入库），否则"支持 XX 格式"无法验证；
6. 统一 metadata 键名规范并加测试；
7. 把 5 处手工注册至少收敛到 1 处清单文件。

这 7 条里 1、3、7 本质上就是重构的核心内容——所以"继续完善"与"受控重构"的差距，其实是**先做哪一步**，而不是**做不做**。

---

## 5. 风险与合规提示

| 风险 | 说明 | 建议 |
|---|---|---|
| 许可污染 | nirs4all-formats 是 `CeCILL-2.1 OR AGPL-3.0`，RosettaSciIO/nmrglue 是 GPL，SpectroChemPy 是 CeCILL-B。格式的**结构事实**可用，**代码与文档文本**不可复制 | 保持"只取事实"的纪律；每条断言登记出处与置信度；对来自 AGPL 项目的实现建立 clean-room 记录（谁、读到了什么、如何独立实现） |
| 路线图来源 | `docs/formats/catalogue.json` 的 56 项是**直接抓取 nirs4all-formats 文档**生成的（`generated_from` 字段自证），连"参考规格"列都指向它的文档路径 | 格式优先级应由**自己的用户/仪器清单**决定；抓取结果可以作为"候选池"，但不能当路线图 |
| 单提交历史 | 无法追溯代码来源，削弱"独立实现"主张 | 打 tag 基线，此后一格式一 PR，PR 模板要求填写规格来源与验证方式 |
| 无真实样本 | 所有格式都是"按规格合成的样本"通过测试；真实仪器文件的变体（固件差异、大小端、旧版本）未被覆盖 | 建立私有真实样本回归；文档中把"合成验证"与"真实验证"分列，不要混用 `verified` |
| 专有格式法律风险 | 逆向工程在部分司法辖区有边界 | 只做互操作、不绕过加密/DRM、不分发厂商文件与 SDK（现有策略是对的，继续保持） |
| 维护者带宽 | 20 个格式 × 8 处改动，单人维护会迅速失速 | 先完成 Phase 1–2，把"加格式"降到 1 个文件，再谈扩格式数量 |

---

## 附录 A：本次实际执行的验证

```bash
# 1. 仓库与历史
git log --all --oneline --graph      # 仅 1 个提交，grafted
git branch -a -vv                    # 仅 main
git ls-remote --heads --tags origin  # 仅 refs/heads/main，无 tag
git status                           # 干净（复评后已还原 uv.lock）

# 2. 规模
find ... | wc -l                     # 187 个受版本控制文件
# Python 源码 8,998 行 / 测试 1,236 行 / Markdown 1,937 行

# 3. 可运行性
uv sync --all-packages               # 成功
uv run pytest -q                     # 174 passed in 1.17s

# 4. 检测行为探测（自写脚本，未入仓）
#    合成合法 Agilent .kin → 被检测为 jasco-jws
#    read_dataset(该 .kin) → FormatError: the .jws file has no DataInfo stream
#    Horiba/USGS 风格 .txt → avantes-ascii
#    两列 .dat             → horiba-labspec
#    通用 .csv             → spectral-table（而非 csv）
```

## 附录 B：关键证据索引

| 主题 | 位置 |
|---|---|
| 插件契约 | [registry.py#L24-L48](../packages/core/src/spectra_io/registry.py#L24-L48) |
| 打分与同分策略 | [sniff.py#L35-L67](../packages/core/src/spectra_io/sniff.py#L35-L67) |
| 进程级注册表 | [api.py#L13-L22](../packages/core/src/spectra_io/api.py#L13-L22) |
| 数据模型 | [model.py#L77-L149](../packages/core/src/spectra_io/model.py#L77-L149) |
| 未使用的 ByteReader | [binary.py#L17-L105](../packages/core/src/spectra_io/binary.py#L17-L105) |
| JASCO 容器魔数 | [jasco/jws/__init__.py#L14](../packages/formats/jasco/jws/src/spectra_io_jasco_jws/__init__.py#L14) |
| OMNIC 扩展名缺失 | [thermo/omnic/__init__.py#L13](../packages/formats/thermo/omnic/src/spectra_io_thermo_omnic/__init__.py#L13) |
| 手工注册清单 | [pyproject.toml#L12-L47](../pyproject.toml#L12-L47) |
| 契约测试参数来源 | [fixtures_gen/__init__.py#L35-L54](../tools/fixtures-gen/src/fixtures_gen/__init__.py#L35-L54) |
| 路线图来源自证 | [catalogue.json](../docs/formats/catalogue.json) 的 `generated_from` |
