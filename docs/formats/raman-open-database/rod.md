# Raman Open Database (ROD)

## 状态

- 插件：`spectra-io-raman-open-database`
- 格式键：`raman-open-database`
- 扩展名：`.rod`（主）、`.txt`
- 读：ROD 公开的 CIF 2.0 文本，取其中的拉曼谱与测量元数据
- 写：不支持
- 验证：合成样本；公开条目结构对照（未提交真实样本）

## 布局

- 第一行是 CIF 版本头 `#\#CIF_2.0`，随后是 `#` 注释；嗅探只要求 `#\#CIF`
  前缀，因此同语法的 1.1 文件也能识别。
- 一个或多个 `data_<code>` 数据块，块内是 `_tag value` 对、分号 `;` 包裹的多行文本
  以及 `loop_` 表。
- 拉曼谱在 `loop_` 里，两列分别是 `_raman_spectrum.raman_shift` 与
  `_raman_spectrum.intensity`；两列顺序任意。
- 读取器只实现 CIF 的这一个小节：引号值、分号文本块、注释、`loop_` 列对齐，
  其余（对称操作、晶胞、参考文献）只作原始文本忽略。

## 元数据映射

| CIF 标签 | metadata 键 |
|---|---|
| `_rod_database.code` | `rod.code` |
| 数据块名 | `rod.block` |
| `_chemical_name_mineral` / `_chemical_name_systematic` | `sample.mineral` / `sample.name` |
| `_chemical_formula_sum` / `_chemical_formula_structural` | `sample.formula` / `sample.formula_structural` |
| `_raman_determination_method` | `rod.determination_method` |
| `_raman_measurement_device.company` / `.model` | `rod.device.company` / `rod.device.model` |
| `_raman_measurement_device.excitation_laser_type` / `_wavelength` | `rod.laser.type` / `rod.laser_wavelength_nm` |
| `_raman_measurement_device.diffraction_grating` / `.resolution` | `rod.device.grating` / `rod.device.resolution` |
| `_raman_measurement.range_min` / `.range_max` | `rod.range_min` / `rod.range_max` |
| `_raman_measurement.integration_time` | `rod.integration_time_s` |
| `_raman_measurement.temperature` / `.pressure` | `rod.temperature_k` / `rod.pressure` |
| `_raman_measurement.background_subtraction` / `.baseline_correction` | 同名后缀键 |

## 已知缺口

- 只读第一个含谱的 `data_` 块；多块文件其余块不解。
- 每个块只取第一个谱 `loop_`，多条谱（不同激发波长）不拆分。
- ROD 不声明位移单位，读取器按社区惯例写 `cm-1`。
- 非数值行直接跳过，不报错；行数与轴长不一致时以实际数值为准。
- 晶体学内容不解析，也不参与嗅探判断。
- 真实样本未提交，只用公开条目的结构做对照。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| CIF 2.0 头部、`data_` 块、`loop_` 语法 | IUCr CIF 规范 | 公开规范 | verified |
| `_raman_spectrum.*` 与 `_raman_measurement.*` 标签 | ROD 官方站点 <https://solsa.crystallography.net/rod/> 的公开条目 | 数据 CC0，仅读字段结构 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/raman_open_database.py` 生成；未提交 ROD 数据文件。
