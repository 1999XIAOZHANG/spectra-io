# Bruker OPUS ASCII 导出（.dpt）

## 状态

- 插件：`spectra-io-bruker-dpt`
- 格式键：`bruker-dpt`（入口点 `bruker_dpt`；`catalogue.json` 没有独立键，`.dpt` 只在 `bruker-opus` 条目里作为“ASCII export”出现）
- 扩展名：`.dpt`
- 读：两列文本（波数 cm-1 + 数值）
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/bruker_dpt.py` 的 `build_dpt`，逗号分隔并带一行 `# OPUS ASCII export` 注释）；未用真实 OPUS 导出对照；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix="")` |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.dpt` |

`detect` 先看后缀：后缀非空且不等于 `.dpt` 时立即返回 `False`，因此内容再像两列表也不会被认领。
随后把 head 解码（UTF-8，`errors="replace"`），统计前 20 行里能解析出两个数字的行数，`>= 3` 才算命中。
detector 命中记 5000 分；仅后缀匹配时为 100 分。

## 布局

纯文本，无字节偏移。整文件按 UTF-8 解码（`errors="replace"`）后逐行处理：

| 步骤 | 规则 |
|---|---|
| 分隔 | 先把 `,` 替换成空格，再按空白切分 |
| 取值 | 只取前两个 token，第三个及以后忽略 |
| 有效行 | 至少 2 个 token 且前两个都能转 float |
| 无效行 | 跳过；若该行非空则计入 `metadata["dpt.skipped_lines"]` |
| 结束条件 | 一行有效数值都没有则抛 `FormatError` |

- X 轴固定为 `Axis(unit="cm-1", label="wavenumber")`，不从文件读取单位或标题。
- 信号名固定写 `metadata["dpt.signal"] = "absorbance"`（reader.py 的 `SIGNAL_NAME`），不校验实际是吸收还是透射。
- 若 `x[0] > x[-1]`（OPUS 波数常为递减），X 与 Y 一并反转并写 `metadata["x.reversed"] = True`。
- 首行注释（如 `# OPUS ASCII export`）无法转 float，按无效行跳过，因此不会污染数据。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 第二列数值 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 第一列数值 | `Axis(unit="cm-1", label="wavenumber")` |
| 被跳过的非空行数 | `metadata["dpt.skipped_lines"]`（为 0 时不写） |
| 固定信号名 | `metadata["dpt.signal"] = "absorbance"` |
| 递减轴被重排 | `metadata["x.reversed"] = True` |

## 已知缺口

- 文件里的标题、日期、仪器、样品名一律不解析；带 `key: value` 的前言行只会被当作无效行计数。
- 第三列及以后（若有）直接丢弃，没有留作误差列或附加通道的分支。
- `dpt.signal` 硬编码为 `absorbance`，透射率或反射率导出会被误标。
- 不检查 X 是否等间距；非等间距或乱序（非纯递减）文件按原顺序返回。
- 没有写出支持。
- 无真实 OPUS `.dpt` 样本；`docs/provenance.md` 明确记该格式为 `unknown`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| 两列文本、波数 cm-1 的习惯 | `docs/provenance.md` 第 48 行：`Bruker OPUS \| .dpt 文本格式 \| unknown \| 两个参考实现均不支持` | 不适用 | unknown |
| 逗号/空白均可作为分隔、跳过非数值行 | 仓库 `reader.py` 的既有实现；同一条 provenance 行未给出规格 | 本项目自有 | unknown（本项目合成契约） |
| 前 20 行需有 ≥3 行两列数字才识别 | 仓库 `reader.py` 的 `detect` + 包内测试 `test_the_export_is_recognised_by_content` | 本项目自有 | verified（仅对合成样本） |

上游两个参考实现（joshduran/brukeropus MIT、qedsoftware/brukeropusreader LGPLv3+）都不解析 `.dpt`，
仓库没有任何权威规格线索，所以字节级约定只能由本项目的合成样本与读取器互相印证。
