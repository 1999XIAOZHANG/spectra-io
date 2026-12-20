# Plugin model

## 契约

```python
@dataclass(frozen=True)
class FormatPlugin:
    name: str  # "thermo-omnic"
    vendor: str  # "Thermo Fisher"
    extensions: tuple[str, ...]  # (".spa", ".spg", ".srs")
    magic: tuple[bytes | tuple[int, bytes], ...]  # 格式魔数（不是容器魔数）
    reader: Callable[[Path], Dataset] | None = None
    writer: Callable[[Path, Dataset], None] | None = None
    lazy_reader: Callable[[Path], Dataset] | None = None  # 1.6.0，可选
    description: str = ""
    priority: int = 100  # 同分时的决胜；数值小的优先
    experimental: bool = False
    api_version: int = PLUGIN_API_VERSION
    detector: Callable[[bytes, str], bool] | None = None
    container: str | None = None  # 例如 "ole2"；容器是前提，不是格式证据
    supports_directories: bool = False  # 目录型数据集（API v2）
    supports_files: bool = True  # 目录专用插件设为 False
    directory_entries: tuple[str | tuple[str, ...], ...] = ()
    directory_detector: Callable[[DirectoryFacts], bool] | None = None
    fallback: bool = False  # 通用回退读取器，只在“仅扩展名”并列时起作用
```

`container` 与 `magic` 的区别是这次重构的核心：

- **容器**（`container`）描述文件的外壳，例如 OLE2。OLE2 被 JASCO、Agilent
  和大量其他厂商共用，因此它不能写进 `magic`，否则合法 `.kin` 会被
  `jasco-jws` 认领。
- **魔数**（`magic`）只能是格式特有的签名，例如 `b"WDF1"`、`b"\x0a\x0a\xfe\xfe"`。
- **探测器**（`detector`）是内容级判定，接收文件头和扩展名，用于区分共享扩展名
  的格式（`.txt`、`.csv`）。

`lazy_reader` 是 1.6.0 的纯增量字段（`api_version` 不变）：

- `read_dataset(..., lazy=True)` 优先调用它，默认 `lazy=False` 仍走 `reader`；
- 它返回的 `Dataset` 可以带 `np.memmap` 或 `LazyArray`，由
  `Dataset.is_lazy` 如实报告；
- 无法映射时不得静默降级：返回完整加载的 Dataset，并写
  `metadata["lazy.reason"]`；
- 目前只有 `hdf5`、`nexus`、`envi-cube` 声明该字段，详见
  [lazy-loading.md](lazy-loading.md)。

## 发现：插件包是唯一真源

`packages/formats/*/*` 下的每个包就是一个插件。每个包的 `pyproject.toml`
声明自己的 entry point：

```toml
[project.entry-points."spectra_io.formats"]
agilent_uvprobe = "spectra_io_agilent_uvprobe:plugin"
```

核心用 `importlib.metadata.entry_points(group="spectra_io.formats")` 收集所有插件。
`uv` 的 workspace 通配符 `packages/formats/*/*` 会安装新包，因此**新增格式不需要
改根 `pyproject.toml`**。根配置只保留 core/csv/jcamp/thermo 这些被其他成员
依赖的内部包源，不承载格式清单。

脚手架 `tools/new-plugin.py` 会同时创建插件包、合成样本生成器、格式文档和
测试骨架。样本生成器按约定命名：

```
fixtures_gen/<plugin_key_with_underscores>.py
fixtures_gen.<plugin_key_with_underscores>.generate_<...>
```

`tools/fixtures-gen` 在导入时按该约定自动发现生成器，不再维护手工 `GENERATORS`
字典。

## 探测与判定

检测分两步，代码分别在 `probe.py` 与 `sniff.py`：

```
1. Probe：读文件头 `HEAD_BYTES`（默认 64 KiB），收集事实 —— 容器、magic 命中、detector 命中、扩展名。
   扩展名按“整个文件名”匹配（name.lower().endswith(ext)），因此 .asm.json 这类
   多段扩展名与写出端（_plugin_for_output）使用同一套语义。
2. Detection：把事实施加权重并排序：
   - detector 命中                +5000（权重最高）
   - magic 命中                   +1000 + 签名长度（每条）
   - 扩展名命中                   +100
   - 容器命中且已有格式证据       +10
3. 取最高分。分数相同时的次序：
   a. 只有扩展名证据时，fallback=True 的通用读取器排在前面；
   b. 其余情况按 priority（数值小的先）；
   c. 仅扩展名证据时，声明更长的扩展名优先（.asm.json 压过 .json）；
   d. 最后才是插件名字典序。
4. 若最高分、priority 都相同，且最高分包含内容证据 -> AmbiguousFormatError，
   不再按字母序随便选；只有扩展名同分时仍按上面的次序兜底。
5. 没有任何格式证据 -> UnknownFormatError。
```

关键规则：

- 探测窗口是 `spectra_io.sniff.DEFAULT_HEAD_BYTES`（64 KiB），可用环境变量
  `SPECTRA_IO_HEAD_BYTES` 覆盖，上限 `MAX_HEAD_BYTES`（1 MiB）。窗口只影响
  detector 能看到多少前缀，不改变 reader 读取文件的方式；detector 不得假设
  “最多只有 4 KiB”，也不得用 `len(head)` 推断文件大小（短文件会少于窗口）。
- 容器只是开关。`container="ole2"` 的插件在非 OLE2 文件上直接不参与；
  OLE2 文件也不会仅凭容器被任何插件认领。
- 扩展名是提示，必须有内容证据或“容器 + 扩展名”配合。一个改名为 `.dat`
  的 `.spa` 仍然靠魔数读出。
- `priority` 只在证据分数完全相同时生效。建议使用
  `PRIORITY_FORMAT_MAGIC`、`PRIORITY_VENDOR_DETECTOR`、`PRIORITY_CONTAINER`、
  `PRIORITY_WEAK_DETECTOR`、`PRIORITY_GENERIC_DETECTOR`、
  `PRIORITY_EXTENSION_ONLY` 这些常量，不要写字面量。仓库内插件必须显式声明
  priority；默认值 100 会被注册契约测试拒绝。
- `fallback=True` 只留给**通用**读取器（当前只有 `csv`）。厂商插件的 detector
  没命中时，扩展名就是唯一证据，此时通用读取器必须能接手，否则普通 CSV/TXT
  会被某个厂商插件按扩展名认领并报出该厂商的格式错误。这条规则不改动任何
  内容证据判定：厂商 detector 一旦命中（5000 分）仍然胜出。注册契约测试禁止
  带 magic / container 或使用厂商级 priority 的插件声明 `fallback`。
- 多段扩展名（`.asm.json`）在检测端与写出端语义一致：都按整个文件名匹配，
  并列时声明更长扩展名的一方胜出。

## 目录型输入（Plugin API v2）

有些仪器把一次测量存成目录：Bruker TopSpin 的 `<name>.d/` 里有 `acqus` 和
`fid`/`ser`，Agilent/Varian 用 `fid` + `procpar`。文件管道读探测窗口内的头部，
目录没有头部，因此 v1.1.0 增加了一条**独立的目录探测路径**，但不改变文件 API：

```python
from spectra_io import PLUGIN_API_VERSION, FormatPlugin

plugin = FormatPlugin(
    name="bruker-topspin",
    vendor="Bruker",
    extensions=(".d",),
    reader=read_topspin,  # 收到的仍然是 Path，只是这次指向目录
    api_version=PLUGIN_API_VERSION,
    supports_directories=True,
    supports_files=False,  # 目录专用：扩展名 .d 不能让它认领普通文件
    directory_entries=("acqus", ("fid", "ser")),  # acqus 且 (fid 或 ser)
    priority=PRIORITY_VENDOR_DETECTOR,
)
```

- `supports_directories` 是显式 opt-in。没有它的插件永远不会被目录路径调用。
- `supports_files=False` 用于纯目录格式，避免 `.d`/`.raw` 这类扩展名在文件
  路径上误抢。
- `directory_entries` 里字符串表示“必须存在”，元组表示“至少一个存在”。
  这覆盖了大多数厂商布局；更复杂的嵌套结构用 `directory_detector`，它接收
  `DirectoryFacts`（`path`、`names`、`suffix`），返回布尔值。
- 目录证据与文件证据使用同一套权重：detector 命中 5000，目录项命中
  `MAGIC_SCORE + 项数`，扩展名 100。同分仍按 `priority`，有内容证据的同分
  抛 `AmbiguousFormatError`。
- **目录名本身不能单独认领**：扩展名分只在目录项或 detector 已经命中时叠加。
  空目录 `sample.D/` 会保持 `UnknownFormatError`，不会因为某个插件声明了 `.d`
  就变成 NMR 数据——厂商对 `.d` / `.raw` / `.D` 的复用太多，目录名比文件扩展名
  更弱。这条规则使「目录型格式」不会退化成按名字猜。
- `PLUGIN_API_VERSION = 2`；核心仍接受 v1 插件，但 v1 插件声明目录字段会被
  注册层拒绝。v1 插件保持“只收文件”的原行为。
- `Registry.detect()` 在 `path.is_dir()` 时走目录探测；`read_dataset()`、
  CLI `info/inspect/read/convert/export` 不需要改调用方式。
- `FormatRejection` 也支持相同的目录字段，便于以后把 Waters `.raw/`、
  Shimadzu `.lcd/` 这类“认得出但不支持”的目录变成可操作的拒绝。

## 已知但不支持（rejection）

有些格式我们**认得出但决定不读**，例如 WiTec 原生 `.wip`、ANDI/MS NetCDF、
1.0.0 范围外的 mzML。它们不应该伪装成插件，也不应该退回成普通的
`UnknownFormatError`。核心为此提供独立的声明通道：

```python
from spectra_io import FormatRejection, PRIORITY_EXTENSION_ONLY

rejections = (
    FormatRejection(
        name="witec-wip",
        vendor="WiTec",
        extensions=(".wip", ".wid"),
        reason="WiTec native project containers are undocumented.",
        suggestion="Export from WiTec to TXT/CSV and use the spectral-table plugin.",
        priority=PRIORITY_EXTENSION_ONLY,
    ),
)
```

- 声明通过 `spectra_io.rejections` entry-point group 发布，**不进入**
  `spectra_io.formats`，所以不改变 `FormatPlugin` 契约，也不会出现在支持矩阵里。
- 判定复用同一套 Probe/Detection 证据链：扩展名、magic、detector、容器；
  reader 与 rejection 各算一次分，**reader 同分优先**；只有 rejection 的内容证据
  严格强于 reader 时才拒绝。这样 MS2-only `.mzml` 会压过 MS1 reader 的
  “仅扩展名”声明，而 MS1 或 MS1+MS2 混合文档仍由 reader 认领。
- 命中后抛 `KnownButRejectedError`，带 `format_name`、`reason`、`suggestion`；
  与 `UnknownFormatError` 是不同类型。
- 多个 rejection 同分时仍抛 `AmbiguousFormatError`，不按字母序猜。
- CLI 捕获 `KnownButRejectedError` 后打印 `error:`、`reason:`、`hint:`，
  不打印 traceback。
- `reason` 必填，`suggestion` 应给出导出路径或替代格式；注册契约测试会拒绝空值。

## 扩展名冲突

同一个扩展名被多家厂商占用时，按**证据强度**决定归属，不按注册顺序：

| 冲突 | 处理 | 原因 |
|---|---|---|
| `.dat`：ENVI 立方体 / Horiba LabSpec 文本 / 轴优先表格 | ENVI 去掉 `.dat`，改用二进制内容探测（含 NUL 或非 UTF-8 头部） | detector 5000 分远高于扩展名 100 分；只靠扩展名会让 `envi-cube` 抢走两列文本 |
| `.img`：ENVI 立方体 / Hamamatsu ITEX | 两边都保留扩展名，Hamamatsu 靠 ITEX 魔数胜出 | `EVF` 有真魔数，ENVI 立方体没有 |
| `.spc`：Thermo GRAMS / Bruker ESP / Shimadzu 原生 | GRAMS 用版本字节 + 头长，ESP 用 `DOS` 键 + 成对 `.par`，Shimadzu 走 OLE2 容器 | 三方都有内容证据，纯扩展名不参与决胜 |

原则：

1. 有魔数的一方写 `magic`，没有的一方写 `detector`；
2. 双方都只有扩展名时，靠 `priority` 让位，并在格式文档里写明谁是兜底；
3. 目录型格式（`.d`、`.raw`）必须 `supports_files=False`，否则会抢普通文件；
4. 每次调整冲突都要在对应格式文档的「检测」一节写清理由，并补一条反例测试。

## 契约测试

`tests/conformance/test_plugin_contract.py` 对所有能内容自识别的插件跑同一组断言：

- 读取返回 `Dataset`，轴升序、float64、形状合法；
- 经表格格式（CSV）往返后数值不变；
- 同一文件重复读取结果一致；
- 插件元数据完整（名称唯一、小写、有扩展名、API 版本匹配）。

`tests/conformance/test_registration.py` 负责注册完整性。它会扫描
`packages/formats`，要求每个包：

- 在磁盘上存在，并能 import 出 `plugin`；
- 在 `spectra_io.formats` entry point 组里恰好注册一次；
- 有合成样本生成器（如果它靠 magic / detector / container 自识别）；
- 使用显式的 `PRIORITY_*`，且不把 OLE2 这类容器魔数塞进 `magic`；
- 出现在 `docs/formats/README.md` 的支持矩阵里。

漏注册 Agilent 的生成器、漏写 OMNIC 的 `.spg/.srs` 扩展名，都会让这些测试失败。

## 依赖边界（D1）

一条硬规则：**核心与默认插件只依赖 numpy**。

| 层 | 允许的依赖 | 说明 |
|---|---|---|
| `spectra-io`（core） | `numpy>=1.24` | 数据模型、注册、嗅探、OLE2/二进制/表格解析 |
| 默认插件 | `spectra-io` + `numpy` | 纯 Python + 标准库解析器；检测层不 import 任何可选依赖 |
| 重容器插件 | 自己的 extra | 只有显式安装 extra 时才 import 第三方解析器 |

### 重容器能力走插件 extras

重型容器格式（HDF5、NetCDF、Parquet、OOXML）不把依赖塞进默认安装，而是由
**插件自己的 extra** 承担：

| 能力 | 包 | extra | 依赖 | 状态 |
|---|---|---|---|---|
| MAT v7.3（HDF5） | `spectra-io-matlab` | `hdf5` | `h5py>=3.8` | 已实现 |
| Excel XLSX | `spectra-io-excel` | `xlsx` | `openpyxl>=3.1` | 已实现 |
| 通用 HDF5 | `spectra-io-hdf5` | `hdf5` | `h5py>=3.8` | 已实现 |
| NetCDF-4 | `spectra-io-netcdf` | `nc4` | `h5py>=3.8` | 已实现 |
| Parquet | `spectra-io-parquet` | `parquet` | `pyarrow>=14` | 已实现 |

规则：

1. extra 名字描述**能力**而不是厂商名：`hdf5`、`xlsx`、`netcdf`、`parquet`。
2. reader 内部懒加载：`import h5py` 只能出现在真正读取该容器的函数里；缺失时抛
   `MissingDependencyError`，消息里给出 `spectra-io-<plugin>[<extra>]` 安装命令。
3. 核心与检测层永远不 import 可选依赖；`probe.py` / `sniff.py` 只看字节。
4. conformance 遇到 `MissingDependencyError` 会 skip 该格式的可选路径，而不是让全量测试失败。
5. 新增 extra 必须同步 `uv.lock`，锁文件只允许 pypi.org 源。
6. 默认套件必须在**没有安装任何 extra** 的环境下通过；`uv sync --all-packages`
   只安装默认依赖，装了 extra 才跑可选路径。

### GPL / AGPL 实现不进入依赖

GPL、AGPL、LGPL 实现**不进入** `dependencies`、`optional-dependencies`、workspace
members 或默认测试路径。它们只能放在仓库外的独立环境里作为对照：

- 独立环境、独立进程运行，不 import 进 core/插件；
- 输出只允许可观察的格式事实（偏移、字段、数值）；
- 结论要写进 `docs/formats/` 的规格，并注明来源。

判断标准很简单：**移除某个包后 `uv sync --all-packages` 仍能安装、默认 `pytest`
仍能通过，它就是可选能力；否则它是默认依赖，不能引入。**

## 插件作者须知

1. **不要 import 别的插件**。共用代码请放进 core，CI 会检查。
2. **不要改 core**。需要新字段就用 metadata。
3. **不要提交厂商样本**，用合成样本；公开授权语料要逐文件登记来源、许可与 sha256。
4. **把偏移量写进文档**，每条都要有出处。
5. **出错要响**：文件损坏时抛 `FormatError` 并带上偏移量，不要返回半截数据。
