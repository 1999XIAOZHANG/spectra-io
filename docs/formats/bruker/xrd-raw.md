# Bruker AXS RAW（`.raw`，v4 单轴 θ–2θ）

## 状态

- 插件：`spectra-io-bruker-xrd-raw`
- 格式键：`bruker-xrd-raw`
- 扩展名：`.raw`
- 读：Bruker AXS / Siemens DIFFRAC `.raw` 的 **v4（`RAW4.00`）单轴 θ–2θ** 扫描
- 写：不支持
- 验证：仅合成样本；真实 `.raw` 尚未对拍，插件标记 `experimental=True`

## 版本矩阵

| 版本 | 魔数（偏移 0） | 本插件行为 | 说明 |
|---|---|---|---|
| v1 | `RAW ` | `FormatError` 明确拒绝 | 没有任何公开布局描述，读它就是猜强度 |
| v2 | `RAW2` | `FormatError` 明确拒绝 | 单范围/多范围布局与 v4 不同；本版不读 |
| v3 | `RAW1.01` | `FormatError` 明确拒绝 | 头部是定长记录链，不是 v4 的段链 |
| v4 | `RAW4.00` | **读** | 只承诺单轴 θ–2θ |

魔数都在偏移 0，长度优先匹配（`RAW1.01` 不会被当成 4 字节前缀）。v1–v3 也写进
`magic=`，所以 `detect()` 能把它们认出来并交给 reader 给出「版本几、为什么拒绝、
怎么导出」的消息，而不是变成 `UnknownFormatError`。

`.raw` 扩展名只给 100 分，是弱证据：将来任何带魔数/内容探测器的 Thermo/Waters
`.raw` 插件都会以 1000/5000 分压过本插件。本插件不靠「后缀是 `.raw`」抢文件。

## v4 布局

前 61 字节是定长前导；之后是 `(uint32 type, uint32 length)` 段链。**不能**假设
「某个固定偏移之后全是数据」：两个公开实现给出的绝对偏移就不一致，因为段链长度
随文件里的键值/注释变化。

```
0x0000  8   magic "RAW4.00\0"
0x0008  4   uint32（未使用）
0x000C  8   日期 "YYYYMMDD"
0x0014  8   时间 "HHMMSS"
0x001C 33   填充，到 0x003D（61）
0x003D ...  段链：(uint32 type, uint32 length)，length 含 8 字节头
```

段类型：

| type | 含义 | 载荷 |
|---|---|---|
| 10 | 键值 | +12 `char[24]` 键，+36 起为值 |
| 30 | X 光管 | +72 五个 float64（Kα 均值、Kα1、Kα2、Kβ、Kα2/Kα1 比），+116 `char[4]` 阳极符号 |
| 50 | 驱动轴记录（只出现在 range 头里） | +8 uint32 标志，+12 `char[24]` 名称，+56 float64 位置 |
| 0 / 160 | **不是段**，是 range 标记 | 后面紧跟一个测量 range |

### Range 头（偏移相对 range 标记）

| 相对偏移 | 类型 | 字段 |
|---|---|---|
| +32 | `char[24]` | 扫描类型（如 `Locked Coupled`） |
| +72 | float64 | 起始 2θ |
| +80 | float64 | 步长 |
| +88 | uint32 | 点数 |
| +92 | float32 | 每步时间（**毫秒**） |
| +100 | float32 ×2 | 管压 kV、管流 mA |
| +112 | float64 | 该 range 使用的波长 |
| +136 | uint32 | `datumSize`：**每条记录**的字节数 |
| +140 | uint32 | range 头里 drive 记录链的总字节数 |
| +160 | — | drive 记录链起点 |

数据紧跟在 drive 链之后：`dataAt = marker + 160 + hdrSize`，共 `nPoints` 条记录，
每条 `datumSize` 字节。**每条记录的前 4 字节是 float32 强度**，其余字节按
`datumSize` 跳过（真实文件里是 4 字节未知字段，v4 没有任何强度单位声明）。
用 8 字节固定步长或用 `nPoints` 个连续 float32 都会在 `datumSize == 4` 的文件上读错。

### 扫描轴判定

range 头里的 drive 记录给出每个可能的轴及其位置。被扫描的轴取「标志非零且位置等于
range 起始角」的那一条；只有一条同时满足时采用：

- 名称是 `2Theta`/`TwoTheta` → 认定为 2θ；
- 名称是 `Theta`、`Chi`、`Phi`、`Psi`、`Z`、`BeamTranslation` 等 → 明确拒绝
  （摇摆曲线、极图、应力、样品高度扫描都不是 θ–2θ 粉末谱）；
- 没有唯一候选时回退到扫描类型字符串；`Locked Coupled`、`Unlocked Coupled`、
  `Detector Scan` 等 → 2θ；`Rocking Curve`、`Chi Scan`、`Phi Scan`、
  `Reciprocal-Space Scan` 等 → 明确拒绝；
- 扫描类型也不认识时按 2θ 读取，并在 metadata 标记 `bruker.axis_assumed=True`
  （这是读取器的无知，不是文件的错误）。

## 阳极与波长

阳极符号优先取 type 30 段的 +116 字段。若文件没有 type 30 段，读取器回退到参考布局
记录的固定偏移 **`0x01A8`**，且只在该 4 字节能在波长表里查到时才接受。合成样本刻意
让 type 30 段从 `0x0134` 开始，使阳极正好落在 `0x01A8`，覆盖这条事实。

波长表（Å，International Tables for Crystallography, Volume C）：Cu、Mo、Co、Fe、
Cr、Ag 的 Kα1/Kα2/Kβ、Kα 加权均值与 Kα2/Kα1 强度比。查表结果写进
`metadata["bruker.wavelengths_angstrom"]`；文件自身 type 30 段的五个数写进
`metadata["bruker.tube_wavelengths_angstrom"]`。

## 数据映射

- `Dataset.x`：2θ，`label="2Theta"`、`unit="deg"`；由 range 头的起点与步长重建。
- `Dataset.y`：强度，`metadata["y.unit"]="counts"`（v4 文件并未声明单位，按计数约定）。
- 步长为负时反排为升序，并记 `metadata["x.reversed"]=True`。
- 一个 range → 一条 Signal；多个 range → 多条 Signal（`name="range 1"`…），主
  Signal 为第 1 条。任何一条是已知非 2θ 扫描都会整体拒绝，避免半读。
- 元数据：`bruker.raw_version`、`bruker.anode`、`bruker.scan_type`、
  `bruker.scan_axis`、`bruker.start_angle`、`bruker.step_size`、`bruker.end_angle`、
  `bruker.step_count`、`bruker.step_time_s`、`bruker.date`、`bruker.time`、
  `bruker.keys`（`USER`/`SITE`/`SAMPLEID`/`COMMENT`/`CREATOR`）、
  `bruker.ranges`（逐 range 的记录，含 `datum_size`、`axis_assumed`、kV/mA、波长）。
- 溯源：`format_name="bruker-xrd-raw"`，`spec_revision="RAW4.00"`，
  `producer` 取 `CREATOR`，否则 `USER`。

## 拒绝路径

| 情况 | 结果 |
|---|---|
| 魔数是 `RAW ` / `RAW2` / `RAW1.01` | `FormatError`，消息点名版本并建议从 DIFFRAC 导出 RAW4.00 |
| 文件短于 61 字节 | `FormatError`，说明截断 |
| 段链越界、range 头越界、数据块越界 | `FormatError`，指出偏移与需要的字节数 |
| 没有 range | `FormatError`：可能是设置文件而不是扫描 |
| 非有限强度 / 非有限起止角 / 步长为 0 | `FormatError` |
| 已知非 2θ 的 drive 或扫描类型 | `FormatError`，说明那是哪种扫描 |
| 完全不是 Bruker RAW（无魔数） | `FormatError`：`not a Bruker RAW file` |

## 已知缺口

- 只读 v4；v2/v3 不做。v2 多范围明确拒绝。
- 只读单轴 θ–2θ；织构、极图、倒空间图、应力、样品高度扫描都拒绝。
- 不读 v4 记录里强度之后的 4 字节字段：公开资料只确认它存在，未确认是 esd，因此
  不当 esd 暴露，只保留 `datum_size`。
- 不校验 `stepTime` 以外的采集条件；不做峰识别、定量或 Rietveld。
- 真实文件未对拍，置信度 `reported`；真实样本只走 `SPECTRA_IO_LOCAL_FIXTURES`。

## 来源与许可

| 事实 | 来源 | 版本 | 许可 | 置信度 |
|---|---|---|---|---|
| 魔数 `RAW4.00` / `RAW1.01` / `RAW2` / v1 无公开描述 | `rietx` 的 Bruker RAW 事实表 | 1.14.0 | MIT | 已核实 |
| v4 前导 61 字节、段链 `(uint32 type, uint32 length)`、0/160 为 range 标记 | 同上 | 1.14.0 | MIT | 已核实 |
| range 头字段（扫描类型、start/step、点数、stepTime ms、datumSize、hdrSize、drive 链） | 同上 | 1.14.0 | MIT | 已核实 |
| 每条记录前 4 字节为 float32 强度，其余按 datumSize 跳过 | 同上 | 1.14.0 | MIT | 已核实 |
| 阳极符号、Kα1/Kα2/Kβ 波长查表、单轴 θ–2θ 范围 | `fairmat-readers-xrd` 的 Bruker RAW 读取器与 README | 0.2.0 | Apache-2.0 | 已核实 |
| 阳极在参考布局的绝对偏移 `0x01A8` | 同上 | 0.2.0 | Apache-2.0 | 已核实 |
| 波长数值 | International Tables for Crystallography, Volume C（公开物理常量） | — | 仅事实 | 已核实 |

两份参考实现**都没有被复制**：只取字节偏移、枚举与物理常量；变量名、函数结构和注释
都是本项目自己的。`rietx` 的许可为 MIT（PyPI `license_expression: MIT`，仓库
`yue-here/rietx`），`fairmat-readers-xrd` 为 Apache-2.0
（`FAIRmat-NFDI/readers-xrd`），均在 A 轨道（可直接借鉴、保留 attribution）。

合成样本由 `tools/fixtures-gen/src/fixtures_gen/bruker_xrd_raw.py` 生成；未提交厂商文件。
