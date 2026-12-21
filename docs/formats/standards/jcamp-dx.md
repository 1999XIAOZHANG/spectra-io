# JCAMP-DX

Format key: `jcamp-dx` · Plugin: `spectra-io-jcamp-dx` · Status: **implemented**

验证：合成样本（L1）；真实 Bruker NTUPLES 导出被拒绝，记录为已知缺口
（`tests/corpus/public/samples/known-gap/jcamp-dx-bruker-ntuples`）。

## 定位

JCAMP-DX 是开放标准，所以本项目用它做**参照实现**：它既是所有格式的输出目标，
也是一致性测试的基准。它的结构知识来自标准本身，不涉及逆向工程。

## 容器结构

```
##TITLE=...
##DATATYPE=...
##JCAMPDX=4.24
##XUNITS=cm-1
##YUNITS=counts
##XYDATA=XY
##XYPOINTS=(1-1024)
x1 y1
x2 y2
##END
```

## 已支持

- `XYDATA=XY`：x/y 交错；多序列时每个序列一个 `XYDATA` 块，各自带 `XYPOINTS` 范围。
- `XUNITS` / `YUNITS` / `TITLE` / `DATATYPE` 读入 metadata。
- `XFACTOR` / `YFACTOR` / `XOFFSET` / `YOFFSET` 读入时应用。
- `XYPOINTS` 按出现顺序存进 `metadata["jdx.xypoints"]`（字符串列表，每个
  `XYDATA` 块一项），不参与数值换算。
- 未识别的 `##XXX=` 记录原样保留在 metadata 的 `jdx.*` 键下。

## 不支持

- `XYXY`、`XYM`（多路复用）、`XYIR`（红外）编码。
- `XINCR` / `YINCR` 增量编码。

遇到这些编码时抛出明确的 `FormatError`，而不是猜着解析。

## 实现要点

- 数字以空白分隔，`#` 开头到行尾是注释。
- 写出时用 `repr` 级别的浮点格式，保证 float64 无损往返。
- `DATATYPE` 优先取 `metadata["datatype"]` / `metadata["jdx.datatype"]`；缺省按
  轴单位推导：`ppm` → `NMR SPECTRUM`，`m/z` → `MASS SPECTRUM`，`cm-1`/`um` →
  `INFRARED SPECTRUM`，`nm` → `UV/VIS SPECTRUM`；Raman 信号或标题含 `raman`
  → `RAMAN SPECTRUM`。仍无法判断时回退 `INFRARED SPECTRUM`。
- 同一文件里多个 `##XYDATA` 块解析成多序列 Dataset。
