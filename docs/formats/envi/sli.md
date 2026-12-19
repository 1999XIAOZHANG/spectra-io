# ENVI 光谱库（.sli + .hdr）

## 状态

- 插件：`spectra-io-envi-sli`
- 格式键：`envi-sli`（入口点 `envi_sli`，`catalogue.json` 同名）
- 扩展名：`.sli`，头文件为同名 `.hdr`
- 读：文本头 + 二进制载荷；一行一条谱
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/envi_sli.py` 的 `build_sli` 与 `build_hdr`，`float32` 小端、`data type = 4`）；未用真实 ENVI 库对照；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix="")` |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.sli` |

`detect` 把 head 解码后取首行，`strip().upper()` 等于 `ENVI` 即命中。它匹配的是**头文件**的形态，
而插件声明的扩展名是 `.sli`、载荷是二进制，首行不会是 `ENVI`。
因此对真实的 `.sli` 文件，detector 实际不生效，选中完全依赖扩展名（100 分）。
`.hdr` 本身也能命中 detector，但 `.hdr` 不在本插件的扩展名集合里，需要显式指定插件才会读。

## 布局

`.hdr`：纯文本，逐行解析。

| 规则 | 说明 |
|---|---|
| 首行 | 必须为 `ENVI`（`strip().upper()` 比较），否则抛 `FormatError` |
| 键值 | 其余行按第一个 `=` 切分，键转小写；不含 `=` 的行忽略 |
| 集合 | 值以 `{` 开头且不以 `}` 结尾时，继续拼接后续行直到闭合 |
| 集合解析 | 去掉花括号后按 `,` 切分，得到字符串列表（数值不转 float） |
| 数值 | 全匹配 `[-+]?\d+` 存 `int`；全匹配 `[-+]?\d*\.\d+([eE][-+]?\d+)?` 存 `float`；否则原样字符串 |

载荷定位：同目录、同 basename 的 `.hdr`；若头里 `data file` 是非空字符串且该相对路径存在，则改用该文件。头文件缺失或载荷短于声明长度都会抛 `FormatError`。

载荷解码：

| 头字段 | 作用 |
|---|---|
| `data type` | 映射 numpy dtype，缺省 4 |
| `byte order` | 为 1 且 dtype 带 `<` 前缀时改成 `>`；`u1` 无端序前缀 |
| `header offset` | 跳过的字节数，缺省 0 |
| `samples` / `lines` | 必须都 > 0，否则报错；`samples` 是每行点数，`lines` 是谱数 |

`data type` 映射表（reader.py 的 `DATA_TYPES`）：1→`u1`、2→`<i2`、3→`<i4`、4→`<f4`、5→`<f8`、12→`<u2`、13→`<u4`、14→`<i8`、15→`<u8`；表外的值直接抛 `FormatError`。

形状与轴：

- 元素数 = `len(payload_after_offset) // itemsize`，尾部不足一个元素的部分丢弃；统一转 `float64`。
- 取前 `samples × lines` 个元素按 `(lines, samples)` 变形后转置，得 `(samples, lines)`。
- `wavelength` 列表长度等于 `samples` 时作为 X；否则 X 退化为 `0..samples-1`，**不写任何回退标记**。
- `x.unit` 取 `wavelength units`；`interleave` 被完全忽略。
- 若 `x[0] > x[-1]`，X 与 Y 一并反转并写 `metadata["x.reversed"] = True`。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 载荷里每条谱 | 唯一信号，`role="sample"`；形状 `(samples, lines)`，第二维即谱序号 |
| `wavelength` | `Axis(unit=<wavelength units>, label="wavelength")` |
| `spectra names` | `metadata["envi.spectra_names"]`（完整列表），不落到信号名 |
| 其它头字段 | `metadata["envi.<小写键>"]`；列表型只写长度 |
| `wavelength units` | `metadata["x.unit"]` |

## 已知缺口

- detector 面向 `.hdr` 首行，对二进制 `.sli` 永不命中；识别实际只靠扩展名。
- 头文件只按 `path.with_suffix(".hdr")` 查找，同目录下 `.HDR` 或别的命名不会被发现。
- `interleave` 字段被忽略；BIL/BIP 布局的 `.sli` 会按 BSQ 解释，结果错误且不报错；`data type` 只支持上表 9 种（6、9 等复数类型直接报错）。
- `wavelength` 数量与 `samples` 不符时静默退化为索引轴，不写标记（`envi-cube` 会写标记）。
- 载荷超过 `samples × lines` 的尾部数据被静默丢弃；少于声明长度才报错。
- `spectra names` 与 `envi.spectra_names` 存的是字符串列表，未做名称到信号列的绑定。
- 不校验 `file type`，立方体头也能被本插件读成“lines 条谱”；无写出支持；未用真实 ENVI 光谱库交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 头首行 `ENVI`、`key = value` 语义、`samples`/`lines`/`data type`/`byte order` | `docs/provenance.md` 第 170 行（公开 ENVI 头格式描述 + 仓库既有 `envi-sli` 实现） | 不适用（公开格式描述） | reported |
| data type 与 byte order 的 numpy 映射 | `docs/provenance.md` 第 171 行（`envi-cube` 同源映射） | 本项目自有 | verified（仅对合成样本） |
| `wavelength` 数量不符时退化为索引轴 | `docs/provenance.md` 第 173 行的 cube 行为；`.sli` 侧同样退化但不写标记 | 本项目自有 | verified（仅对合成样本） |
| 光谱库一行一谱、`spectra names` | `catalogue.json` 的 `envi-sli` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/envi-sli.md`）+ 仓库 `reader.py` | 上游 AGPL-3.0，仅取事实 | reported |

合成样本由 `envi_sli.py` 生成（32 点 × 3 谱，`float32` 小端）；真实 ENVI 光谱库（含 `.HDR` 大小写、
BIL 交错、复数数据类型）未收集。
