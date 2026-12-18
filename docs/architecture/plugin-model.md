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
    description: str = ""
    priority: int = 100  # 同分时的决胜；数值小的优先
    experimental: bool = False
    api_version: int = PLUGIN_API_VERSION
    detector: Callable[[bytes, str], bool] | None = None
    container: str | None = None  # 例如 "ole2"；容器是前提，不是格式证据
```

`container` 与 `magic` 的区别是这次重构的核心：

- **容器**（`container`）描述文件的外壳，例如 OLE2。OLE2 被 JASCO、Agilent
  和大量其他厂商共用，因此它不能写进 `magic`，否则合法 `.kin` 会被
  `jasco-jws` 认领。
- **魔数**（`magic`）只能是格式特有的签名，例如 `b"WDF1"`、`b"\x0a\x0a\xfe\xfe"`。
- **探测器**（`detector`）是内容级判定，接收文件头和扩展名，用于区分共享扩展名
  的格式（`.txt`、`.csv`）。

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
1. Probe：读文件头 4096 字节，收集事实 —— 容器、magic 命中、detector 命中、扩展名。
2. Detection：把事实施加权重并排序：
   - detector 命中                +5000（最强）
   - magic 命中                   +1000 + 签名长度（每条）
   - 扩展名命中                   +100
   - 容器命中且已有格式证据       +10
3. 取最高分；同分按 priority（数值小的先）。
4. 若最高分、priority 都相同，且最高分包含内容证据 -> AmbiguousFormatError，
   不再按字母序随便选；只有扩展名同分时仍按 priority 兜底。
5. 没有任何格式证据 -> UnknownFormatError。
```

关键规则：

- 容器只是开关。`container="ole2"` 的插件在非 OLE2 文件上直接不参与；
  OLE2 文件也不会仅凭容器被任何插件认领。
- 扩展名是提示，必须有内容证据或“容器 + 扩展名”配合。一个改名为 `.dat`
  的 `.spa` 仍然靠魔数读出。
- `priority` 只在证据分数完全相同时生效。建议使用
  `PRIORITY_FORMAT_MAGIC`、`PRIORITY_VENDOR_DETECTOR`、`PRIORITY_CONTAINER`、
  `PRIORITY_WEAK_DETECTOR`、`PRIORITY_GENERIC_DETECTOR`、
  `PRIORITY_EXTENSION_ONLY` 这些常量，不要写字面量。仓库内插件必须显式声明
  priority；默认值 100 会被注册契约测试拒绝。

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
- 出现在由 `tools/support-matrix/generate.py` 生成的文档矩阵里。

漏注册 Agilent 的生成器、漏写 OMNIC 的 `.spg/.srs` 扩展名，都会让这些测试失败。

## 可选依赖

默认安装仍然只有 numpy。需要第三方解析器的格式把依赖放进**插件自己的 extra**，
例如：

```toml
[project.optional-dependencies]
xlsx = ["openpyxl>=3.1"]
```

reader 内部懒加载，缺失时抛 `MissingDependencyError` 并在消息里给出
`spectra-io-excel[xlsx]` 这类安装命令。核心不 import 可选依赖，检测层也不 import；
conformance 遇到 `MissingDependencyError` 会跳过该格式的可选路径，而不是让全量测试失败。

## 插件作者须知

1. **不要 import 别的插件**。共用代码请放进 core，CI 会检查。
2. **不要改 core**。需要新字段就用 metadata。
3. **不要提交厂商样本**，用合成样本；公开授权语料要逐文件登记来源、许可与 sha256。
4. **把偏移量写进文档**，每条都要有出处和置信度。
5. **出错要响**：文件损坏时抛 `FormatError` 并带上偏移量，不要返回半截数据。
