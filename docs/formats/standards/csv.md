# CSV / TSV 表格

Format key: `csv` · Plugin: `spectra-io-csv` · Status: **implemented (read + write)**

## 定位

表格格式是本项目的**通用交换格式**：任何格式都能转成它，任何格式都能从它转出。
它也是一致性测试的基准通道（`tests/conformance/test_plugin_contract.py`）。

## 结构

- 第一行是列名。
- 列名 `x` / `wavenumber` / `wavelength` / `nm` … 识别为 X 轴；
  其余数值列各成一条序列。
- 没有可识别的 X 列时，用点序号作轴。
- 分隔符自动嗅探：逗号、制表符、分号、空格（取切分最多的）。
- 空单元格读作 NaN。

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

已知解析边界（不属于检测层）：`#` 注释前导会被当作数据行；没有表头时首行被当作
列名；表头单元格里含空格（如 `Wavelength (nm)`）会让分隔符嗅探选错。

## 写出

```python
from spectra_io_csv import write_table

write_table("out.csv", dataset)  # 首列 x，其余 y0/y1/...
```

数值用 `repr` 级精度写出，保证 float64 无损往返。
