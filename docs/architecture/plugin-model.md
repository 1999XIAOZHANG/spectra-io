# Plugin model

## 契约

```python
@dataclass(frozen=True)
class FormatPlugin:
    name: str  # "thermo-omnic"
    vendor: str  # "Thermo Fisher"
    extensions: tuple[str, ...]  # (".spa", ".spg", ".srs")
    magic: tuple[bytes, ...]  # 文件头魔数
    reader: Callable[[Path], Dataset] | None = None
    writer: Callable[[Path, Dataset], None] | None = None
    description: str = ""
    priority: int = 100  # 魔数冲突时小的优先
    experimental: bool = False  # 还没稳定
    api_version: int = PLUGIN_API_VERSION
```

## 发现

插件通过 entry point 组 `spectra_io.formats` 注册：

```toml
[project.entry-points."spectra_io.formats"]
thermo_omnic = "spectra_io_thermo_omnic:plugin"
```

核心用 `importlib.metadata.entry_points(group="spectra_io.formats")` 收集所有插件。
显式注册（`Registry.register`）优先级更高，测试和 CLI 都用它。

## 嗅探

```
1. 读文件头 64 字节
2. 每个插件打分：魔数命中 +1000+长度，扩展名命中 +100
3. 取最高分；同分按 priority（小的先），再按名字
4. 无人命中 -> UnknownFormatError
```

魔数永远压过扩展名，所以一个被改名成 .dat 的 .spa 照样能读。

魔数可以带偏移：写成 `(offset, bytes)` 即可。SPC 的版本字节在偏移 1，
JASCO 的 OLE2 魔数在偏移 0，都是这种写法。

## 契约测试

`tests/conformance/test_plugin_contract.py` 会对**每个**已安装插件跑同一组断言：

- 读取返回 `Dataset`，轴升序、float64、形状合法；
- 经表格格式（CSV）往返后数值不变；
- 同一文件重复读取结果一致；
- 插件元数据完整（名称唯一、小写、有扩展名、API 版本匹配）。

新增插件只要放进仓库并提供合成样本生成器，就自动进入这套测试。

## 插件作者须知

1. **不要 import 别的插件**。共用代码请放进 core，CI 会检查。
2. **不要改 core**。需要新字段就用 metadata。
3. **不要提交厂商样本**，用合成样本。
4. **把偏移量写进文档**，每条都要有出处和置信度。
5. **出错要响**：文件损坏时抛 `FormatError` 并带上偏移量，不要返回半截数据。