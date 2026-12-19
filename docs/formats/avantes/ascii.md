# Avantes AvaSoft ASCII 导出（.ttt / .trt / .tit / .tat / .irr / .txt）

## 状态

- 插件：`spectra-io-avantes-ascii`
- 格式键：`avantes-ascii`（入口点 `avantes_ascii`；`catalogue.json` 用 `avantes` 一个键同时覆盖 ASCII 与二进制）
- 扩展名：`.ttt`、`.trt`、`.tit`、`.tat`、`.irr`、`.txt`
- 读：wave 表（分号/制表符/空白分隔）与两列 `.IRR` 轨迹
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/avantes_ascii.py` 的 `build_avantes` 与 `build_avantes_irr`）；未用真实 AvaSoft 导出对照；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix="")` |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_WEAK_DETECTOR` = 60 |
| 扩展名 | 见上，`.txt` 为通用后缀 |

`detect` 只看内容：把 head 按 UTF-8（`errors="replace"`）解码，逐行检查前 40 行，
按 `;` → `\t` → 空白的优先级切分，首格转小写等于 `wave` 即命中。
因此表头必须出现在前 40 个非空行内，且首列名必须是 `wave`（允许大小写差异）。
detector 命中记 5000 分，远高于扩展名，所以它能压过通用 CSV/表格插件；
检测失败时只剩扩展名分（100），`.txt` 会与通用文本插件正面竞争，胜负由 priority 决定。

## 布局

纯文本，无字节偏移。读取时整文件按 UTF-8 解码（`errors="replace"`），随后 `splitlines()` 并丢弃空白行。

两种布局由“是否存在 `wave` 表头”二选一：

| 布局 | 判定 | 主结构 |
|---|---|---|
| wave 表 | 某行首格（小写）为 `wave` | 表头 + 可选单位行 + 数值区 |
| 两列轨迹 | 找不到 `wave` 表头 | 逐行空白切分的两列数值 |

wave 表：

1. 分隔符选择顺序固定为 `;`、`\t`、空白，整行统一一种。
2. 表头行：首格为 `wave`，其余格是列名，记入 `metadata["avantes.columns"]`。
3. 表头后若下一行首格不是数字，则整行视为单位行（不校验列数），记入 `metadata["avantes.units"]`，
   `x.unit` 取该行第一格。
4. 数据行必须与表头列数完全一致，否则抛 `FormatError`（`line N has X cells but the header has Y`）。
5. 首列是 X，其余列是信号；一列时 Y 为一维，多列时按列堆叠成二维。
6. 若 `x[0] > x[-1]`，X 与 Y 一并反转，并写 `metadata["x.reversed"] = True`。
7. 表头之前的行若含 `:`，按首个冒号切成 key/value，key 小写并把空格换成下划线，
   写成 `metadata["avantes.<key>"]`。

两列轨迹（`.IRR`）：

- 逐行 `split()` 空白，少于 2 个 token 的行跳过。
- 前两个 token 转 float 作为 X、Y；**任何非数值行都直接抛 `FormatError`**，不跳过。
- 不读前言、不读单位、不做轴反转；Y 恒为一维。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 表头 `wave` 之后的各数值列 | 唯一信号，`role="sample"`；单列一维，多列按列堆叠 |
| 首列 X | `Axis(label="wavelength")`，单位取单位行第一格，缺省不带单位 |
| 单位行 | `metadata["avantes.units"]`（整行）与 `metadata["x.unit"]` |
| 表头列名 | `metadata["avantes.columns"]` |
| 表头前的 `key: value` 行 | `metadata["avantes.<key>"]` |
| 递减轴被重排 | `metadata["x.reversed"] = True` |

## 已知缺口

- 只有 wave 表与两列轨迹两支；含多个数据块、以注释字符开头的段、或带 `#` 指令的导出都没有分支。
- 两列分支遇前言会报错（例如 `Spectrometer: AvaSpec 2048` 这类行），而 wave 表分支允许前言。
- 无 BOM 处理：文件以 UTF-8 BOM 开头时首格变成 `\ufeffwave`，检测与表头识别都会失败。
- 单位行不校验列数，列数不符时单位可能错位。
- 数据行列数与表头不一致直接报错，不做补齐、不做跳过。
- 两列分支不记录列名、不识别单位、不做递减轴归一。
- 无写出支持；未用真实 AvaSoft 导出交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 扩展名集合与格式归属 | `docs/formats/catalogue.json` 的 `avantes` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/avantes.md`）与 `docs/formats/README.md` | 上游 AGPL-3.0，仅取事实 | reported |
| wave 表/两列两种布局、`;` 优先分隔 | 仓库 `reader.py` 的既有实现；`docs/provenance.md` 只有“Avantes 二进制”一行，无 ASCII 行 | 本项目自有 | unknown（社区描述，未核实） |
| 单位行与递减轴反转行为 | 同上，仅由合成样本与包内测试确认 | 本项目自有 | unknown |

合成样本由 `avantes_ascii.py` 生成，只覆盖 `Wave;Intensity;Counts` 表与无前言的两列轨迹；
真实 AvaSoft 导出（含前言、`*` 注释段、多块布局）未收集。
