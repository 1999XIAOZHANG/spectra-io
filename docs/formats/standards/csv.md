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

## 写出

```python
from spectra_io_csv import write_table

write_table("out.csv", dataset)  # 首列 x，其余 y0/y1/...
```

数值用 `repr` 级精度写出，保证 float64 无损往返。