# JCAMP-DX

Format key: `jcamp-dx` · Plugin: `spectra-io-jcamp-dx` · Status: **implemented**

验证：真实样本 L2（Bruker TopSpin 的 NTUPLES 导出，
`tests/corpus/public/samples/zenodo-4043154-blood-ntuples/Sample-blood-20.dx`）+ 合成样本（L1）。

## 定位

JCAMP-DX 是开放标准，所以本项目用它做**参照实现**：它既是所有格式的输出目标，
也是一致性测试的基准。它的结构知识来自标准本身，不涉及逆向工程。

## 容器结构

经典 XY 块：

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

NTUPLES（Bruker TopSpin 1D NMR 导出，实部与虚部各占一页）：

```
##DATA CLASS= NTUPLES
##NTUPLES= NMR SPECTRUM
##VAR_NAME= FREQUENCY, SPECTRUM/REAL, SPECTRUM/IMAG
##SYMBOL=   X,         R,             I
##VAR_DIM=  65536,     65536,         65536
##UNITS=    HZ,        ARBITRARY UNITS, ARBITRARY UNITS
##FACTOR=   0.275...,  1,             1
##PAGE= N=1
##DATA TABLE= (X++(R..R)), XYDATA
65535A96o2b45...
##PAGE= N=2
##DATA TABLE= (X++(I..I)), XYDATA
65535a41m99r3...
##END NTUPLES= NMR SPECTRUM
##END=
```

## 已支持

- `XYDATA=XY`：x/y 交错；多序列时每个序列一个 `XYDATA` 块，各自带 `XYPOINTS` 范围。
- `XUNITS` / `YUNITS` / `TITLE` / `DATATYPE`（含标准写法 `DATA TYPE`）读入 metadata。
- `XFACTOR` / `YFACTOR` / `XOFFSET` / `YOFFSET` 读入时应用。
- `XYPOINTS` 按出现顺序存进 `metadata["jdx.xypoints"]`（字符串列表，每个
  `XYDATA` 块一项），不参与数值换算。
- 未识别的 `##XXX=` 记录原样保留在 metadata 的 `jdx.*` 键下。

- NTUPLES 压缩表 `##DATA TABLE= (X++(R..R)), XYDATA`（`R` 为任意单字母因变量，
  Bruker 的 `(X++(I..I))` 同样支持）：
  - **每行一个 X**（AFFN，可带符号与小数），后面是该行的 Y 值，
  - **Y 用 ASDF 压缩**：`SQZ` 码（`@`=0、`A`–`I`=+1…+9、`a`–`i`=−1…−9）给出
    **绝对值**（符号与首位数字被替换，其余数字照写）；`DIF` 码（`%`=0、
    `J`–`R`=+1…+9、`j`–`r`=−1…−9）给出**相对上一个值的差分**；两者可逐值混用。
  - **每页一条序列**：`PAGE` 的 `DATA TABLE` 决定因变量，按 `SYMBOL` 定位
    `VAR_NAME`/`VAR_DIM`/`UNITS`/`FACTOR` 中同下标的项；多页共用一个轴，
    点数必须一致。
  - **轴**：X 列 × `FACTOR`（X 递减导出时轴就是降序，读取器不翻转）；
    单位取 `UNITS` 里 X 的那一项。
  - **行尾重复值**：Bruker 在行尾再写一次下一行首值，与 X 列的步长对齐后
    多出的那个值按重复点剔除（`N+1` 个值 / `N` 个索引）。这一步靠 X 列判断，
    不靠数值相等猜。
  - **点数校验**：每页点数必须等于 `VAR_DIM` 的对应项，否则报错。

## 不支持

- `XYXY`、`XYM`（多路复用）、`XYIR`（红外）编码。
- `XINCR` / `YINCR` 增量编码。
- `DUP` 压缩（`S`–`Z`、`s`，连续同值折叠）：遇到时报 `FormatError` 并指出行号，
  不按猜测展开。
- NTUPLES 的其它表形态：2D NMR 的 `(F2++(Y..Y))` 分页、LC-MS/GC-MS 的
  `(XY..XY)` 谱系列、`(X++(R,I))` 一类同表多因变量、`PEAK TABLE`。
- 数据区是纯 AFFN（空格分隔的明文数值）的 `DATA TABLE`：目前只认 ASDF 压缩值。
- PAC（每字段定宽）与数据区里的指数记法。

遇到这些编码时抛出明确的 `FormatError`，而不是猜着解析；NTUPLES 与 `XYDATA`
相关的错误都带行号（`FormatError.offset` 同步给出）。

## 实现要点

- 数字以空白分隔，`#` 开头到行尾是注释；`$$` 行是注释（Bruker 用它写
  “Imaginary data points”这类说明），数据区内跳过。
- 写出时用 `repr` 级别的浮点格式，保证 float64 无损往返。
- `DATATYPE` 优先取 `metadata["datatype"]` / `metadata["jdx.datatype"]`；缺省按
  轴单位推导：`ppm` → `NMR SPECTRUM`，`m/z` → `MASS SPECTRUM`，`cm-1`/`um` →
  `INFRARED SPECTRUM`，`nm` → `UV/VIS SPECTRUM`；Raman 信号或标题含 `raman`
  → `RAMAN SPECTRUM`。仍无法判断时回退 `INFRARED SPECTRUM`。
- 同一文件里多个 `##XYDATA` 块解析成多序列 Dataset；NTUPLES 的多页同样解析成
  多序列 Dataset（`dims=("x", "series")`），序列名取自 `VAR_NAME` 并写进
  `metadata["jdx.series"]`。
- 真样本对照：65536 点、轴 18028.571 → 0 Hz、R 首末值 196 / −78、I 首末值
  −141 / −246，与该文件自身的 `VAR_DIM`/`FIRST`/`LAST`/`MIN` 全部一致。
- 路由：插件自带内容检测器，看文件头前 20 行里的 `##TITLE=` / `##JCAMP-DX=` /
  `##JCAMPDX=` 记录（大小写不敏感，`=` 前允许空白；`##` 后必须紧跟标签，避免把
  Markdown 标题当成记录）。因此改了扩展名的导出也能命中；与通用表格读取器同为
  内容命中时，靠 `PRIORITY_FORMAT_MAGIC` 的优先级胜过它们。`spectra-io info`
  对该真实样本报 `jcamp-dx`。
