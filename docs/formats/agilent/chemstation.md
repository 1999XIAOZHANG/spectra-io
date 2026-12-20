# Agilent ChemStation `.ch` / `.uv` / `.D`

Format key: `agilent-chemstation` · Plugin: `spectra-io-agilent-chemstation` ·
Status: **experimental (synthetic samples only)**

Agilent ChemStation / OpenLab 把色谱信号、DAD 光谱和整套数据目录存成三种私有
容器：

- `.ch`：一条色谱信号，固定 `0x1800` 字节头；
- `.uv`：DAD 原始光谱，固定 `0x1000` 字节头，每个保留时间一个段；
- `.D/`：目录，顶层包含若干 `.ch` / `.uv` 通道。

一个包、一个插件同时声明 `supports_files=True` 和 `supports_directories=True`。
`.d` **不**写进 `extensions`，目录判定只看内容，避免抢 Bruker TopSpin 或普通
`.d` 文件。

## 字节结构

### 头部字符串

所有字符串字段是「1 字节字符数 + UTF-16LE 码元」，字段之间用零填充，偏移绝对
固定：

```
offset +0 : 0x05                            # 5 个 UTF-16 码元
offset +1 : 68 00 65 00 6C 00 6C 00 6F 00    # "hello"
```

长度字节不在 `1..127` 或负载越过缓冲区时，字段按空串处理（探测器因此不会在
截断头上崩溃）。

### `.ch` 179 / 181

| 偏移 | 类型 | 含义 |
|---|---|---|
| `0x146` | string | 类型号 `179` / `181` |
| `0x15B` | string | `GC DATA FILE` / `LC DATA FILE` |
| `0x35A` | string | notebook |
| `0x758` | string | 父目录 / 用户 |
| `0x957` | string | 日期 |
| `0x9BC` | string | 模块 |
| `0xA0E` | string | 方法 |
| `0xC11` | string | 仪器 |
| `0xE11` | string | 软件版本 |
| `0xEDA` | string | 固件 / 修订 |
| `0x104C` | string | 单位（`pA` / `mAU`） |
| `0x1075` | string | 信号串 |
| `0x116` | u32 BE | 数据点个数 |
| `0x11A` | f32 BE | 首个保留时间（ms） |
| `0x11E` | f32 BE | 末个保留时间（ms） |
| `0x127C` | f64 BE | scaling factor |

数据体是 `count` 个小端 float64：

```
y = raw * scaling
文件总长 = 0x1800 + 8 * count
```

`scaling` 不是有限值时 reader 抛 `FormatError`（探测器看不到该偏移）。

### `.ch` 130 / 30

头长同样 `0x1800`，字段与 179 基本一致：

| 偏移 | 类型 | 含义 |
|---|---|---|
| `0x146` | string | 类型号 `130` / `30` |
| `0x15B` | string | `LC DATA FILE` |
| `0x9BC` / `0x9E5` | string | 模块 / `LC` |
| `0xE11` / `0xEDA` | string | 软件 / 固件 |
| `0x104C` | string | 单位（`mAU`） |
| `0x1075` | string | 信号串 |
| `0x11A` | u32 BE | 首个保留时间（ms） |
| `0x11E` | u32 BE | 末个保留时间（ms） |
| `0x127C` | f64 BE | scaling factor |

数据体是**大端分段 + delta 编码**：

```
重复直到文件末尾：
  byte  label      # 恒为 16
  byte  n          # 本段数值个数
  重复 n 次：
    若前 2 字节 == 0x8000：后 4 字节 int32 BE 作为新的基准值
    否则：                 2 字节 int16 BE delta 累加到基准值
文件以 2 个 0x00 结尾
```

数值总数由数据体推出，不依赖头部（130/30 头里没有点数字段）。基准值跨段保留；
遇到 `0x8000` 时重置。

### `.uv` 131

| 偏移 | 类型 | 含义 |
|---|---|---|
| `0x146` | string | 类型号 `131` |
| `0x15B` | string | `LC DATA FILE` |
| `0x9BC` | string | 模块（如 `DAD1`） |
| `0xA0E` | string | 方法 |
| `0xC15` | string | 单位（`mAU`） |
| `0xC40` | string | 通道串（如 `DAD1I, DAD: Spectrum`） |
| `0xFD7` | string | 样品瓶位置 |
| `0x104` | u32 BE | footer 偏移 |
| `0x116` | u32 BE | x 轴标签数 |
| `0x1000` | — | 第一个段头 |

每个保留时间一个段（22 字节段头）：

```
short label       # 恒为 67
short seg_len     # 本段总字节数（含 22 字节段头与数值）
int   time_ms     # X 轴保留时间原始整数，单位毫秒
short low, high, step   # 波长 × 20
bytes[8] unknown
之后是该段的 delta 编码数值（与 130/30 相同的 0x8000 / int16 规则）
```

数据体是**小端**：段头的 `label` / `seg_len` / `time_ms` / `low` / `high` /
`step` 以及 delta 数值都按 little-endian 解释（`0x8000` 标记的字节序列是
`00 80`）。头部数值字段 `0x104` / `0x116` / `0x127C` 仍是大端。

- 波长 = `low/20.0 … high/20.0`，步长 `step/20.0`；
- 每个段自带网格，各段网格必须一致；不一致直接 `FormatError`，不重采样；
- 没有 footer 时文件以 4 个 `0x00` 结尾；`footer_offset` 非零时必须落在文件内。

### `.uv` 时间单位

段头 `time_ms` 是毫秒计数，转换成分钟用 `raw / 60000`。该比例在样本采集阶段用
同机台 ChemStation CSV 导出核对过：原始 `777320` → `12.955333 min`（CSV 末行
`12.9553333333334`），首段 `120` → `0.002 min`。头部没有声明单位的字段，因此
reader 不是无条件乘比例，而是先做文件内一致性确认：

```
段数 >= 2
且 所有 time_ms >= 0
且 time_ms 严格递增
且 末段 / 60000 <= 1440 min（24 h）
```

四条同时成立才把 `series` 轴换成 `min`，并在 metadata 写
`time_unit="min"` / `time_scale=60000.0` / `time_scale_source="csv_cross_check"`；
否则保留原始整数、`series.unit=None`、`metadata["vendor"]["time_unit_unverified"]=True`。
原始值始终保留在 `metadata["vendor"]["time_raw"]`。


## 版本矩阵

| 类型号 | 容器 | 数据体 | 状态 |
|---|---|---|---|
| `179` | `.ch` | 小端 f64 | 支持 |
| `181` | `.ch` | 小端 f64 | 支持 |
| `130` | `.ch` | 大端分段 delta | 支持 |
| `30` | `.ch` | 大端分段 delta | 支持 |
| `131` | `.uv` | 小端分段 | 支持 |
| `8` / `81` | `.ch` | 未公开 | **明确拒绝**，提示导出 CSV/JCAMP |
| 其它 | `.ch` | — | 拒绝，信息带类型号与支持列表 |

拒绝发生在解析数据体之前，避免把未知布局当已知布局读出错误数值。

## 检测规则

### 文件

```
len(head) >= 0x180
类型号（0x146）∈ {179,181,130,30,131}
且 类型名（0x15B）∈ {GC DATA FILE, LC DATA FILE}
且 至少一个窗口内厂商字段非空：
   .ch  → 0x35A notebook / 0xA0E method / 0xC11 instrument
   .uv  → 0xC40 channel / 0xFD7 vial
```

- 三重命中才认领，宁可漏判，不误判；
- `.ch` 后缀要求类型号不是 `131`，`.uv` 后缀要求类型号是 `131`；
- 扩展名只是同一 detector 的分支条件；内容足够时，改名成 `.bin` 的
  ChemStation 文件仍会被认领；
- 探测器只用固定偏移字段（全部低于 `0x1800`），**不**用 `len(head)` 和 `0x1800` 比较；
  `0x1800+8` / `0x1000+26` 等长度门槛由 reader 用 `Path.stat().st_size` 判断。
  1.5.0 起核心探测窗口是 64 KiB，`0x127C` 的 scaling 已在窗口内，但仍由 reader
  校验（探测器不读它），因此检测行为不变。

### 目录

```
后缀（小写）== ".d"
且 顶层至少一个 *.ch / *.uv
```

- 不依赖 `extensions`，所以普通 `.d` 文件不会被抢；
- 普通 Bruker TopSpin `.d/`（`acqus` + `fid`/`ser`，没有 `.ch`）不会被认领；
- 顶层出现 `acqus` 或 `procpar` 时直接让给 Bruker TopSpin / Varian NMR，
  即使旁边有零散的 `.ch`；NMR 布局优先，不抛 `AmbiguousFormatError`。

## 输出模型

### `.ch`

```python
Signal(
    values=y,  # float64, shape (n,)
    dims=("x",),
    coords={"x": Axis(rt_min, unit="min", label="retention time")},
    role="sample",
)
```

- `y = raw * scaling`；
- 179/181 的轴为 `linspace(first_ms, last_ms, count) / 60000`；
- 130/30 的轴为 `linspace(first_ms, last_ms, total) / 60000`；
- `count == 1`、首末相等或末值小于首值时退化为 index 轴，并在
  `metadata["vendor"]["axis_degraded"]` 与 provenance 标 `time_axis_degraded`。

### `.uv`

```python
Signal(
    values=spectra,  # shape (n_wavelength, n_time)
    dims=("x", "series"),
    coords={
        "x": Axis(wavelength_nm, unit="nm", label="wavelength"),
        "series": Axis(time_min, unit="min", label="retention time"),
    },
    role="sample",
)
```

- 只有一个时间点时仍是 `(n_wavelength, 1)`；
- 时间轴按上节的四条一致性条件换算：成立时 `series.unit="min"`，
  `metadata["vendor"]` 带 `time_raw`（原始毫秒整数）、`time_unit="min"`、
  `time_scale=60000.0`、`time_scale_source="csv_cross_check"`，
  provenance 记 `time_unit_ms`；
- 条件不成立（单段、递减/相等、负值、跨度超过 24 h）时保留原始整数轴，
  `series.unit=None`，`metadata["vendor"]["time_unit_unverified"]=True`，
  provenance 记 `time_unit_unverified`；`time_raw` 仍然保留。

### `.D/`

- 顶层 `*.ch` / `*.uv` 大小写不敏感，按文件名排序；
- 每个文件一条 Signal：`.ch` 一维，`.uv` 二维；
- 主 Signal 是第一条 `.ch`；没有 `.ch` 时取第一条 `.uv`；
- `metadata["vendor"]["channels"]` 记录 `file` / `name` / `units` / `type`；
- 目录级 method / instrument / date / notebook / parent 取自主 Signal 的通道。

## 错误与降级

| 情况 | 行为 |
|---|---|
| 头被截断 | `FormatError("truncated ChemStation …")`，带偏移 |
| 类型号未知 / 8 / 81 | `FormatError`，带类型号与支持列表 |
| 179/181 count 与长度不符 | `FormatError`，带 count、期望长度、实际长度 |
| 0x127C scaling 非有限 | `FormatError`，偏移 `0x127C` |
| 130/30 段 label 异常 | `FormatError`，带偏移 |
| 130/30 缺少 2 字节尾 | `FormatError` |
| `.uv` 段 label 异常 | `FormatError`，带偏移 |
| `.uv` 缺少 4 字节尾 | `FormatError` |
| `.uv` footer 偏移越界 | `FormatError`，偏移 `0x104` |
| `.uv` 波长网格不一致 | `FormatError`，带段号，不重采样 |
| 时间轴不可用 | 不报错；退化并用 metadata 标注 |
| `.uv` 时间比例无法确认 | 不报错；保留原始整数轴，标 `time_unit_unverified` |
| 目录没有 `.ch` / `.uv` | `FormatError` |

## 样本策略

- 合成样本由 `tools/fixtures-gen` 生成。
  - `build_ch_fid_179`：0x1800 头 + 16 个小端 f64，RT 0–15 min；
  - `build_ch_uv_130`：0x1800 头 + 3 个 label-16 段，含 ±32767 边界与绝对值；
  - `build_uv_131`：0x1000 头 + 3 个 label-67 段（190–400 nm，步长 2，段网格
    相同）+ 4 字节尾；段头时间为 `(120, 388720, 777320)` ms，对应
    `(0.002, 6.478667, 12.955333)` min，即采集样本的首/中/末值；
  - `build_chemstation_directory`：两个 `.ch` + 一个 `.uv` + `sample_info.txt`。
- 真实文件不入库，走 `SPECTRA_IO_LOCAL_FIXTURES` + `@pytest.mark.local_fixture`。

## 已知缺口与待核实

1. **`.uv` 的 scaling 不在头部**：公开规格把 `0x127C` 列为 `.uv` 的 scaling，
   但 `.uv` 头只有 `0x1000`，该偏移落在数据体内。本实现不把数据体字节当
   scaling，`metadata["vendor"]["scaling_source"] = "not_in_header"`，数值原样
   使用；拿到真实文件后需确认是否存在独立的缩放字段。
2. **`.uv` 时间单位只在文件内自洽时换算**：比例来自采集样本同机台 CSV 核对
   （`777320 / 60000 = 12.955333 min`，首段 `0.002 min`），但头部没有单位字段，
   且样本未入库。因此 reader 只在「≥2 段、非负、严格递增、跨度 ≤ 24 h」时把
   轴换算成 `min`；否则保持原始整数并标 `time_unit_unverified`。拿到更多真实
   样本后应收紧或替换这条判据。
3. **长度检查在 reader**：探测器只要求 `len(head) >= 0x180`，并用窗口内的
   `0x35A` / `0xA0E` / `0xC11`（`.ch`）或 `0xC40` / `0xFD7`（`.uv`）做厂商
   证据；`0x1800+8`、`0x1000+26` 等门槛由 reader 用 `Path.stat().st_size`
   判断。截断文件会被探测器按头部认领，再由 reader 明确拒绝。
4. **130/30 段是否跨保留时间**：当前按整文件一个时间范围处理，未按段切时间轴。
5. **`acqus` / `procpar` 优先**：目录里出现这些 NMR 标记时，Agilent 目录
   detector 返回 `False`，由 Bruker TopSpin / Varian 认领；这是测试线 A4 的
   修正行为。
6. **空 `.D/`**：只注册本插件时是 `UnknownFormatError`。1.2.0 同时修了 core 的目录
   评分——扩展名不再单独认领目录，因此即使装上 `bruker-topspin`，空的 `.D/`、只含
   `.ms` 的 `.D/` 也保持 `UnknownFormatError`（见 `packages/core/tests/test_directory.py`
   的参数化用例，覆盖 `.d` / `.D` / `.raw` / `.lcd`）。
7. **`.ms` / MassHunter**：不在本插件范围，`.D/` 里只有 `.ms` 时不认领。
8. **`.dx`（OpenLab CDS 2.x ZIP）**：未处理，作为将来的独立 rejection。
9. **真实样本**：未入库，`experimental=True` 保留；一次采集样本只用于核对
   `.uv` 时间比例，字节不入库。

## 验证范围

合成样本逐字节覆盖 179、130、131、`.D/`；检测冲突矩阵、数值、确定性、CSV 往返、
四类损坏输入均有测试。`.uv` 另覆盖 3 段样本、波长轴精确值、第三段网格不一致、
时间比例确认（`0.002` / `6.478667` / `12.955333` min）与四种回退场景。真实
`.ch` / `.uv` 文件尚未入库验证；确认后可按 key 逐个把 `experimental` 置 `False`。
