# CSV / TSV 表格

Format key: `csv` · Plugin: `spectra-io-csv` · Status: **implemented (read + write)** · 验证：仅合成样本（L1）

## 定位

表格格式是本项目的**通用交换格式**：任何格式都能转成 CSV（数值部分），CSV/TSV
也能作为一致性测试的基准输入通道（`tests/conformance/test_plugin_contract.py`）。

## 结构

- 表头可选：首行只要有一个非数值单元格就当作列名；整行都是数值时视为无表头，
  首行保留为数据，列名生成为 `column_1`、`column_2` …。
- 开头的空行和 `#` / `;` 注释行会被跳过；跳过行数写入 `metadata["csv.skipped_lines"]`，
  其中注释行数另见 `metadata["csv.comment_lines"]`。表头所在物理行写入 `csv.header_line`。
- 列名 `x` / `wavenumber` / `wavelength` / `nm` … 识别为 X 轴；
  其余数值列各成一条序列。列名可带括号单位，如 `Wavenumber (cm-1)`，
  单位写入 `Axis.unit`（`x.unit == "cm-1"`）。
- 没有可识别的 X 列时，用点序号作轴。
- 分隔符自动嗅探：逗号、制表符、分号、空格。判据是前 50 个内容行的列数一致性，
  不只看表头，因此 `Wavenumber (cm-1), Absorbance (AU)` 不会被空格拆开。
- 只按 UTF-8 解码，UTF-8 BOM 自动剥离；其他编码的边界见「已知限制」。
- 空单元格读作 NaN。

## 数值写法

- `"1,234.5"`（带引号的千分位）读作 `1234.5`。
- 未加引号的合法千分位组（1–3 位前导数字 + 逗号 + 3 位数字）只在两种情况下
  按歧义拒绝并抛 `FormatError`（带行号）：该组后面还有未引号逗号（不是末列），
  或该组后面带小数部分（如 `1,234.5`）。因此 `x,a,b\n1,234.5,7` 报错。
- 末列的整数千分位组不拒绝：`index,count\n1,234` 和无表头的 `1,234\n5,678`
  都正常读成两列整数。
- 上述歧义拒绝只在**逗号分隔**时执行。制表符、分号或空格分隔的文件不做该校验，
  `1,234.5` 会被直接读成 `1234.5`。
- 小数点后的逗号不算千分位：`20.95,114.7` 仍是两列。
- 分号分隔文件中的 `1.234,5` 读作 `1234.5`；`0,25` 读作 `0.25`。
- 列数不齐或数值无法解析时抛 `FormatError`，消息里的行号是文件中的真实
  1-based 物理行号（含表头和注释）。

## 元数据

| 键 | 含义 |
|---|---|
| `csv.delimiter` | 嗅探出的分隔符 |
| `csv.columns` | 实际使用的列名（无表头时是生成的 `column_N`） |
| `csv.header` | 是否存在表头 |
| `csv.skipped_lines` | 跳过的空行 + 注释行总数 |
| `csv.comment_lines` | 跳过的注释行数 |
| `csv.header_line` | 表头的 1-based 行号（无表头时不写） |
| `csv.units` | 每列括号单位或 `None` |

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | 无（通用文本没有可辨认的内容特征） |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_EXTENSION_ONLY` = 90 |
| `fallback` | `True` |

`fallback=True` 是本插件唯一的检测特权：在 `.csv` / `.tsv` / `.txt` 上，如果没有
任何厂商 detector 命中（扩展名是唯一证据），本插件胜出，而不是让某个共享同一
扩展名的厂商插件按 priority 认领后报错。任何内容证据（厂商 detector 5000 分、
魔数）都仍然优先，因此厂商导出的识别行为不变。

## 已知限制

- 空格分隔且表头自身也含空格时（如 `Wavelength (nm) Intensity` / `400 10 …`），
  无法可靠区分“表头里的空格”和“列分隔符”；嗅探可能把表头拆成多列，随后与
  数据行列数不一致而报 `FormatError`。这是通用文本的固有限制，建议厂商导出
  使用逗号或制表符。
- 多行引号字段（一个引号字段内部含换行）不支持：解析按物理行进行，跨行字段会被
  拆开并按列数/数值错误报告。
- 编码只支持 UTF-8；UTF-16 文件（即使带 BOM）会因 NUL 字节被当成文本而失败，
  本地代码页中的非 ASCII 字符会被替换为 `�`。需要调用方先转成 UTF-8。
- 分隔符靠“前 50 个内容行的列数一致性”嗅探；单行异常（多一列/少一列）可能让
  嗅探改选空白分隔，最终报数值解析错误而不是列数不一致。

## 写出

```python
from spectra_io_csv import write_table

write_table("out.csv", dataset)  # 首列 x，其余 y0/y1/...
```

数值用 `repr` 级精度写出，保证 float64 无损往返。

写出**只保留数值**：首列是 `x`，其余列是 `y0`、`y1` …。`Axis.unit`、信号的
role/name、metadata 与 provenance 都不会写入 CSV，读回时也不会恢复；需要保留
这些信息时请用 JCAMP-DX、NPY 或其他容器格式。
