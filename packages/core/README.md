# spectra-io

核心包：数据模型、插件注册表、格式嗅探、读写 API。

不含任何厂商格式知识。厂商格式一律由独立插件包实现，通过 entry points
`spectra_io.formats` 注册。

```python
from spectra_io import read_dataset, write_dataset, convert, list_formats

ds = read_dataset("a.spc")
write_dataset("a.jdx", ds)
convert("a.spc", "a.csv")
```