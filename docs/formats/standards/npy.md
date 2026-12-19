# NumPy `.npy` 数组（读 + 写）

## 状态

- 插件：`spectra-io-npy`
- 格式键：插件名 `npy`（入口点 `npy`）；`docs/formats/catalogue.json` 的条目键是 `numpy`，名称 "NumPy NPY / NPZ"
- 扩展名：`.npy`（catalogue 还写了 `.npz`，插件未声明也未实现）
- 读：一维与二维数组，版本 1/2/3
- 写：支持（`writer=write_npy`），恒定输出 v1.0、float64
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/npy.py` 的 `build_npy`）+ 包内往返测试；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示 `synthetic samples (experimental)`）；未用 NumPy 官方测试文件对拍

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `(MAGIC,)`，`MAGIC = b"\x93NUMPY"`（6 字节，偏移 0） |
| `detector` | 无 |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_FORMAT_MAGIC` = 10 |
| 扩展名 | `.npy` |

评分：magic 命中 1 次 = 1000（`MAGIC_SCORE`）+ 6（`magic_bytes`）+ 扩展名 100 = 1106；扩展名缺失时仍靠 `MAGIC` 认领（1006）。

## 读

| 偏移 | 长度 | 含义 |
|---|---|---|
| 0 | 6 | `\x93NUMPY` |
| 6 | 2 | `major`、`minor`（minor 只出现在报错信息里，不参与分支） |
| 8 | 2 或 4 | 头部长度：major=1 为 `u16`，major=2/3 为 `u32`，均小端 |
| 10 或 12 | `header_length` | 头部：Latin-1 Python 字典字面量 + 空格填充 + `\n` |
| 10/12 + `header_length` | 余下全部 | 载荷 |

- `major` 不是 1/2/3 抛 `FormatError`（`unsupported .npy version`）；前 6 字节不符抛 `not a .npy file`。
- 头部按 Latin-1 解码后 `strip()`，再用 `ast.literal_eval` 解析；失败抛 `FormatError`。
- 三个键的默认值：`descr="<f8"`、`shape=()`、`fortran_order=False`；dtype 由 `np.dtype(descr)` 解释。
- 元素数 = `prod(shape)`（`shape` 为空时取 1）；`元素数 × itemsize` 超过载荷长度即抛 `FormatError`，载荷尾部多余字节被忽略。
- 反序列化用 `np.frombuffer`，再按 `fortran_order` 选 `"F"` 或 `"C"` 顺序 `reshape`。
- 头部文本被 `strip()` 过，因此“头部是否以换行结尾”的判断恒为假：载荷**总是**先 `lstrip(b" \r\n")` 再解析。
- 维度映射：一维数组 → 一条谱，X 为点序号；二维数组 → **每行一条谱**
  （`y = array.T`，形状 `(列数, 行数)` 即 `(点数, 谱数)`，X 仍为序号）；其它维度抛 `FormatError`。
- 信号值统一 `astype(np.float64)`；`descr`、`shape`、`fortran_order` 原样进 metadata。

## 写

`render_npy(dataset)` 的字节布局：

| 偏移 | 内容 |
|---|---|
| 0 | `\x93NUMPY`，随后是 `\x01\x00`（`WRITE_VERSION = (1, 0)`） |
| 8 | 头部总长 `u16` 小端，覆盖“字典文本 + 空格填充 + 结尾换行” |
| 10 | 头部字典（Latin-1）+ `ALIGNMENT`（64）字节对齐用的空格 + 单个 `\n` |
| 10 + 头部总长 | 载荷 |

- dtype 与形状：恒定 `"<f8"`；数据集先 `to_2d().T`，写出数组形状是 `(谱数, 点数)`，只有一条谱时也写成二维 `(1, N)`。
  头部里的 `shape` 用 Python 元组的 `str()` 直接拼进去，如 `"shape": (2, 32), }`。
- 顺序：`fortran_order` 恒 `False`，载荷用 `astype("<f8").tobytes()`（C 顺序）。
- 对齐：`padding = 64 - ((10 + len(header) + 1) % 64)`，结果等于 64 时取 0；
  `头部总长 = len(header) + padding + 1`，数据起点因此落在 64 字节边界上。
- 版本恒 `(1, 0)`（v2/v3 只在读端支持）；不写 X 轴、单位、metadata、provenance，`.npy` 里只有数组本身。

## 角色映射

| 文件内容 | Dataset |
|---|---|
| 数组值 | 唯一信号，`role="sample"`（Dataset 默认角色） |
| 二维数组的行 | `series` 轴的一项，序号 0 起，顺序即行序 |
| `descr`、`shape`、`fortran_order` | `metadata["npy.descr"]`、`["npy.shape"]`（元组）、`["npy.fortran_order"]` |
| 轴 | `Axis(unit=None, label="index")`，值为 `0..n-1` |

## 已知缺口

- X 轴不落盘：写出后回读只能得到索引轴，往返测试因此只比对 `to_2d()` 的数值。
- `.npz`（多数组 ZIP）在 catalogue 中登记，但既没有扩展名声明也没有解析分支。
- 写端只产出 v1.0；读端接受 v2/v3，但 v3 的 UTF-8 头部仍按 Latin-1 解码，非 ASCII 字段会乱码。
- 载荷总是被 `lstrip(b" \r\n")`，若头部长度字段写错、或首个数据字节恰好是空格/换行，会静默错位。
- `descr` 只作字符串元数据保留，一律 `astype(np.float64)`；复数、结构化、字符串 dtype 没有专门分支。
- `shape == ()` 会读成单点谱（元素数 1），没有“零维数组”错误分支。
- 整文件 `read_bytes()` 读入，没有 memmap 或流式读取；只支持 1/2 维数组，三维及以上直接报错。
- 仅合成样本与自身往返，未与 NumPy 官方 `numpy.save` 生成的文件逐字节对拍。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `\x93NUMPY` 魔数、版本 1/2/3 的长度字段宽度、Latin-1 头、`descr`/`shape`/`fortran_order` | `packages/formats/standards/npy/src/spectra_io_npy/constants.py` 的说明“a small, fully documented container”；`docs/capabilities.md` 的“NumPy .npy”小节；`docs/formats/catalogue.json` 的 `numpy` 条目（`reference_doc` 指向 nirs4all-formats `docs/formats/numpy.md`） | AGPL，仅读事实；`docs/provenance.md` 无本格式登记行 | unknown（社区描述，未核实） |
| 写出为 v1.0、`<f8`、64 字节对齐、头长含填充与换行 | 仓库 `writer.py`/`constants.py` 实现；`docs/capabilities.md` 明确写了“头部长度按 numpy 约定（含填充与换行），数据 64 字节对齐” | 本项目自有 | verified（仅往返测试，未核对头部字节） |
| 一维 → 单谱、二维每行一谱的映射 | 仓库 `reader.py`；包内测试 `test_reads_a_one_dimensional_array`、`test_round_trip` | 本项目自有 | verified（仅合成样本） |

`synthetic.npy` 类样本由 `tools/fixtures-gen/src/fixtures_gen/npy.py` 生成；未提交真实 `.npy` 语料。
