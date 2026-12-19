# Consumer Physics SCiO CSV 导出（.csv）

## 状态

- 插件：`spectra-io-scio`
- 格式键：`scio`（入口点 `scio`；`catalogue.json` 用 `scio-csv`）
- 扩展名：`.csv`
- 读：app 的 band 宽表与 developer 的分组宽表
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/scio.py` 的 `build_scio`，只生成 band 布局）；developer 布局没有生成器，只有读取器分支与一条“普通 CSV 不应被认领”的测试；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix="")` |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.csv`（与通用 CSV/表格插件共用） |

`detect` 完全靠内容，分两支：

1. 首行按 `,` 切分后，列名小写以 `band` 开头的列不少于 `MIN_BAND_COLUMNS` = 32 个；
2. 否则要求 head 文本同时包含 `num_wavelengths` 与 `wavelengths_start` 两个标记。

两者都不满足返回 `False`；命中记 5000 分，压过只靠扩展名的通用 CSV 插件，因此 `.csv` 不靠文件名区分。

## 布局

纯文本 CSV，无字节偏移。整文件按 UTF-8 解码（`errors="replace"`），丢弃空白行，首行即表头，按 `,` 切分并去空格。

band 布局（app 导出）：

| 步骤 | 规则 |
|---|---|
| 表头 | 列名小写以 `band` 开头即为一个波段列，记录其列下标 |
| 判定阈值 | 波段列 ≥ 32 个才走此分支 |
| X 轴 | 从列名里挑出数字与 `.` 组成的子串转 float；转换失败时退回该列在波段序列中的序号 |
| Y | 每行取全部波段列的值，形成一条谱；多行堆叠后转置为 `(波段, 行)` |
| 行过短 | 某行缺少某个波段列则抛 `FormatError`（`line N is shorter than the header`） |
| 元数据 | `scio.layout="band"`、`scio.band_count`、`x.unit="nm"` |

developer 布局（开发者导出）：

| 步骤 | 规则 |
|---|---|
| 分组 | 列名前缀 `spectrum`、`wr_raw`、`sample_raw` 三组（`startswith`，不要求下划线） |
| Y | 每行按组取值，按 `spectrum`、`wr_raw`、`sample_raw` 的顺序拼接成通道列 |
| 通道名 | `f"{组名}_{组内序号}"`，记入 `metadata["scio.channels"]` |
| X 轴 | `np.arange(行数)`，即点序号，不是波长 |
| 元数据 | `scio.layout="developer"`、`x.unit="nm"`（与点序号轴并不一致） |

## 角色映射

| 文件内容 | Dataset |
|---|---|
| band 列 | 唯一信号，`role="sample"`；形状 `(波段数, 行数)` |
| developer 的三组通道 | 唯一信号，`role="sample"`；形状 `(行数, 通道数)`，通道名进 metadata |
| 表头列名 | band 布局进 `metadata["scio.band_count"]`；developer 布局进 `metadata["scio.channels"]` |
| X | band 布局为列名中的波长（`nm`）；developer 布局为 0..N-1 的点序号 |

## 已知缺口

- developer 布局没有合成样本生成器，也没有专门的解析测试；只有检测侧覆盖。
- developer 布局的 X 是点序号，却写 `x.unit="nm"`，单位与轴语义不符。
- developer 布局不读 `num_wavelengths`/`wavelengths_start` 的数值，无法把点序号还原成波长。
- band 布局假设每行同长且列序固定，行短于表头直接报错，不补齐。
- 列名里没有可提取数字时 X 退化为序号，不写任何标记。
- 没有写出支持；未用真实 SCiO app/开发者导出对照。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 两种 CSV 布局与 `band` 宽表 | `docs/formats/catalogue.json` 的 `scio-csv` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/scio-csv.md`）；`docs/capabilities.md` 同述 | 上游 AGPL-3.0，仅取事实 | reported |
| ≥32 个 `band` 列、`num_wavelengths`/`wavelengths_start` 标记 | 仓库 `reader.py` 的既有实现 + 包内检测测试；`docs/provenance.md` 无对应行 | 本项目自有 | unknown（社区描述，未核实） |
| `spectrum_*`/`wr_raw_*`/`sample_raw_*` 分组 | 同上，且无合成样本佐证 | 本项目自有 | unknown |

`docs/provenance.md` 没有 SCiO 的登记行；band 布局有合成样本与测试，developer 布局两者都没有。
