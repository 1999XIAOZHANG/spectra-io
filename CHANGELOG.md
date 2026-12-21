# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.6.0] - 2026-12-21

1.6.0 增加显式懒加载、加固 CSV/分隔文本解析、修正 Agilent ChemStation `.uv`
时间单位，并把格式证据分级收敛到单一真源；同时停止向 PyPI 发布、删除两个只会
聚合依赖的元包：项目转为只维护 GitHub 仓库。所有 workspace 包与
`spectra_io.__version__` 统一到 1.6.0；必需运行时依赖仍只有 numpy。

### Added
- **1.6.0 P1 懒加载（lazy）**：`read_dataset(..., lazy=False)` 新增显式
  `lazy=True`；`FormatPlugin.lazy_reader` 为纯增量可选字段，`api_version` 仍为 2。
  1.6.0 承诺的范围：
  - 连续、未压缩、原生 float64 的 HDF5 / NeXus 1-D/2-D 测量块整块 `np.memmap`；
  - ENVI float32（及原生整数）立方体按 `LazyArray` 暴露，`Signal.band(i)` 只
    转换一个波段，不做整块 `astype(float64)`；
  - chunked/压缩、非 float64、非原生字节序、ERDAS LAN 明确返回非 lazy，并写
    `metadata["lazy.reason"]`，不静默降级；
  - 截断文件在 `read_dataset` 阶段抛 `FormatError`（映射前校验文件长度）；
  - 成功时 `read_dataset(lazy=True).load()` 与 `lazy=False` 的 values、metadata、
    provenance 完全一致；默认路径 `is_lazy=False` 不变。
- 新增 `LazyArray`、`Signal.band()`、`LAZY_REQUESTED`/`LAZY_ACTIVE`/`LAZY_REASON`。
- `tools/bench/bench_core.py` 增加 `read_lazy` 与立方体 `band` 峰值；基线更新：
  HDF5 527 KiB lazy 读峰值 69 KiB；ENVI 32 MiB lazy 读峰值 69 KiB、单 band
  513 KiB。
- 测试：`packages/core/tests/test_read_lazy.py`、
  `packages/formats/standards/hdf5/tests/test_hdf5_lazy.py`、
  `packages/formats/standards/nexus/tests/test_nexus_lazy.py`、
  `packages/formats/envi/cube/tests/test_cube_lazy.py`。
- 文档：[docs/architecture/lazy-loading.md](docs/architecture/lazy-loading.md)、
  ENVI/HDF5/NeXus 格式页与 `plugin-model.md` 同步 1.6.0 行为。
- **证据分级单一真源**：新增 `docs/formats/evidence.json`（每格式一档：real-l2 /
  known-gap / external / synthetic / none），支持矩阵的 Evidence 列、格式页与包
  README 的 Status 都由它派生；`tests/conformance/test_corpus_evidence.py` 保证该
  文件、`tests/corpus/` 与矩阵三者一致。`stable` 只允许 real-l2，其余一律
  `experimental` 并写明样本来源。
- **CLI `--version`**：`spectra-io --version` 输出 `spectra-io 1.6.0`。
- **发布包可构建性门禁**：CI 新增 `package` job，对全部发行包跑
  `uv build --all-packages` 与 `twine check --strict`；`check-metadata.py` 增加
  “每处 `__version__` 字面量必须等于 workspace 版本”的断言。

### Fixed
- **CSV/分隔文本加固**：`csv` 与 `spectral-table` 共用 core 的 `spectra_io.table`
  词法，引号、分隔符嗅探、千分位与列宽判定只有一份实现。带引号的千分位
  （`"1,234.5"`）读作 `1234.5`；未加引号的千分位组只在会改变列数时按歧义拒绝
  （`index,count,flag` + `123,456,7` 抛 `FormatError`），末列整数千分位
  （`index,count` + `1,234`）照常读成两列。默认路由随之固定：轴优先的 `.csv`
  进 `spectral-table`，其余进 `csv`。
- **Agilent ChemStation `.uv`**：段起始时间由毫秒换算为分钟，与 `.ch` 的时间轴一致。
- **文件系统错误不再漏出 traceback**：`Registry.detect` / `read_dataset` /
  `write_dataset` 把缺失、权限等 `OSError` 包成 `SpectraIOError`；CLI 对普通目录
  与不可读路径只打印 `error: …` 并以 1 退出。
- **Broken entry point 只降级为警告**：插件发现遇到加载失败的 entry point 记一条
  registry warning 并跳过，CLI 启动时打印到 stderr，不再整体抛 `PluginError`。

### Removed
- **不再发布到 PyPI**：删除 `.github/workflows/publish.yml`、`tools/release/publish-set.json`、
  `tools/release/select-dist.py`、`tools/release/upload-all.py` 与 `docs/release/pypi.md`。
  README 安装说明改为从源码 `uv sync --all-packages`，移除 PyPI badge 与
  `pip install spectra-io*` 段落；包元数据不再指向 PyPI。
- **删除 `packages/meta/spectra-io`（发行名 `spectra-io`）与
  `packages/bundles/thermo`（发行名 `spectra-io-thermo`）**：两者都不含代码，只是
  聚合依赖的元包。前者唯一用途是 PyPI 一键 `pip install spectra-io[…]`，PyPI 停发后
  没有安装路径，且它把所有可选 extra 写死进依赖，使得 `uv sync --all-packages`
  顺带装上 h5py / pyarrow / openpyxl；后者只是两个 Thermo 插件的聚合，单独装插件
  即可。工作区包数 77 → 75（core、cli、rejections + 72 个格式插件），现在是纯
  numpy 依赖的 `uv sync --all-packages`。

## [1.5.0] - 2026-12-19

1.5.0 汇总核心检测与性能、二进制与文本格式深度、检测仲裁修复、鲁棒性加固、
PyPI 发布准备、公开样本语料与发布树清理。所有 workspace 包与
`spectra_io.__version__` 统一到 1.5.0；必需运行时依赖仍只有 numpy。

### Changed
- **探测窗口 4 KiB → 64 KiB**：`spectra_io.sniff.HEAD_BYTES` 现为
  `DEFAULT_HEAD_BYTES = 65536`，可用环境变量 `SPECTRA_IO_HEAD_BYTES` 覆盖，
  上限 `MAX_HEAD_BYTES = 1 MiB`（超限截断，非法值回退默认，不抛异常）。
  新增 `head_bytes()` / `read_head()`，`Registry.detect` 与 `sniff_file` 共用同一条
  读取路径。SPECS `.xml`（首个 `specs.de` 在 4 KiB 之后）与 NeXus `.h5`/`.hdf5`
  （`NXentry` 对象头被前置组推到 4 KiB 之后）从“勉强命中 / 落到通用 HDF5”变为
  按内容稳定命中；reader 与读取语义不变。
- 代价：每次 detect 多读 60 KiB。本机基线（见 `tools/bench/baseline.json`）detect
  中位数 0.21 ms → 0.25 ms、峰值 9 KiB → 69 KiB；1 MiB 窗口为 0.69 ms / 1029 KiB。
- `docs/architecture/plugin-model.md`、`docs/formats/specs/xml.md`、
  `docs/formats/standards/nexus.md`、`docs/capabilities.md`
  及受影响的逐格式文档同步窗口数值。

### Added
- `tools/bench/bench_core.py` 与 `tools/bench/baseline.json`：可重复的 detect/read
  耗时与峰值内存基线，覆盖小表、JCAMP-DX、ENVI 立方体（512 KiB 与 32 MiB）、
  NeXus、通用 HDF5、Bruker TopSpin 目录输入，以及 4 KiB / 64 KiB / 1 MiB 窗口对比。
- 懒加载 RFC [docs/architecture/lazy-loading.md](docs/architecture/lazy-loading.md)
  与核心最小实现：`MemmapSpec`、`open_memmap()`、`materialize()`、
  `Signal.is_lazy`/`Signal.load()`、`Dataset.is_lazy`/`Dataset.load()`。
  `read_dataset` 仍返回完整 Dataset，reader 未改；插件侧 `lazy_reader` 钩子留待 1.6。
- 测试：`tests/conformance/test_detection_window.py`、
  `packages/core/tests/test_head_window.py`、`packages/core/tests/test_lazy.py`、
  `tests/perf/test_bench_core.py`。

### Formats and detection
- **Corpus 路由**：无表头两列 ATR-FTIR CSV 由 `spectral-table` 认领，第一列为轴、
  第二列为单条 series；XPS 文本导出保留唯一的 strict xfail。`xfail_strict = true`，
  发布前不再允许 xpass。
- **二进制深度**：Bruker OPUS 多块解码与 role/name 映射、Thermo OMNIC `.srsx`、
  Avantes 二进制变体。
- **文本/XML 深度**：FOSS WinISI/NSAS、Horiba LabSpec `.l6s`/XML、VAMAS 多区域
  与多变量解析。
- **修复**：CSV/通用文本回退不再静默丢行；Allotrope ASM `.asm.json` 写读对称，
  并按完整文件名匹配多段扩展名，避免 `shimadzu-uvprobe` 误认领。
- **鲁棒性加固**：截断/畸形输入只抛 `SpectraIOError` 子类；12 个仅合成样本格式补
  `experimental=True`；补登 JASCO `.jws`、PerkinElmer `.sp` 的 unknown 断言。
- **`bruker-dpt` 补登记**：插件与测试此前已在 workspace，catalogue 现补独立条目；
  计数 81 项，其中已实现 74 项。

### Packaging and release
- **打包拆分**：核心发行名改为 `spectra-io-core`（import 仍是 `spectra_io`）；
  新增 `spectra-io` 元包（模块 `spectra_io_meta`），依赖 core、CLI 与全部 73 个格式包，
  并对 HDF5/NeXus/Allotrope/FGI/MATLAB、Excel、Parquet 启用 extras。
  `pip install spectra-io` 一条命令装全；`pip install spectra-io-core` 只要核心。
  README 安装顺序改为按需单格式优先，`spectra-io` 全量元包标注为可选。
- 所有内部依赖改为 `spectra-io-core>=1.5.0` / `>=1.5.0`；`importlib.metadata.version`
  查 core，避免元包顶替后拿错版本。
- `publish-set.json` 的演练集保持 5 个包（`spectra-io-core`、csv、jcamp-dx、bruker-opus、
  cli）；常用集 13 个；新增 `meta` 元包集（`spectra-io` 最后发）与 `full` 78 包
  一次性集合。元包不进 TestPyPI 演练。
- 新增本地 wheelhouse 验证：`pip install --no-index --find-links dist spectra-io`
  在干净 venv 中装全并列出 72 个插件。
- 所有 78 个 workspace `pyproject.toml`、core/CLI/bundle/fixtures-gen 与插件版本、
  `spectra_io.__version__` 统一 1.5.0；双语 README 的 badge/status/install/citation
  与 `SECURITY.md` 同步。
- `uv.lock` 用 `uv lock --default-index https://pypi.org/simple` 重算，522 个
  `mirrors.volces.com` 下载地址全部替换为 pypi.org / files.pythonhosted.org。
- 新增 PyPI/TestPyPI 发布工具、metadata 检查、dist 选择与干净 venv 冒烟脚本；
  新增公开样本语料与路由缺口 xfail。
- 发布树清理：移除 `docs/research`、`docs/testing`、`tools/acceptance` 与内部快照；
  新增 `tools/release/check_clean.py` 在 CI 中守住发布树。

## [1.4.0] - 2026-12-19

1.4.0 新增 JEOL Delta `.jdf` 1D 读取器，以及 Rigaku SmartLab
`.rasx` 与通用 NeXus 读取器。插件数 69 → 72，catalogue 77 → 80 项
（已实现 70 → 73）；必需运行时依赖仍只有 numpy，NeXus 的 h5py
走可选 `hdf5` extra。

### Added
- **JEOL Delta JDF**（`spectra-io-jeol-jdf`）：`JEOL.NMR` 魔数的 1D 时域 FID；
  1360 字节 big-endian 定长头 + 64 字节参数条目 + 数据段，端序由偏移 8 的字节决定；
  只接受 JDF 主版本 1、`dataFormat=One_D`、x 单位 `Second`，Real 一段、
  Complex/Real_Complex 实部+虚部两段，`t = i / X_SWEEP`。
  频域 `Ppm`、2D、TPPI/Envelope、非 1 主版本等明确拒绝。仅合成样本 + 本地真实文件
  抽查（真实文件不入库），`experimental=True`。
- **Rigaku SmartLab `.rasx`**（`spectra-io-rigaku-rasx`）：ZIP 容器，`root.xml` 定位
  `DataN`，解析 `DataN/ProfileN.txt`（角度、强度、可选衰减）与
  `DataN/MesurementConditionsN.xml`；与 ASCII `.ras` 按完整后缀严格区分。
  衰减列保留但不应用到强度。仅合成 ZIP 样本，`experimental=True`。
- **NeXus**（`spectra-io-nexus`）：通用 `NXentry` → `NXdata` 读取，`@signal` /
  `@axes` / `@units`，不按 `NXxas`/`NXmpes`/`NXxps` 等应用定义分支；多维信号展平为
  `(n_points, n_series)`，多个 entry/NXdata 成为多条 Signal。`h5py>=3.8` 通过
  `spectra-io-nexus[hdf5]` 可选安装；缺失时抛 `MissingExtraError`。仅合成样本，
  `experimental=True`。
- 格式规格文档：[docs/formats/jeol/jdf.md](docs/formats/jeol/jdf.md)、
  [docs/formats/rigaku/rasx.md](docs/formats/rigaku/rasx.md)、
  [docs/formats/standards/nexus.md](docs/formats/standards/nexus.md)。
- JEOL、Rigaku、NeXus 三个格式的关键字段在各自格式文档里给出出处。

### Changed
- `docs/formats/catalogue.json`：新增 `jeol-jdf`、`rigaku-rasx`、`nexus`，计数
  80 项，其中已实现 73 项。
- 重新生成 [docs/formats/README.md](docs/formats/README.md) 支持矩阵（72 个已安装插件）。
- 双语 README 的 XRD、NMR/EPR 与容器标准行补入三个新格式；
  `docs/capabilities.md` 增加汇总行与逐格式明细；`docs/README.md` 规格文档索引新增
  `jeol`、`rigaku` 分组与 `nexus` 条目。
- `uv.lock` 加入 `spectra-io-jeol-jdf`、`spectra-io-rigaku-rasx`、
  `spectra-io-nexus` 三个 workspace 包。

### Known limitations
- 只接受 JDF 主版本 1；其他主版本即使布局相同也拒绝。
- JEOL 频域 `Ppm` 处理谱与 2D/Small_Two_D 不读；TPPI/Envelope 因两份参考的段数规则
  不一致而拒绝，不做猜测；数字滤波群延迟只暴露在 metadata，未从 FID 中移除。
- Rigaku `.rasx` 的衰减列只保留不校正；图像/二维测量跳过；无真实 SmartLab 样本。
- **NeXus 4096 字节 detector 限制**：核心只把前 `HEAD_BYTES = 4096` 字节与后缀交给
  detector，无法做完整 `NX_class` 遍历。插件只用 `NX_class`/`NXentry` 标记预筛，
  权威判定在 reader；`.nxs` 靠后缀稳定选中，`.h5`/`.hdf5` 的 NXentry 对象头若落在
  4 KiB 之后可能落到通用 `spectra-io-hdf5`。本版按约定不改核心契约。
- 三个格式只用合成样本覆盖接受/拒绝路径，真实文件未入库。

## [1.3.0] - 2026-12-19

1.3.0 新增两个格式：Bruker AXS XRD `.raw` v4 单轴 θ–2θ 与 SPECS
SpecsLab 2 XPS XML。两者都只读、仅合成样本验证，插件数 67 → 69，catalogue 75 → 77 项
（已实现 68 → 70）；运行时依赖仍只有 numpy。

### Added
- **Bruker AXS RAW v4**（`spectra-io-bruker-xrd-raw`）：`RAW4.00` 单轴 θ–2θ 粉末衍射；
  61 字节前导后按 `(uint32 type, uint32 length)` 段链解析，range 头自描述起点、步长、
  点数、步进时间与 datumSize，不依赖参考实现的固定偏移；阳极符号映射 Kα1/Kα2/Kβ。
  v1–v3 魔数可识别但在解析前明确拒绝并给出导出建议。`.raw` 扩展名只作弱证据。
  仅合成样本，`experimental=True`。
- **SPECS SpecsLab 2 XML**（`spectra-io-specs-xml`）：CORBA XMLSerializer2 写出的 XPS
  区域数据，按 `RegionGroup` / `RegionData` 值树解析 counts 与结合能轴，每区域一条
  Signal；检测要求 `<?xml` + `XMLSerializer2` + `specs.de` 三元组。仅合成样本，
  `experimental=True`。
- 两篇格式规格文档：[docs/formats/bruker/xrd-raw.md](docs/formats/bruker/xrd-raw.md)、
  [docs/formats/specs/xml.md](docs/formats/specs/xml.md)。
- Bruker RAW v4 与 SPECS SpecsLab 2 XML 的关键字段在格式文档里给出出处，
  并用公开示例本地核对。

### Changed
- `docs/formats/catalogue.json`：新增 `bruker-xrd-raw`、`specs-xml`，计数 77 项，
  其中已实现 70 项。
- 重新生成 [docs/formats/README.md](docs/formats/README.md) 支持矩阵（69 个已安装插件）。
- 双语 README 的 XRD/XPS 行补入两个新格式；`docs/capabilities.md` 增加汇总行与逐格式明细。
- `uv.lock` 加入 `spectra-io-bruker-xrd-raw` 与 `spectra-io-specs-xml` 两个 workspace 包。
- 重写来源政策：
  [docs/contributing/independent-implementation.md](docs/contributing/independent-implementation.md)
  给出规格四条要求、实现红线与「只凭规格能独立推出同一实现」的判定标准；
  [provenance.md](docs/provenance.md) 说明实现与样本的来源边界，
  [adding-a-format.md](docs/contributing/adding-a-format.md) 增加来源问题清单。

### Known limitations
- **SPECS 检测窗口**：三元组必须全部落在 `spectra_io.sniff.HEAD_BYTES`（4096）内；
  公开示例中首个 `specs.de` 位于约 3963 字节，余量很小。本版按约定不改核心窗口，
  风险记录在格式文档与 capabilities。
- Bruker RAW 只支持 v4 单轴扫描，多轴（织构、极图）与 v1–v3 不读。
- 两个格式都没有真实仪器样本，仍标记 `experimental=True`。

## [1.2.0] - 2026-12-19

1.2.0 补的是**色谱与文档**：新增第一条色谱格式 Agilent ChemStation / OpenLab
（`.ch`、`.uv`、`.D/`），并补齐 1.1.0 遗留的 12 篇规格文档、7 个只有表格行的
capabilities 明细，同时统一 27 个已实现条目的优先级字段。
另修掉一个 core 缺陷：目录型格式此前可以仅凭目录名（扩展名）认领空目录，导致
Bruker TopSpin 抢走空的 `sample.D/`。插件数 66 → 67，catalogue 74 → 75 项
（已实现 68），运行时依赖仍只有 numpy。

### Added
- 第一条色谱格式 **Agilent ChemStation / OpenLab**（`spectra-io-agilent-chemstation`）：
  `.ch` 179/181（小端 float64）与 130/30（大端分段 delta）、`.uv` 131（按保留时间的
  分段 DAD 光谱，读成 `(n_wavelength, n_time)`），以及 `.D/` 数据目录（每个通道一条
  Signal，目录判定只看内容）；`.ch` 类型 8/81 在解析数据体前明确拒绝并建议导出
  CSV/JCAMP。仅合成样本，`experimental=True`。
- Agilent ChemStation 边界测试：`tests/conformance/test_agilent_chemstation_boundary.py`
  用独立 `struct` 字节构造器避免与插件生成器共用同一错误偏移，覆盖 `.d` 不抢 Bruker、
  类型路由、8/81 拒绝、`.uv` 二维信号、窗口外 scaling 校验与 `.D/` 目录反例。
- 12 篇缺失的格式规格文档：Agilent UV-Probe `.kin`、Avantes ASCII、Bruker `.dpt`、
  SCiO CSV、EMSA/MAS `.msa`、ENVI `.sli`、Horiba LabSpec 文本、Shimadzu UVProbe 文本、
  Spectral Evolution `.sed`、NumPy `.npy`、轴优先表格、USGS AREF。
- `docs/README.md` 新增「格式规格文档索引」，按分组列出全部 68 篇规格文档。
- 12 篇补全的格式文档各自给出断言出处，共 31 条，其中 Agilent ChemStation 7 条。

### Changed
- `docs/capabilities.md` 补齐 7 个此前只有汇总表行的格式明细：Bruker `.dpt`、
  EMSA/MAS MSA、Avantes ASCII、USGS AREF、Horiba LabSpec 文本、Shimadzu UVProbe 文本、
  ENVI 光谱库；并新增 Agilent ChemStation 明细与汇总行。
- `docs/formats/catalogue.json`：新增 `agilent-chemstation`（与 `agilent-uvprobe`
  并存），计数 75 项，其中已实现 68 项；27 个已实现条目的 `priority`
  改为 `done`，优先级字段只保留给未实现条目。
- [docs/architecture/plugin-model.md](docs/architecture/plugin-model.md) 补入扩展名冲突
  的证据优先级与三条已处理冲突，以及目录插件 `supports_files=False` 的要求。
- 双语 README 新增「色谱」一行（Agilent ChemStation / OpenLab）。

### Fixed
- **目录名不再能单独认领数据**：此前目录评分把扩展名当独立证据，任何声明 `.d` 的
  插件都会认领空目录 `sample.D/`，Agilent 边界测试 A6 因此暴露 Bruker TopSpin 抢走
  空 `.D/` 目录。现在扩展名分只在目录项或 detector 命中后叠加，空目录保持
  `UnknownFormatError`；文件路径的扩展名兜底语义不变。`packages/core/tests/test_directory.py`
  新增参数化用例覆盖 `.d`、`.D`、`.raw`、`.lcd` 四种后缀的空目录与半成品目录，
  并保留「目录项齐全时正常识别」的正例；规则写进
  [docs/architecture/plugin-model.md](docs/architecture/plugin-model.md)。

## [1.1.0] - 2026-12-19

1.1.0 补的是**模态与契约**，不是扩展名数量：新增目录型输入（Plugin API v2）、NMR
时域 `fid` role，以及 XRD、XPS、NMR、EPR、高光谱立方体、UV-Vis 二进制六类模态。
新增 10 个插件、11 个格式 key（9 个新条目 + `erdas-lan` 转正 + `viavi-micronir-sam`
统一命名），catalogue 从 65 增至 74 项，其中已实现 67 项。
所有新格式都是 numpy + 标准库，没有新增运行时依赖；没有真实样本的一律
`experimental=True`，支持矩阵的 `Evidence` 列如实标注。

### Added
- 1.1.0 目录探测契约（Plugin API v2）：`supports_directories` / `supports_files` /
  `directory_entries` / `directory_detector`，目录型数据集可复用 `read_dataset` 与 CLI；
  核心继续接受 v1 文件插件。
- 1.1.0 格式候选的取舍记录：9 个候选的许可与样本条件，决定 ENVI、XRD、NMR/EPR
  与 UV-Vis 二进制先做，色谱放到 1.2.0。
- `Dataset.to_table()` / `to_dataframe()` 新增常量 `role` 列，表格离开数据集后仍能
  说明信号来源；`x`、`y0..yn` 列保持不变。
- 支持矩阵新增 `Evidence` 列：声明 `experimental=True` 的插件显示
  `synthetic samples (experimental)`；1.1.0 新增的 ENVI/ERDAS、BRML、Cary、BES3T、
  TopSpin、Varian、XRD ASCII、XRDML、VAMAS 与 VIAVI `.sam` 全部据此标注。
- 1.1.0 三个二进制插件（全部 numpy + 标准库，全部 `experimental=True`）：
  `spectra-io-envi-cube`（ENVI `.img`/`.dat` + `.hdr`，BSQ/BIL/BIP，ERDAS LAN）、
  `spectra-io-bruker-brml`（XRD，ZIP + `RawData*.xml` 三种子形态）、
  `spectra-io-agilent-cary`（UV-Vis `.DSW/.BSW`）。catalogue 计入 `envi-cube`、
  `erdas-lan`、`bruker-brml`、`agilent-cary` 四个 key。
- 1.1.0 四个 XRD/XPS/IR 文本与 XML 插件：
  - `xrd-ascii`（`.xy/.xye/.ras/.uxd`）：内容探测先于扩展名，纯列文本按行数、单调性、
    2θ 范围做结构判定，不抢通用 CSV 与 `spectral-table` 表格读取器；
  - `xrdml`（PANalytical XML）：按命名空间解析，多扫描各出一条 Signal；
  - `vamas-xps`（`.vms`）：严格状态机读 REGULAR/IRREGULAR，包含/排除列表与按块拆分的谱区；
  - `viavi-micronir-sam`（`.sam`）：吸光度 + 单光束两条 Signal，波长由首末插值。
  四个插件均为合成样本、`experimental=True`；`.sam` 的头部布局为社区逆向结论。
- 1.1.0 NMR / EPR 与目录型输入：
  - 核心新增 `ROLE_FID` / `ROLE_TIME_DOMAIN` 常量、`Dataset.fid`、`Dataset.time_domain`
    与 `select(role=...)`；`to_table()` 的 role 列沿用 1.1.0 已有实现，不重复定义；
  - `spectra-io-bruker-topspin`（`.d/` 目录）、`spectra-io-agilent-varian-nmr`
    （`fid` + `procpar` 目录）走 Plugin API v2 目录探测，处理后谱为 `sample`、时域为 `fid`；
  - `spectra-io-bruker-bes3t`（BES3T `.DSC/.DTA` 与 ESP `.par/.spc` 成对）；`.dsc`
    不写进 `extensions`，只按内容认领，避免误判热分析。

### Changed
- 格式目录状态：`witec-wip`、`andi-ms` 标记为已拒绝；Ocean Optics、
  Sun Photometer、FOSS NSAS workflow 标记为已覆盖；NSAS binary research 归档；
  支持矩阵区分「未实现」与「不读取的格式」。
- 版本号统一：root、core、CLI、thermo bundle、fixtures-gen 与全部格式插件从
  1.0.0 / 1.1.0 混合状态统一到 **1.1.0**，`spectra_io.__version__` 同步。
- 目录计数改为 74 项，其中已实现 67 项（拒绝 2、已覆盖 3、研究与归档各 1）；
  `merge_catalogue.py` 与支持矩阵生成器同步新状态。

### Fixed
- ANDI/MS `.nc` 边界：通用 NetCDF detector 对 ANDI 变量名的排除从 `.cdf` 扩展到
  `.nc`，被改名的 ANDI/MS 文件同样走 `KnownButRejectedError`，不再被通用 reader 认领；
  AERONET 与普通 NetCDF 不受影响。
- ENVI `.dat` 不再抢文本插件：`.dat` 从 `FormatPlugin.extensions` 移除，改为二进制
  内容探测，两列 `.dat` 仍由 Horiba LabSpec 读取、带表头的仍由 `spectral-table` 读取。
- ENVI 头接受花括号单值（`interleave = { bsq }`、`data type = {4}`），此前会被当成
  列表字面量而报「unsupported interleave」。
- `xrd-ascii`：内容探测认领的纯数值表即使意外用 `.ras` 命名也能读取，不再出现
  「检测认领、读取拒绝」的不一致（Rigaku 记录为空时回退列解析）。

## [1.0.0] - 2026-12-19

### Added
- 双语 README：英文默认 `README.md` + `README.zh-CN.md`，新增 `docs/assets/banner.svg`。
- 数据接口 v2、检测/注册契约与格式目录：65 项格式，56 项已实现。
- OpenSpecy `.rds` 读取：R `saveRDS()` 版本 2/3、gzip/bzip2/xz、XDR/native 字节序、
  OpenSpecy 三段式列表与 data.frame 兼容路径。
- 剩余二进制格式：Allotrope ADF（h5py）、DigitalSurf SUR/PRO、FGI XML + HDF5
  （h5py）、Hamamatsu HPD-TA/HiPic IMG。
- 容器格式：通用 HDF5、NetCDF classic（CDF-1/2/5，标准库）与 NetCDF-4
  （h5py extra）、Parquet（pyarrow extra），以及 MAT v7.3 HDF5 识别与路由；
  缺 extra 时抛 `MissingExtraError`。
- 其余格式：Princeton TriVista TVF、Raman Open Database CIF、AnIML XML、
  mzML MS1（MS2+ 明确拒绝），以及 Allotrope ASM 只写插件（`.asm.json`）。
- 通用「检测 + 拒绝」机制：新增 `KnownButRejectedError` 与 `FormatRejection`，
  通过独立的 `spectra_io.rejections` entry-point 声明 WiTec `.wip`、ANDI/MS NetCDF、
  MS2+ mzML 等已知但不支持的格式；CLI 打印 `reason` 与 `hint`，不显示 traceback。
- 对照测试工具：独立 venv + 子进程 probe，覆盖 MAT v5/v7、RData、ASD、Excel；
  默认测试不 import 这些依赖。
- 依赖边界（D1）：核心与默认插件 numpy-only，重容器走插件 extras，GPL/AGPL 实现
  不进入依赖；`tests/conformance` 有对应断言。
- `tests/corpus/public|external` 语料通道与逐文件 provenance 校验；
  `tools/integration/merge_catalogue.py` 目录合并工具。
- 许可红线写进文档：只使用格式事实，并明确「代码许可 ≠ 样本许可」。
- 文本/表格格式（12 个）：FOSS WinISI 文本、光谱矩阵、VIAVI MicroNIR CSV、
  SVC/GER SIG、Si-Ware NeoSpectra、Metrohm Vision、Felix F-750、Si-Ware API、
  MFR / Microtops 太阳光度计、Unscrambler CSV、Ocean Optics 文本。
- 二进制格式（7 个）：Avantes 二进制、FOSS WinISI 原生、FOSS NSAS DA/CN、
  PP Systems UniSpec、Ocean Optics ProcSpec、Shimadzu UVProbe 原生、Horiba LabSpec 6 L6M。
- 基础格式：MATLAB MAT v5/v7 + RData、BUCHI NIRCal `.nir`、ASD FieldSpec rev 1/6/7/8
  （含内嵌校准）、Excel XLSX（`openpyxl` 通过 `spectra-io-excel[xlsx]` 可选安装）。

### Fixed
- RData：消费 `RDX2\nX\n` 后的 12 字节版本块，真实 `save()` 文件不再把版本整数
  当成 SEXP flags。
- ASD：`CLASSIFIER_FIELDS` 由 21 修正为厂商布局的 20，校准块偏移不再差 2 字节；
  样本生成器的 integration time / 参考 flag / 校准 IT 改为合法值。
- MAT v7：样本头版本改为 `0x0100`，`miCOMPRESSED` 长度计入 8 字节填充，
  scipy.io.loadmat 可直接读取。

## [0.1.0] - 2026-12-18

### Added
- 数据接口 v2：新增 `Signal`（`dims` / `coords` / `role` / `name` / `axis_dim`），
  `Dataset` 可承载多条信号（样品谱、背景谱、干涉图）与多维坐标（高光谱立方体）；
  `select` / `mean` / `to_table` 支持按名称、role 或索引选择信号。
- 检测层：`Probe`（容器/魔数事实）与 `Detection`（格式判定）分离，新增
  `PRIORITY_*` 语义与 `AmbiguousFormatError`，容器魔数不再被当成格式魔数。
- 注册契约：新增 `tests/conformance/test_registration.py`，强制 entry point、
  生成器、支持矩阵与插件集一致；残缺注册会让 CI 直接失败。
- Thermo OMNIC `.spa`：目录 key 102/103 的样品/背景干涉图作为额外 `Signal` 暴露。
- 核心：`Dataset` 模型、插件注册表（entry points）、格式嗅探（魔数支持带偏移）、
  `read_dataset` / `write_dataset` / `convert` / `list_formats`。
- 核心：`Dataset` 数据操作 —— `to_table`、`to_dataframe`、`select`、`mean`、`normalized`。
- 格式插件：
  - `spectra-io-jcamp-dx`（JCAMP-DX，读 + 写）
  - `spectra-io-csv`（CSV/TSV 表格，读 + 写；通用交换格式）
  - `spectra-io-bruker-opus`（Bruker OPUS `.0/.1/...`）
  - `spectra-io-thermo-grams`（GRAMS `.spc/.spn`，读 + 写）
  - `spectra-io-thermo-omnic`（OMNIC `.spa/.spg/.srs`）
  - `spectra-io-perkinelmer-sp`（PerkinElmer `.sp`，二进制 + ASCII 两种变体）
  - `spectra-io-jasco-jws`（JASCO `.jws`，OLE2 复合文档）
  - `spectra-io-renishaw-wdf`（Renishaw WiRE `.wdf`）
  - `spectra-io-agilent-uvprobe`（Agilent UV-Probe `.kin`，OLE2 嵌套存储）
  - `spectra-io-npy`（NumPy `.npy`，v1/v2/v3，读 + 写）
  - `spectra-io-spectral-table`（通用轴优先光谱表）
  - `spectra-io-spectral-evolution-sed`（Spectral Evolution `.sed`）
  - `spectra-io-scio`（Consumer Physics SCiO `.csv`）
  - `spectra-io-bruker-dpt`（Bruker OPUS `.dpt` 两列 ASCII）
  - `spectra-io-emsa-msa`（EMSA/MAS `.msa`，ISO 22029）
  - `spectra-io-avantes-ascii`（Avantes `.ttt/.trt/.irr/...`）
  - `spectra-io-horiba-labspec`（Horiba LabSpec `.txt/.dat`，三种布局）
  - `spectra-io-usgs-aref`（USGS AREF `.txt/.asc`）
  - `spectra-io-shimadzu-uvprobe`（Shimadzu UVProbe `.txt`）
  - `spectra-io-envi-sli`（ENVI 光谱库 `.sli` + `.hdr`）
- 命令行：`spectra-io formats|info|inspect|read|convert|export`。
- 工具链：合成样本生成器 `tools/fixtures-gen`、新插件脚手架 `tools/new-plugin.py`、
  支持矩阵生成器 `tools/support-matrix`。
- 一致性测试：`tests/conformance/test_plugin_contract.py` 对所有格式跑同一套契约
  （轴升序、float64、往返表格格式、读取确定性），并强制「运行时只依赖 numpy」这条约束。
- 自带最小 OLE2 复合文档读取器（JASCO .jws 需要），因此不依赖 olefile；
  读取器已上移到核心（`spectra_io.ole`），支持嵌套存储路径与迷你流。
- 插件级内容探测器（`FormatPlugin.detector`）：扩展名被多家厂商共用时按内容区分。
- 核心新增通用轴优先表格解析（`spectra_io.table`），多个厂商插件共用。
- 文档：架构说明、每格式字节级规格、格式知识溯源表、参考实现调研报告。

### Changed
- 检测层与插件注册重构：插件包目录成为单一注册源，根 `pyproject.toml` 不再逐插件
  维护 `tool.uv.sources` / `pythonpath`；`GENERATORS` 改为按命名约定自动发现，
  `tests/conftest.py` 扫描全部包源码。
- `FormatPlugin` 的 `priority` 在所有插件中显式赋值；内容证据同分时不再按字母序
  决胜，纯扩展名同分仍由 priority 兜底。
- OMNIC `.spg` / `.srs` 已补入插件扩展名与文件签名，支持矩阵与文档同步。

### Fixed
- 修复 Agilent `.kin` 被 `jasco-jws` 抢走：OLE2 容器只作为 `container`，不再写成
  JASCO 的格式魔数；合法 `.kin` 不再报 “the .jws file has no DataInfo stream”。
- 修复 Horiba/USGS 风格 `.txt` 被 `avantes-ascii` 抢占：弱探测器降级，同分场景由
  priority 决定。
- 修复 OMNIC `.spg` / `.srs` 扩展名缺失，以及 Agilent 生成器未注册导致 CI 仍全绿的问题。

### Docs
- 格式目录 `docs/formats/catalogue.json` 与支持矩阵对齐：ISO 22029 的 `.msa` 已由
  `spectra-io-emsa-msa` 实现，计数改为 20 已实现 / 36 待实现。
- 数据模型文档升级为 Signal/Dataset 双层结构；补充兼容层、多维坐标与多信号选择说明。

### Notes
- 所有测试样本都是**合成**的，仓库不包含任何厂商原始文件。
- 格式知识来自公开的格式说明与开源实现的**结构事实**。