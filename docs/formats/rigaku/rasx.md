# Rigaku SmartLab `.rasx`（ZIP 容器，1D 衍射曲线）

## 状态

- 插件：`spectra-io-rigaku-rasx`
- 格式键：`rigaku-rasx`
- 扩展名：`.rasx`
- 容器：ZIP（`PK\x03\x04`）
- 读：`root.xml` + `Data*/MesurementConditions*.xml` + `Data*/Profile*.txt`
- 写：不支持
- 验证：合成 ZIP + 包内测试；真实 SmartLab 文件尚未入库，插件标记 `experimental=True`

`.rasx` 与 ASCII `.ras` 是两个独立格式：`.ras` 由 `spectra-io-xrd-ascii` 读取，
`.rasx` 由本插件读取。两者不看 `path.stem`，也不做 `startswith(".ras")` 判断，
只按完整后缀认领；`tests/conformance/test_rigaku_rasx_boundary.py` 从两个方向锁住边界。

## 文件结构

```text
sample.rasx                       # ZIP
├── root.xml                      # 测量清单
├── Data0/
│   ├── MesurementConditions0.xml # 测量条件（原文拼写只有一个 s）
│   └── Profile0.txt              # 角度、强度、衰减因子
├── Data1/
│   ├── MesurementConditions1.xml
│   └── Profile1.txt
└── ...
```

- `root.xml` 的直接子元素名形如 `Data0`、`Data1`；数字后缀就是测量序号。
- 每个 `DataN` 目录下，`ProfileN.txt` 是数据，`MesurementConditionsN.xml` 是条件。
- 图像/二维测量可能只有 `ImageN.bin` 而没有 `ProfileN.txt`；本读取器跳过这类目录，
  并在 metadata 记录 `rasx.skipped_folders`，不会把二维图像误当一维曲线。

## 检测

```python
extensions = (".rasx",)
detector(head, suffix): suffix == ".rasx" and head.startswith(b"PK\x03\x04")
priority = PRIORITY_VENDOR_DETECTOR
```

- ZIP 魔数本身不是格式证据，必须同时满足 `.rasx` 后缀。
- 4 KB 文件头里看不到 ZIP 目录，因此 `root.xml` / `Data*` 的校验放在 reader：
  缺 `root.xml`、没有 `Data*` 目录、没有可读 `Profile*.txt` 都会给出明确的 `FormatError`，
  不会静默回落到 ASCII 或通用表格读取器。
- 非 ZIP 的 `.rasx` 只拿到后缀分（弱证据），仍会被本插件认领，但 reader 会拒绝，
  与 JEOL JDF 等插件的「后缀弱、内容强」约定一致。
- `.ras` 永远不匹配本插件；`.rasx` 永远不匹配 `xrd-ascii`，双向用例见 conformance。

## `root.xml` 与目录发现

- 解析 `root.xml` 的直接子元素；名字以 `Data` 开头的作为测量目录。
- 也接受 `<Data>Data0</Data>` 这种把目录名放在文本里的变体。
- XML 命名空间会被剥离，`{urn:...}Data0` 与 `Data0` 等价。
- `root.xml` 不是良构 XML 时，回退到扫描 ZIP 成员里的 `Data*/Profile*.txt`，
  并在 `rasx.root_error` 记录解析错误，数据仍可读。
- `root.xml` 未列出的 `Data*` 目录也会被读取：真实版本之间清单可能不完整，
  数据优先于清单。已列出的目录先读，其余按目录序号排序后追加。
- ZIP 成员名中的反斜杠（Windows 工具写入）按 `/` 归一化后再匹配。

## `ProfileN.txt`

- 文本编码：UTF-8（可带 BOM）、UTF-16（按 BOM）、CP932、Latin-1 依次尝试。
- 列：`扫描角`、`强度`、可选 `衰减因子`，至少 2 列；第 4 列及以后忽略，
  但记录实际列数 `columns`。
- 分隔符：制表符、逗号、分号、空白都接受；公开转换器使用制表符。
- 空行、以 `#` / `!` / `//` 开头的注释行、无法解析为数字的行会被跳过，
  数量记录在 `skipped_lines`。
- 少于 2 行、角度或强度非有限值、角度非单调 → `FormatError`。
- 角度严格递减时整体反排，并设置 `metadata["x.reordered"] = True`。

## `MesurementConditionsN.xml`

**文件名确实是 `Mesurement`（一个 `s`）**，这是厂商原文；读取器同时接受
`MeasurementConditions` 的拼写，但只把前者写进文档与 fixture。

条件 XML 的 schema 随 SmartLab Studio II 版本变化，所以不写死 XPath。读取器把
所有叶子文本与属性摊平成「路径 → 值」，再按语义别名取字段：

| 字段 | 来源（不区分大小写） |
|---|---|
| `target` | `Target` / `TargetName` / `Anode` / `XRayTarget` |
| `wavelength_angstrom` / `wavelengths_angstrom` | 叶子名含 `wavelength`；优先 `alpha1`，并保留全部波长 |
| `scan_axis` / `scan_axis_unit` | `Axis` 元素中 `State="Scan"` 的 `Name` / `Unit`；没有则取第一个 `Axis` |
| `start` / `stop` / `step` / `speed` | `Start` / `Stop` / `Step` / `Speed` 等，优先路径含 `scan` 的叶子 |
| `sample_name` | 路径含 `Sample` 的 `Name` / `Id`，或 `SampleName` / `SampleId` |
| `slits` | 路径含 `Slit`，或叶子名为 `Divergence` / `Receiving` / `Soller` / `Scatter` |

- 条件文件缺失或 XML 损坏不会阻止数据读取；记录 `conditions_error`，轴回退为
  `2Theta` / `deg`。
- 摊平后的全部条件字段保存在 `rasx.scan_records[N].condition_fields`，
  便于排查版本差异；`metadata["vendor"]` 只保留上表的关键字段。

## 数据映射

- 每个 `DataN/ProfileN.txt` → 一条 `Signal`：
  - `dims=("x",)`
  - `name="DataN"`
  - `role="sample"`
  - `x`：扫描角，`label` 取条件 XML 的扫描轴名（缺省 `2Theta`），`unit` 取 `Axis@Unit`
    （缺省 `deg`）
  - `values`：原始强度，单位 `counts`
- 多测量 → 多条 Signal，`primary=0`（`Data0`）。
- **衰减列不参与主值**：强度保持 `ProfileN.txt` 原值，不乘衰减因子；衰减因子的
  是否存在、是否变化、最小/最大值写入 metadata（见下）。
- 轴降序时反排，`x` 与强度、衰减列一起反排。

## metadata

| 键 | 含义 |
|---|---|
| `x.label` / `x.unit` | 主 Signal 的轴标签/单位 |
| `y.label` / `y.unit` | `counts` / `counts` |
| `x.reordered` | 任一扫描降序并为升序时为 `True` |
| `rasx.container` | `zip` |
| `rasx.root` | `root.xml` 的实际成员名 |
| `rasx.data_folders` | 处理顺序中的 `Data*` 目录 |
| `rasx.scan_count` | Signal 数 |
| `rasx.scan_records` | 每个测量的点数、成员名、列数、跳过行数、条件字段、衰减摘要 |
| `rasx.skipped_folders` | 没有 `Profile*.txt` 的 `Data*` 目录 |
| `rasx.root_error` | `root.xml` 解析失败时的错误文本 |
| `rasx.attenuator_present` / `_applied` / `_varies` | 衰减列存在 / 未应用 / 是否变化 |
| `rasx.confidence` | `reported` |
| `vendor` | `format`、`root`、`measurements` 关键字段列表 |

衰减摘要形如：

```json
{"present": true, "varies": true, "min": 1.0, "max": 4.0, "unique": [1.0, 4.0]}
```

## 错误

所有错误都是 `FormatError(format_name="rigaku-rasx")`，消息给出可执行的导出建议：

- 不是可读 ZIP；
- ZIP 内没有 `root.xml`；
- `root.xml` 没有 `Data*` 目录，且 ZIP 里也没有；
- 没有可读的 `Data*/Profile*.txt`；
- 某个 `ProfileN.txt` 行数不足、含非有限值或角度非单调。

## 变体与已知缺口

| 变体 | 处理 |
|---|---|
| `Data0`、`Data1`、… 多测量 | 每个目录一条 Signal |
| `root.xml` 带命名空间 | 剥离命名空间后按 `Data*` 匹配 |
| `root.xml` 损坏/缺目录 | 回退扫描 ZIP 成员，或跳过 |
| 只有 `ImageN.bin` 的二维/图像测量 | 跳过，不误读 |
| `ProfileN.txt` 两列 | 接受，无衰减列 |
| `ProfileN.txt` 三列 | 第三列作为衰减摘要，不应用 |
| UTF-16 / UTF-8 BOM | 支持 |
| 反斜杠成员名 | 归一化后支持 |
| 非 2θ 扫描轴（Omega/Chi/Phi 等） | 按文件声明读取，标签照写；不做轴类型判断 |
| 衰减列校正 | 第一版明确不应用，留给调用方 |
| 二维图像重建 | 不支持 |
| 峰识别/背景/Rietveld | 不支持 |

## 测试与样本

- fixture 生成器：`tools/fixtures-gen/src/fixtures_gen/rigaku_rasx.py`
- 提交样本：`tests/fixtures/rigaku-rasx/sample.rasx`（确定性 ZIP：固定时间戳、STORED）
- 包内测试：`packages/formats/rigaku/rasx/tests/test_rigaku_rasx.py`
- 边界测试：`tests/conformance/test_rigaku_rasx_boundary.py`
- 生成/校验：

```bash
python -m fixtures_gen rigaku-rasx --out tests/fixtures/rigaku-rasx/sample.rasx
python -m fixtures_gen rigaku-rasx --out tests/fixtures/rigaku-rasx/sample.rasx --verify
```

合成文件包含两次测量：`Data0` 衰减恒为 1，`Data1` 在中途从 1 变到 4，
用于证明读取器保留但不应用衰减列。

## 来源与许可

只取结构事实，不复制任何实现代码；真实厂商文件未入库。

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `.rasx` 是 ZIP，含 `root.xml`、`DataN/MesurementConditionsN.xml`、`DataN/ProfileN.txt`；`Mesurement` 为原文拼写 | [SudachiTech 转换程序说明](https://sudachitech.hatenablog.com/entry/2024/09/27/173605) | 博客代码许可待核实；仅取事实 | reported |
| `root.xml` 的 `Data*` 子元素名给出测量目录；`ProfileN.txt` 为 UTF-8 BOM、制表符分隔三列（角度、强度、衰减） | 同上，以及 [DARA `dara.xrd`](https://cedergrouphub.github.io/dara/_modules/dara/xrd.html) | DARA：MIT；仅取事实 | reported |
| `Profile*.txt` 列语义为 scan_angle、intensity、attenuation；`.rasx` 读取器保留衰减列而不应用 | [rietx pattern files 文档](https://rietx.org/docs/stable/reference/pattern-files.html) | rietx：MIT；仅取事实 | reported |
| `.rasx` 为 SmartLab Studio II 的 ZIP 数据文件，内部可含 `Data0/Image0.bin` | [FileXT RASX](https://filext.com/file-extension/RASX)、[Toney Group RASX 说明](https://toneygroupcu.github.io/code_website/Rigaku/intro/) | 仅事实 | reported |
| 条件 XML 的 `Axes/Axis` 含 `Name`/`State`/`Position`/`Unit`/`Offset`/`Resolution`，`ScanInformation` 含 `Step`/`Speed` | [SudachiTech 转换程序说明](https://sudachitech.hatenablog.com/entry/2024/09/27/173605) | 仅取事实 | reported |

未核实项：`root.xml` 的完整 schema、条件 XML 的完整字段表、`ProfileN.txt` 是否所有版本
都固定三列。读取器对这三项都采用容忍式解析，并在 metadata 保留原始字段以便后续对拍。
