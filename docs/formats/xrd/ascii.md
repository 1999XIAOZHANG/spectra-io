# XRD ASCII 导出（`.xy` / `.xye` / `.ras` / `.uxd`）

## 状态

- 插件：`spectra-io-xrd-ascii`
- 格式键：`xrd-ascii`
- 扩展名：`.xy`、`.xye`、`.ras`、`.uxd`
- 读：纯文本角度/强度表（Rigaku RAS、Bruker DIFFRAC UXD、通用两列/三列导出）
- 写：不支持
- 验证：仅合成样本；真实厂商文件尚未交叉验证，插件标记 `experimental=True`

## 变体

| 变体 | 状态 | 说明 |
|---|---|---|
| `.xy` 带表头 | 已实现 | 表头出现 `2Theta`/`2-theta`/`2θ`/`theta`/`angle`/`d-spacing` 即认领 |
| `.xy` 无表头纯列 | 已实现 | 通过结构探测后认领，见下一节 |
| `.xye` 三列 | 已实现 | 第三列为估计标准偏差，输出为第二条 Signal（`role="unknown"`，`name="esd"`） |
| `.ras` 多数据块 | 已实现 | 每个 `*RAS_DATA_START*` 数据块一条 Signal（`scan 1`、`scan 2`…） |
| `.uxd` `_` 头记录 | 已实现 | 识别 `_2Theta`/`_2Theta/Theta`/`_Theta`/`_Counts` 等键，其余头记录原样进 metadata |

## 内容探测（不抢通用表格）

插件**只**声明上述四个后缀，`detect` 还要求内容同时成立：

1. 后缀必须属于 `.xy/.xye/.ras/.uxd`，因此 `.csv`、`.txt`、`.tsv` 永远不会被本插件认领；
2. `.ras` 必须出现 `*RAS_HEADER_START*` 或 `*RAS_DATA_START*`；
3. `.uxd` 前 60 行必须出现 `[FileHeader]` 或以 `_` 开头且命中已知列键的记录；
4. `.xy/.xye` 有表头时，表头必须出现 XRD 轴标记；无表头时必须通过结构探测：
   - 至少 20 行、每行 2 或 3 个纯数值列；
   - 第一列严格递增；
   - 首值 ≥ 0、末值 ≤ 180（度），跨度 ≥ 1 度；
   - 强度列非负。

这样 400–700 nm 的 UV-Vis 两列导出不会命中，通用 CSV / `spectral-io-spectral-table`
也不会被抢走；包内测试与 `Registry` 组合用例覆盖了这两条反例。

## 提取与映射

- `Dataset.x`：角度轴；带 `2theta` 的表头或结构探测命中时为 `2Theta`，单位 `deg`；
  `d-spacing` 表头为 `d-spacing`，单位 `angstrom`。
- `Dataset.y`：第一条 Signal 为强度列。
- 轴降序时整体反排，`metadata["x.reordered"] = True` 由文档与测试约定，不额外写回。
- 元数据：`x.label`、`x.unit`、`y.label`、`xrd.variant`、`xrd.blocks`、`xrd.signals`、
  `xrd.esd`、`xrd.header`、`xrd.scan_axis`/`xrd.scan_start`/`xrd.scan_step`（RAS）、
  `xrd.confidence="reported"`、`xrd.synthetic_only=True`。
- 溯源：`format_name="xrd-ascii"`，producer 按后缀区分 Rigaku / Bruker AXS / 通用导出。

## 已知缺口

- 没有真实 `.xy/.xye/.ras/.uxd` 文件；全部结论来自公开格式描述与合成样本。
- UXD 只识别少量列键，其余头记录按文本保留，不解释语义。
- RAS 头关键字只提取 `MEAS_SCAN_AXIS_X`/`MEAS_SCAN_START`/`MEAS_SCAN_STEP`，
  其余原样存表；不支持 `.rasx` 二进制容器。
- 三列 `.xye` 只把第三列原样输出为第二条 Signal，不做权重计算。
- 不做峰识别、背景拟合或 Rietveld 结构精修；XRD 结构精修明确不在范围。
- `d-spacing` 轴只改标签与单位，不做 2θ ↔ d 的换算。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `.xy`/`.xye` 两列/三列角度-强度文本布局 | 公开格式描述与多个开源读取器的行为（只取结构事实） | 仅事实，无代码复制 | reported |
| Rigaku RAS 的 `*...*` 关键字、`*RAS_DATA_START*` 数据块 | Rigaku 导出文件的社区描述 | 仅事实 | reported |
| Bruker DIFFRAC UXD 的 `_` 头记录与裸两列数据 | DIFFRAC 文本导出的社区描述 | 仅事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/xrd_ascii.py` 生成；未提交厂商文件。
