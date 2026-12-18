# Digital Surf MountainsMap SUR / PRO

Format key: `digitalsurf` · Plugin: `spectra-io-digitalsurf` · Status: **implemented (read)**

`.sur` 与 `.pro` 是 Digital Surf MountainsMap 的对象容器。一个文件可以顺序存放
多个数据对象；本插件读取其中的光谱、高光谱图、轮廓和表面对象。

## 检测

- magic 为文件前 12 字节：`DIGITAL SURF`（未压缩）或 `DSCOMPRESSED`（zlib 流）。
- 扩展名：`.sur`、`.pro`。
- priority：`PRIORITY_FORMAT_MAGIC`。

## 对象头（固定 512 字节，小端）

| 偏移 | 类型 | 字段 |
|---|---|---|
| 0x000 | char[12] | 签名 `DIGITAL SURF` / `DSCOMPRESSED` |
| 0x00C | i16 | 格式（0 = PC） |
| 0x00E | u16 | 对象数 |
| 0x010 | i16 | 版本 |
| 0x012 | i16 | 对象类型 |
| 0x014 | char[30] | 对象名 |
| 0x032 | char[30] | 操作员 |
| 0x050 | i16 | 通道数（P size） |
| 0x05A | f32 | 量规分辨率 |
| 0x05E | u32 | W 尺寸（高光谱波段数） |
| 0x062 | i16 | 每点位数（16 或 32） |
| 0x064 | i32 | Z 最小值 |
| 0x068 | i32 | Z 最大值 |
| 0x06C | i32 | X 点数 |
| 0x070 | i32 | Y 行数 |
| 0x074 | i32 | 总点数 |
| 0x078 | f32 | X 步长 |
| 0x07C | f32 | Y 步长 |
| 0x080 | f32 | Z 步长 |
| 0x084 | char[16]×9 | X/Y/Z 轴名、步长单位、长度单位 |
| 0x114 | f32×3 | X/Y/Z 单位比例 |
| 0x120 | i16×3 | imprint / inverted / levelled |
| 0x126 | 12 B | 保留 |
| 0x132 | i16×7 | 秒/分/时/日/月/年/星期 |
| 0x148 | f32 | 测量时长 |
| 0x14C | u32 | 压缩数据大小 |
| 0x150 | 6 B | 保留 |
| 0x156 | i16 | 注释长度 |
| 0x158 | i16 | 私有区长度 |
| 0x15A | 128 B | client zone |
| 0x1DA | f32 | X 偏移 |
| 0x1DE | f32 | Y 偏移 |
| 0x1E2 | f32 | Z 偏移 |
| 0x1E6 | f32 | T 步长 |
| 0x1EA | f32 | T 偏移 |
| 0x1EE | char[13] | T 轴名 |
| 0x1FB | char[13] | T 步长单位 |

固定头之后依次是 `comment`（latin-1）、`private_zone` 和点数据。

## 点数据

- 未压缩：`total_points × max(w_size, 1)` 个有符号 16 位或 32 位整数。
- `DSCOMPRESSED`：先是一个 u32 流数，随后每流一对 `(raw_len, zip_len)`，
  再是 zlib 流。各流解压后按顺序拼接。
- 物理值：`(raw - z_min) * (z_spacing / z_unit_ratio) + z_offset`。
- `special_points == 1` 时，`raw == z_min - 2` 表示未测量点，写成 NaN。

## 读取映射

| 对象类型 | 结果 |
|---|---|
| `_SPECTRUM` (20) | 单谱为 1D；多行时为 `(x, series)`，x 为光谱轴 |
| `_HYPCARD` (21) | `(wavelength, x, y)` 三维光谱立方 |
| `_SURFACE` (2) / `_INTENSITYIMAGE` (10) | `(x, y)` 空间图；provenance 标注非光谱 |
| `_PROFILE` (1) | 1D 轮廓 |
| `_PROFILESERIE` (4) | `(x, series)` |

- 轴由 `offset + arange(size) * spacing` 生成；递减时翻转轴和对应数据。
- 波长轴来自 T 轴（`t_spacing` / `t_offset` / `t_axis_name` / `t_step_unit`）。
- 其它对象类型（力曲线、RGB、多层等）直接抛 `FormatError`，不做猜测。

## 已知缺口

- 只读，不写。
- 未验证真实 MountainsMap 导出；测试全部基于合成样本。
- 多对象文件的轴元数据只取第一个对象；多通道（`p_size > 1`）的通道语义未解释。
- 注释只按 `$_Section` / `$Key=Value` 解析，自由文本不保留。
- 未实现 RGB、多层、力曲线、`_SERIESOFRGBIMAGES` 等对象。
- 单位不做换算（例如 mm → nm），保留文件中的原始单位。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 12 字节签名、512 字节对象头字段顺序、点缩放公式、压缩流目录 | MountainsMap SDK 布局的公开描述，并与 RosettaSciIO 文档/实现逐字段核对 | GPL-3.0 仅作格式事实参考 | 结构 verified（合成样本），真实文件 reported |
| `$_` 注释格式 | RosettaSciIO `parse_metadata` 文档 | GPL-3.0 仅作格式事实参考 | reported |

实现为独立编写的解析器，未复制 RosettaSciIO 或任何 GPL/AGPL 代码；未提交厂商样本。
测试样本由 `tools/fixtures-gen/src/fixtures_gen/digitalsurf.py` 生成。
