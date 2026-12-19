# USGS AREF 单列反射率文本（.txt / .asc）

## 状态

- 插件：`spectra-io-usgs-aref`
- 格式键：插件名 `usgs-aref`（入口点 `usgs_aref`）；`docs/formats/catalogue.json` 用 `usgs-speclib` 登记同一包（名称 "USGS SPECPR / Spectral Library Text"）
- 扩展名：`.txt`、`.asc`
- 读：一行标题 + 单列裸反射率数值
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/usgs_aref.py` 的 `build_aref`）；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；真实 AREF 文件未交叉验证

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect`（`reader.py`），`suffix` 参数未使用 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.txt`、`.asc` |

`detect` 在前 10 行里找第一行满足条件的：`strip()` 后非空、含标记 `MARKER = "AREF"`（大小写敏感），
且 `_numbers` 返回空列表（即首个 token 不是数字）。任一行满足即返回真。
detector 命中直接得 5000（`DETECTOR_SCORE`），扩展名不叠加分数。

`_numbers` 的语义是这次判定的关键：按逗号/空白切分后逐个 `float()`，**遇到第一个失败就返回已解析部分**，
所以 `Record=1 AREF synthetic reflectance` 这种标题行返回空列表，会被判为标题而不是数据。

## 布局

```
Record=1 AREF synthetic reflectance
0.12340000
0.23450000
...
```

- 逐行读入，空行跳过。
- 在**还没有收集到任何数值**时，含 `AREF` 且 `_numbers` 为空的行作为标题，原文写入 `metadata["title"]`。
- 其余行把 `_numbers` 的结果依次追加进同一条数值序列（不用列结构）。
- 标题里的记录号：按逗号/空格切分标题，找以 `record=` 开头的 token（不区分大小写），
  取 `=` 之后的 `int`；解析失败则不写 `usgs.record`。
- 数值一律 `float64`；文件不提供波长，X 为 `0..n-1` 的索引轴。
- 一条数值都没有时抛 `FormatError`（`the AREF dump holds no values`）。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 数值序列 | 唯一信号，`role="sample"`（Dataset 默认角色），一维 |
| 标题行 | `metadata["title"]` |
| 标题里的 `Record=N` | `metadata["usgs.record"]`（整数） |
| 固定标记 | `metadata["usgs.axis_note"] = "no wavelength axis in file"`、`metadata["usgs.signal"] = "reflectance"` |
| 轴 | `Axis(unit=None, label="index")`，值为 `0..n-1` |

`usgs.signal` 是硬编码的 `"reflectance"`，不看文件内容；数值原样保留，不做任何缩放或乘子换算。

## 已知缺口

- 文件里没有波长轴，真实波长无法恢复；`usgs.axis_note` 只是提示，读取器不会去别处找轴。
- 只支持单列：一行里出现多个数字会被**拼进同一条序列**，不会拆成多条谱或多列。
- 行内遇到第一个非数值 token 即截断，后面的数字静默丢弃。
- 标题只认第一个（`not values` 守卫）；多个记录的文件会把所有数值串成一条谱，后续标题被静默跳过。
- 不含 `AREF` 的标题行不做识别，会被当作数值行尝试解析并静默丢弃，没有告警。
- 标题里除 `Record=N` 之外的信息（站点、日期、乘子）不解析。
- 没有 SPECPR 二进制分支，也没有 `.asc` 光谱库表头（波长列、FWHM、乘子）的解析分支；
  catalogue 条目名称里的 "SPECPR / Spectral Library Text" 目前只落地为单列数值。
- `.asc` 与 `.txt` 走完全相同的代码路径，没有格式差异处理。
- `detect` 只看前 10 行，标记位置更靠后的文件不会被本插件认领。
- 仅合成样本；真实 AREF dump 的行宽、乘子与标题格式未验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| AREF 是“一行标题 + 单列反射率、无波长轴”的转储 | `docs/formats/catalogue.json` 的 `usgs-speclib` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/usgs-speclib.md`）；`docs/capabilities.md` 的“USGS AREF：单列反射率（索引轴）” | AGPL，仅读事实 | unknown（社区描述，未核实） |
| 标题判定、`Record=N` 解析、`usgs.*` 键名与硬编码 `reflectance` | 仓库 `reader.py` 的既有实现；`docs/provenance.md` 无本格式登记行 | 本项目自有 | unknown（本项目合成契约） |
| 索引轴与检测行为 | 包内测试 `test_the_axis_is_a_generated_index`、`test_the_dump_is_recognised_by_content` | 本项目自有 | verified（仅合成样本） |
