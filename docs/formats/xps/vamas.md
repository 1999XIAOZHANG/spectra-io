# VAMAS / ISO 14976（`.vms`）

## 状态

- 插件：`spectra-io-vamas-xps`
- 格式键：`vamas-xps`
- 扩展名：`.vms`
- 读：VAMAS 表面化学分析标准数据交换格式（XPS/AES 等），REGULAR 与 IRREGULAR 两种扫描模式
- 写：不支持
- 验证：仅合成样本；ISO 14976 正文付费，插件标记 `experimental=True`，文档只写结构事实

## 布局

VAMAS 是**位置语义**文本格式：每行一个裸值，含义由前面的记录决定，因此解析必须按状态机
逐条消费，不能按行猜。结构分两层。

### 文件头

依次为：格式标识行、机构、仪器型号、操作者、实验标识、注释行数 + 注释行、实验模式、
扫描模式、（部分实验模式的谱区数/面扫描尺寸）、实验变量数 + 每个变量的标签与单位、
包含/排除列表长度 + 列表项、手工录入项数 + 内容、未来扩展计数、块数。

包含/排除列表决定**后续块**重复哪些字段（列表项从 1 开始编号）：

- `n > 0`：只重复列出的槽位；
- `n < 0`：除列出的槽位外都重复；
- `n = 0`：所有槽位都重复。

被省略的槽位从首块继承；首块永远包含全部 40 个槽位。

### 数据块

一个块有 40 个可选槽位（年份到附加参数），随后固定为：序数个数、IRREGULAR 的
横坐标上下限、每个对应变量的最小值/最大值、以及数据本体。

- **REGULAR**：横坐标由 `起点 + 步长 × 序号` 重建，数据按变量交错存放；
- **IRREGULAR**：横坐标与各变量值一起交错存放，步长不固定；
- 两种模式都按“块 = 一个谱区”处理。

## 区域拆分

- 每个块输出一条 Signal；`name` 优先取 `species + transition`（如 `C 1s`），
  否则用块标识（如 `survey`）。
- 一个块声明多个对应变量时，每个变量一条 Signal，变量名追加在区域名后
  （如 `C 1s Background`）；REGULAR 与 IRREGULAR 的拆分规则一致。
- 逐块信息（technique、analyser mode、pass energy、dwell time、scans、species、
  transition、source label/energy/strength、work function、target bias、实验变量、
  空间坐标、块注释、附加参数、点数、横坐标起点/步长、是否反排）写入
  `metadata["vamas.region_records"]`。
- `metadata["vamas.region_split"]="one_block_per_region"` 明确“一块 = 一个谱区”。
- 实验模式声明了谱区数时，`vamas.declared_regions` 记录声明值，
  `vamas.declared_regions_match_blocks` 记录它与实际块数是否一致；不一致只报告，
  不丢块、不改写数据。

## 异常块

解析器按状态机逐条消费记录，异常不会被猜成数据：

| 异常 | 处理 |
|---|---|
| 序数值个数 < 1 | `FormatError`（`fewer than one ordinate value`） |
| 序数非有限（`nan`/`inf`） | `FormatError`（`non-finite ordinate value`） |
| REGULAR 序数个数不能被变量数整除 | `FormatError` |
| IRREGULAR 序数个数不能被“变量数 + 横坐标”整除 | `FormatError` |
| 横坐标非单调（含重复值） | 严格递减时反转；否则 `FormatError` |
| 块省略了槽位且前面没有默认值 | `FormatError`（不猜测） |
| 包含列表槽位越界 | `FormatError` |
| 声明谱区数与块数不一致 | 记录 mismatch 标志，继续读取 |

## 提取与映射

- `Dataset.x`：横坐标标签与单位原样取自文件（通常 `binding energy` / `eV`）；
  降序时反排为升序，`metadata["x.reordered"]=True`。
- `Dataset.y`：强度；`metadata["y.label"]` 默认 `intensity`。
- 元数据：`vamas.format_id`、`vamas.institution`、`vamas.instrument_model`、
  `vamas.operator`、`vamas.experiment_id`、`vamas.exp_mode`、`vamas.scan_mode`、
  `vamas.blocks`、`vamas.regions`、`vamas.region_split`、`vamas.region_records`、
  `vamas.header_comments`、`vamas.declared_regions`（存在时）、
  `vamas.declared_regions_match_blocks`（存在时）、`vamas.confidence="reported"`、
  `vamas.synthetic_only=True`。
- 溯源：`format_name="vamas-xps"`。

## 已知缺口

- `MAPPING` 扫描模式明确拒绝（抛 `FormatError`），把二维映射留到后续版本。
- 不支持 `.npl` 变体；只声明 `.vms`。
- CASA 注释块（拟合峰、背景）不解析，只作为块注释保留。
- 只重建第一横坐标；同一块内多横坐标（真正的二维谱）不展开。
- 动能不能换算为结合能，单位原样保留。
- 实验模式只覆盖 XPS 常用集合；未知模式直接拒绝，不做猜测。
- 没有真实 `.vms` 文件；ISO 14976 正文未复制进仓库，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 文件头与块记录的顺序、包含/排除列表语义、40 个槽位 | ISO 14976 记录结构的公开社区描述与独立实现（只取结构事实，未复制标准正文或代码） | 仅事实 | reported |
| REGULAR / IRREGULAR 两种数据排列 | 同上 | 仅事实 | reported |
| 各记录字段名（technique、pass energy、dwell time、species 等） | 同上 | 仅事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/vamas_xps.py` 生成；未提交厂商文件。
