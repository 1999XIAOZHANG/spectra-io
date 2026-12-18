# Princeton Instruments TriVista `.tvf`

## 状态

- 插件：`spectra-io-trivista-tvf`
- 格式键：`trivista-tvf`
- 扩展名：`.tvf`
- 读：VistaControl 的 XML 测量文件，单谱、多帧（时间序列）与降序轴
- 写：不支持
- 验证：合成样本；真实 TriVista 文件尚未交叉验证

## 布局

- 文件是 UTF-8 XML，根元素 `XmlMain`。
- `XmlMain/Documents/Document` 存放一次测量：
  - `Data` 下每个帧元素带 `TimeStamp` 属性，正文是以 `;` 分隔的 ASCII 数值；
  - `xDim` 下第一个带 `ValueArray` 属性的元素给出采样轴，格式为
    `点数|v1|v2|...`，`Unit` 属性给出轴单位（如 `Nanometer`）；
  - `InfoSerialized` 是一段转义后的 XML 字符串，根为 `Info`，其
    `Groups/Group` 按 `Name` 分组（`Detector`、`Calibration`、`Experiment`），
    组内 `Items/Item` 用 `Name`/`Value` 描述参数。
- 多帧按列堆叠为 `(n_points, n_frames)`，帧号写入 `series` 坐标。
- 轴降序时按升序重排并同步重排数据，`metadata["x.reordered"] = True`。

## 元数据映射

| 文件字段 | metadata 键 |
|---|---|
| `xDim/...@Unit` | `x.unit`（`Nanometer` → `nm`，波数/拉曼位移 → `cm-1`） |
| `Document@Label` / `@DataLabel` / `@RecordTime` | `tvf.label` / `tvf.data_label` / `tvf.record_time` |
| `Detector/No_of_Frames` | `tvf.frames` |
| `Detector/No_of_Accumulations` | `tvf.accumulations` |
| `Detector/Detector_Temperature` | `tvf.temperature_c` |
| `Detector/Exposure_Time_(ms)` | `tvf.exposure_ms` |
| `Calibration/Laser_Wavelength` | `tvf.laser_wavelength_nm` |
| `Calibration/Central_Wavelength` | `tvf.central_wavelength_nm` |
| `Experiment/Overlap (%)` | `tvf.glued`、`tvf.overlap_percent` |
| `InfoSerialized` 全部分组 | `tvf.info` |

## 已知缺口

- 二进制 `.tvb` 不在范围。
- `Childs`（Step & Glue 的子数据集）只记录在原始 XML 里，不展开为额外信号；只读第一个 `Document`。
- `Hardware` 树（探测器、光栅、物镜全量参数）不映射到 metadata。
- 面扫描/线扫描的 `X-Axis`/`Y-Axis` 导航维未重建，多帧一律当时间序列。
- 轴单位只覆盖常用拼写；其他单位原样保留。
- 真实文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `XmlMain`/`Documents`/`Document`/`Data` 帧/`xDim` `ValueArray`/`InfoSerialized` 结构 | RosettaSciIO 文档与 TriVista 读取器实现（仅读格式事实，未复制代码） | GPL-3.0（本项目不引入其代码） | reported |
| `Document` 属性与 `Detector`/`Calibration`/`Experiment` 字段名 | 同上 | GPL-3.0（仅字段事实） | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/trivista_tvf.py` 生成；未提交厂商样本。
