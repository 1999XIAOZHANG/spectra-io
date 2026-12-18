# Hamamatsu HPD-TA / HiPic ITEX `.img`

Format key: `hamamatsu-img` · Plugin: `spectra-io-hamamatsu-img` · Status: **implemented (read)**

Hamamatsu 条纹相机软件 HPD-TA / HiPic 保存的 `.img` 是 ITEX 图像：二维时间分辨
数据，不是点采样 NIR 光谱。本插件把它表示为 `x`（波长或像素）与 `y`（时间或
探测器位置）两维信号。

## 检测

- 固定头前 2 字节为 `IM`。
- 64 字节头之后的注释块包含 `[Application]` 或 `HPD-TA`。
- 扩展名：`.img`。
- priority：`PRIORITY_VENDOR_DETECTOR`。

## 固定头（64 字节，小端）

| 偏移 | 类型 | 字段 |
|---|---|---|
| 0 | char[2] | `IM` |
| 2 | u16 | 注释字节数 |
| 4 | i16 | 图像宽度（像素） |
| 6 | i16 | 图像高度（行） |
| 8 | i16 | X 偏移 |
| 10 | i16 | Y 偏移 |
| 12 | i16 | 文件类型：0=8 位，1=压缩，2=16 位，3=32 位 |
| 14 | i32 | 每通道图像数 |
| 18 | i16 | 附加通道数 |
| 20 | i16 | 通道号 |
| 22 | f64 | 时间戳 |
| 30 | char[4] | marker |
| 34 | char[30] | additional info |

之后是注释块（UTF-8），再之后是 `width * height` 个无符号整数。

## 注释与标定

注释是 INI 风格：

```
[Application]
Date=02/01/2024,Time=12:34:56.789
[Scaling]
ScalingXType=2,ScalingXUnit=nm,ScalingXScalingFile="#0012,32"
```

- `ScalingXType` / `ScalingYType`：1 = 像素索引，2 = 标定表。
- 标定表引用格式为 `#<文件字节偏移>,<float32 个数>`；表中是 little-endian
  float32。真实文件可能给逗号值加引号，解析器会保留引号内的逗号。
- 单位 `us` 归一化为 `µs`，其余保留原样。

## 读取映射

- 载荷 reshape 为 `(height, width)`，再转置为 `(width, height)`。
- `x` = 波长（或 `px`）；`y` = 时间（或垂直 CCD 位置）。
- 波长轴递减时翻转轴和数据，保证 `Axis.is_increasing()`。
- `metadata["hamamatsu.comment"]` 保存全部注释段；
  `metadata["acq.instrument.model"]` 来自 `[Streak camera] DeviceName`。

## 已知缺口

- 未验证真实 HPD-TA 导出；测试全部基于合成样本。
- `file_type == 1` 的压缩变体直接拒绝。
- 只读第一幅图像：`images_in_channel` 与 `additional_channels` 只记录，不展开。
- 注释解析假定 `[Section]` + `key=value,key=value`；更早版本的纯逗号列表按无段处理，
  此时轴回退为像素索引。
- 未做背景、灵敏度、曲率、jitter 校正，只读原始像素。
- 不写 `.img`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| ITEX 64 字节头字段顺序、文件类型编码、`#offset,count` 标定表 | Hamamatsu HPD-TA 公开手册描述，并与 RosettaSciIO 文档/实现核对 | GPL-3.0 仅作格式事实参考 | 结构 verified（合成样本），真实文件 reported |
| 注释段与缩放键名 | RosettaSciIO Hamamatsu 文档 | GPL-3.0 仅作格式事实参考 | reported |

实现为独立编写的解析器，未复制 RosettaSciIO 或任何 GPL/AGPL 代码；未提交厂商样本。
测试样本由 `tools/fixtures-gen/src/fixtures_gen/hamamatsu_img.py` 生成。
