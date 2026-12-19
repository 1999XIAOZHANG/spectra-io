# Avantes 二进制（legacy 与 AvaSoft 8）

## 状态

- 插件：`spectra-io-avantes-binary`
- 格式键：`avantes-binary`
- 扩展名：`.trm`、`.abs`、`.roh`、`.drk`、`.ref`；AvaSoft 8 的 `.raw8`、`.irr8`、`.rwd8`、`.abs8`、`.trm8`、`.rfl8`、`.rir8`、`.rmn8`、`.rmd8`
- 读：AvaSoft 6/7 legacy 记录与 AvaSoft 8 容器
- 写：不支持
- 验证：合成样本；真实 Avantes 文件尚未交叉验证

## 检测

- AvaSoft 8：前 5 字节为 `AVS82` 或 `AVS84`，写入 `magic`。
- Legacy：没有字符串签名，用 detector 校验无符号头（`version_id` 为 70、像素区间与波长多项式系数合理），并要求扩展名属于 legacy 集合。
- OLE2 / ZIP 等容器魔数没有写进 `magic`；本格式不依赖任何容器。

## Legacy 布局（AvaSoft 6/7）

- 前 400 字节是小端 `float32` 头，数据从偏移 400 开始。
- 头字段（float32 字节偏移）：
  - `0`：`version_id`，观测值恒为 70；
  - `296`：波长多项式系数 `a0..a4`（5 个 float32）；
  - `316`/`320`：`first_pixel`/`last_pixel`，点数 = `last - first + 1`；
  - `324`：measure mode 字，原样记入 `avantes.measure_mode_word`，不据此改判传输模式；
  - 积分时间、探测器温度、平均次数的偏移未验证，见下节。
- 轴：`a0 + a1·p + a2·p² + a3·p³ + a4·p⁴`，`p` 为像素序号。

### Legacy 载荷变体

| 扩展名 | 载荷布局 | 暴露的 Signal |
|---|---|---|
| `.trm` / `.abs` | 每像素 3 个交错 `float32`：scope、white、dark | 主信号 + `scope` + `white_reference` + `dark_reference` |
| `.trm` / `.abs` | 每像素 1 个 `float32`（已处理的数值，单通道变体） | 主信号 |
| `.roh` / `.drk` / `.ref` | 一条通道向量，其后可跟采集值 | 主信号 |

- 3 通道与 1 通道按载荷长度判定：`>= 3 × 点数` 走三通道，`== 点数` 走单通道；
  介于两者之间视为布局不明，直接 `FormatError`，不猜。
- 单通道变体写 `avantes.channel_layout = "single-channel"` 与
  `avantes.missing_channels = ["white_reference", "dark_reference"]`。
- 处理信号公式：`(scope - dark) / (white - dark)`，透过率/反射率乘 100，吸光度取 `-log10`；
  分母为 0 时该点写 NaN。


## AvaSoft 8 布局

- 偏移 0：5 字节 magic（`AVS82`/`AVS84`）；偏移 5：`u8` 子文件数。
- 每个子文件从当前偏移开始（首个子文件从偏移 6 开始）：
  - `0`：`u32` 子文件长度；
  - `5`：`u8` 测量模式（0=raw、1=absorbance、2=transmittance、3=reflectance、4=irradiance）；
  - `83`/`85`：`u16` 起始/结束像素，点数 = `stop - start + 1`；
  - `322`：`float32` 载荷，依次为 `xcoord`、scope、dark、reference；
  - 下一个子文件位于 `起点 + 长度 + 10`。
- 载荷向量数由声明的子文件长度界定：`(长度 + 10 - 322) / (点数 × 4)`，
  上限 4。`AVS82` 子文件可能只有 `xcoord` + `scope`（2 条）或再加 `dark`（3 条）：
  - 至少需要 2 条（`xcoord`、`scope`），否则 `FormatError`；
  - 处理模式（absorbance/transmittance/reflectance）必须 4 条，缺一条即 `FormatError`，
    不伪造白参考或暗参考；
  - 缺少的通道写进 `avantes.missing_payload_vectors`，实际条数写进
    `avantes.payload_vectors`；原 `xcoord` 之外的通道按存在情况暴露。
- 处理模式的第四段是白参考；irradiance 模式下它是逐像素辐照度校准向量，按
  `irradiance_calibration` 暴露，且不做校准计算。
- 多子文件：主信号按 `(点数, 子文件)` 堆叠，`series` 轴为子文件序号；子文件点数不一致时截断到最短并记 `avantes.truncated_to_points`。

## 未验证字段（显式 unknown）

Legacy 头与 AvaSoft 8 子文件头都包含积分时间、探测器温度、平均次数等字段，但偏移
未验证。读取器不会猜值：这些键显式写 `None`，原因写在
`avantes.unresolved_fields`：

| 容器 | 显式 unknown 的键 |
|---|---|
| legacy | `avantes.integration_time`、`avantes.detector_temperature`、`avantes.average_count` |
| AvaSoft 8 | 同上，另加 `avantes.spc_date`、`avantes.comment` |

因此“缺失”永远不会被误读成“测量到的 0”。


## 角色映射

| 文件内容 | Dataset Signal |
|---|---|
| 处理后的透过率/吸光度/反射率/辐照度 | `role="sample"`，主信号 |
| 原始 scope 通道 | `role="sample"`；raw 子文件里主信号就是它，不重复暴露 |
| 白参考 | `role="reference"`，`name="white_reference"` |
| 暗参考 | `role="background"`，`name="dark_reference"` |
| irradiance 校准向量 | `role="reference"`，`name="irradiance_calibration"` |

## 已知缺口

- Legacy 积分时间、探测器温度、平均次数与 AvaSoft 8 的子文件注释、SPC 打包日期
  偏移未验证：显式写 `None` + `avantes.unresolved_fields`，未解码。
- Legacy 的 `.abs`、`.roh`、`.ref` 没有真实样本，只有合成样本。
- `IRR8` 不做辐照度校准计算，只暴露校准向量。
- `AVS82` 少通道子文件只用合成样本覆盖；真实 `AVS82` 文件尚未交叉验证。
- 真实 Avantes 文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| Legacy 400 字节 `float32` 头、`version_id`=70、系数 296、像素 316/320、数据 400、三通道交错 | lightr 的布局说明与 nirs4all-formats `docs/formats/avantes.md`（仅读事实） | GPL / AGPL，仅读事实 | reported |
| AvaSoft 8 `AVS82`/`AVS84`、子文件长度与 `+10` 前进、模式字节、像素 83/85、载荷 322 | nirs4all-formats `docs/formats/avantes.md` 与 avantes_binary 读取器的结构事实（仅读事实，未复制代码） | AGPL，仅读事实 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/avantes_binary.py` 生成；未提交厂商样本。
