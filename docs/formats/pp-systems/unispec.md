# PP Systems UniSpec `.SPT` / `.SPU`

## 状态

- 插件：`spectra-io-pp-systems-unispec`
- 格式键：`pp-systems-unispec`
- 扩展名：`.spt`（UniSpec SC）、`.spu`（UniSpec DC）
- 读：可选键值前导 + 轴优先表格中的原始光谱通道
- 写：不支持
- 验证：合成样本；真实野外采集文件尚未交叉验证

## 检测

- 扩展名必须是 `.spt` / `.spu`。
- 必须存在显式的波长列（首列表头含 `wave`/`wl`/`nm`），且下一行是纯数字行。
- 还需要 UniSpec 风格的键值前导（`File`、`Date`、`Notes`、`Instrument`、`UniSpec`），或轴表头里出现 `wave`。
- 只有扩展名、没有上述内容证据时不认领，避免抢走通用轴表读取器的 `.SPT`/`.SPU` 文件；两者同时命中时本插件用更低的 priority 胜出。

## 布局

- 前导：每行 `Key: value`（例如 `File`、`Date`、`Notes`），原样收集到 `pp_systems.*`。
- 表格：一行表头（首列为波长），之后每行一个光谱点；分隔符自动识别逗号、制表符或空白。
- `.SPT`（SC）：`Wavelength`、`DN White`、`DN Target`、`Reflectance`
- `.SPU`（DC）：`Wavelength`、`Channel A DN`、`Channel B DN`、`Reflectance`

## 角色映射

| 列 | Signal |
|---|---|
| `Reflectance` | 主信号 `role="sample"`，`y.unit` 记为 `%` |
| `DN White` | `role="reference"`，`name="dn_white"` |
| `DN Target` | `role="sample"`，`name="dn_target"` |
| `Channel A/B DN` | `role="sample"`，`name="channel_a_dn"` / `channel_b_dn"` |
| 其他列 | 由表头 slug 化成信号名，`role="sample"` |

## 已知缺口

- 只读原始光谱；Arctic LTER 那种派生植被指数（NDVI/EVI/PRI 等）不解析，也不做反射率计算。
- 采集元数据原样保留为字符串，未归一化成类型化字段。
- 表头命名与真实仪器的导出格式尚未核对；若真实文件表头不同，探测可能回退到通用轴表读取器。
- 真实文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `.SPT`/`.SPU` 的轴优先表格结构、通道命名与派生指数拒绝策略 | nirs4all-formats `docs/formats/pp-systems-unispec.md`（仅读事实） | AGPL，仅读事实 | reported |
| UniSpec SC/DC 仪器与两通道语义 | PP Systems 产品资料 | 公开文档 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/pp_systems_unispec.py` 生成；未提交厂商样本。
