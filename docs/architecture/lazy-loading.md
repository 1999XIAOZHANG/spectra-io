# 懒加载与 memmap 设计

状态：1.6.0 已实现（core + HDF5、NeXus、ENVI cube）。
关联：[plugin-model.md](plugin-model.md)、[data-model.md](data-model.md)、
[`tools/bench/bench_core.py`](../../tools/bench/bench_core.py)。

## 1. 问题

`read_dataset` 的历史语义是“读完整 → 返回完整 Dataset”。这对谱图合适，对
立方体和 HDF5 不合格：

| 场景 | 磁盘 | 1.5.0 读峰值 | 1.5.0 读耗时 |
| --- | ---: | ---: | ---: |
| ENVI 立方体 256×256×128 float32 | 32 MiB | 96 MiB | 64–75 ms |
| ENVI 立方体 64×64×32 float32 | 512 KiB | 1.5 MiB | 1.5 ms |
| 通用 HDF5 1024×64 float64 | 527 KiB | 535 KiB | 2.2 ms |

放大来自三处拷贝：`payload.read_bytes()` 的整块 bytes、`np.frombuffer` 的
只读视图、`_to_cube()` 的 `astype(np.float64)` + `transpose` 重排。NeXus/HDF5
还会用 `MAX_DATASET_BYTES`（512 MiB）拒绝超大 dataset，并一次性 `dataset[()]`。

## 2. 1.6.0 API

```python
from spectra_io import read_dataset

dataset = read_dataset(path)                 # 默认，完整加载（旧契约）
dataset = read_dataset(path, lazy=True)      # 显式请求懒加载
if not dataset.is_lazy:
    print(dataset.metadata["lazy.reason"])   # 为什么不懒

loaded = dataset.load()                      # 显式固化，与 lazy=False 逐值一致
band = dataset.primary.band(7)               # 立方体单波段，只拷贝这一片
```

- `read_dataset(..., lazy=False)` 是默认值，签名只增加这一个关键字参数，现有调用
  完全不变。
- `FormatPlugin.lazy_reader` 是新增的可选字段，默认 `None`；`api_version` 仍为 2，
  旧插件不需要改动。`read_dataset(lazy=True)` 优先使用它，否则回退到 `reader`。
- `Dataset.is_lazy` / `Signal.is_lazy` 如实反映承载方式；`Dataset.load()` /
  `Signal.load()` 是唯一的显式固化出口。
- `Signal.band(index)` 沿 `axis_dim` 取一片。懒视图下只转换这一片；普通数组下是
  零拷贝切片。
- `LazyArray`：以原生 dtype 的 `np.memmap` 承载、对外报告 `dtype == float64` 的
  只读视图。它让 float32 立方体可以按片访问而不做整块 `astype(float64)`。

## 3. 1.6.0 的承诺范围

| 输入 | 结果 |
| --- | --- |
| HDF5 中连续、未压缩、原生 float64 的测量块（1-D 或 2-D） | `is_lazy=True`，`values` 是 `np.memmap` |
| NeXus `NXdata/@signal` 中同样条件的 1-D / 2-D 数据块 | `is_lazy=True` |
| ENVI cube 的原生字节序载荷（BSQ/BIL/BIP） | `is_lazy=True`，`values` 是 `LazyArray`，`band(i)` 只读一个波段 |
| HDF5/NeXus 的 chunked、压缩、非 float64、非原生字节序、>2-D 且轴在末尾 | `is_lazy=False`，`metadata["lazy.reason"]` 说明原因 |
| ENVI 大端载荷、ERDAS LAN | `is_lazy=False`，`metadata["lazy.reason"]` 说明原因 |
| 没有 `lazy_reader` 的所有其它插件 | 回退到 `reader`，`metadata["lazy.reason"] = "plugin ... has no lazy reader"` |

失败路径的关键约束：**绝不静默降级**。要么给出映射视图，要么返回完整加载的
Dataset 并写清楚原因。成功时 metadata 与 provenance 与 `lazy=False` 完全一致，
只有失败才会多出三个键：

```python
metadata["lazy.requested"] = True
metadata["lazy.active"] = False
metadata["lazy.reason"] = "..."
```

`lazy=False` 的成功结果不写这些键。

## 4. 实现要点

### 4.1 ENVI cube

头部解析与 eager 路径共用。载荷按 interleave 建立磁盘形状：

| interleave | 磁盘形状 | 逻辑视图 |
| --- | --- | --- |
| `bsq` | `(bands, lines, samples)` | `transpose(1, 2, 0)` |
| `bil` | `(lines, bands, samples)` | `transpose(0, 2, 1)` |
| `bip` | `(lines, samples, bands)` | 原样 |

`LazyArray` 包裹逻辑视图。`band(i)` 只对 `view[:, :, i]` 做 float64 转换，因此
峰值是“一个 band”而不是整块。波长递减时反转的是映射视图（`view[..., ::-1]`），
不触发整块拷贝。

### 4.2 HDF5

1. `visititems` 只收集 dataset 的 name/shape/dtype，选块过程不读 payload。
2. 连续块通过 `dataset.id.get_create_plist().get_layout() == CONTIGUOUS`、
   `chunks is None`、`compression is None`、非 external/virtual 判断；
   偏移来自 `dataset.id.get_offset()`。
3. `MemmapSpec.open()` 先 `stat` 校验 `offset + nbytes <= size`，截断文件在读取
   阶段就抛 `FormatError`，不会等到第一次访问才 `SIGBUS`。
4. 轴数据集本来就小，照常读入 float64；`Axis` 必须是内存值。
5. 选块逻辑用 shape/dtype 描述复刻 eager 的选择顺序，因此懒读与整读选中同一个
   `x_dataset` / `y_dataset`。

### 4.3 NeXus

`NXdata/@signal` 指向的数据块按与 HDF5 相同的连续性规则映射；`@axes` 仍照常
读入。轴递减时反转 memmap 视图而不是 `.copy()`。1-D/2-D 以外、chunked、压缩或
非 float64 的 signal 回退到整读并记录原因。映射成功时不再受
`MAX_DATASET_BYTES` 限制，因为内存占用不再等于数据大小。

## 5. 验收与基准

`tools/bench/baseline.json` 现在同时记录 eager 与 lazy 两条路径：

| 场景 | 文件 | lazy? | lazy 读峰值 | band 峰值 |
| --- | ---: | --- | ---: | ---: |
| hdf5-2d 1024×64 float64 | 527 KiB | 是 | 69 KiB | - |
| nexus-1d 512 点 | 24 KiB | 是 | 69 KiB | - |
| envi-cube-small 64×64×32 | 512 KiB | 是 | 69 KiB | 33 KiB |
| envi-cube-large 256×256×128 | 32 MiB | 是 | 69 KiB | 513 KiB |

对应的验收断言在测试里锁定：

- HDF5：`is_lazy=True`，读峰值 ≤ 文件大小 + 1 MiB；
- ENVI 32 MiB：`band(i)` 峰值 ≤ 单 band + 2 MiB，读取阶段峰值 ≤ 2 MiB（证明没有
  整块 `astype(float64)`）；
- `read_dataset(lazy=True).load()` 与 `lazy=False` 的 values、metadata、provenance
  逐值一致；
- 截断文件在 `read_dataset` 阶段抛 `FormatError`；
- 默认路径 `is_lazy=False` 的旧测试保留。

## 6. 风险与限制

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 文件在映射期间被修改/截断 | 读到旧页或 `SIGBUS` | `open()` 时校验长度；视图只在文件不变期间有效；`load()` 可随时固化 |
| `Dataset.y` / `to_2d()` 对立方体做 `moveaxis` + `reshape` | 会整块物化 | 文档明确；省内存用 `Signal.band()` / `Signal.series()` |
| 非原生字节序 | 映射会误读 | ENVI/HDF5/NeXus 一律回退并写原因 |
| BSQ/BIL 逻辑视图非 C 连续 | `reshape` 会拷贝 | band 视图只做切片，不做整块 reshape |
| Windows 文件锁 | 映射期间无法删除/覆盖 | 只读映射；memmap 断言以 Linux CI 为主 |
| 插件忘记关闭映射 | 句柄泄漏 | `MemmapSpec.open()` 每次新建；不持有全局缓存 |

`lazy_reader` 仍只覆盖 1.6.0 承诺的三种格式。其它插件继续走 `reader`，并通过
`lazy.reason` 明确告知，不会伪装成懒加载。

## 7. 测试

- `packages/core/tests/test_lazy.py`：memmap 原语、`Dataset.load()`、截断拒绝、
  默认读取仍非 lazy。
- `packages/core/tests/test_read_lazy.py`：`read_dataset(lazy=True)`、无
  `lazy_reader` 的回退、插件自带原因、`load()` 等价、`Signal.band()`、`LazyArray`。
- `packages/formats/standards/hdf5/tests/test_hdf5_lazy.py`：连续块、峰值上界、
  chunked/压缩、float32、递减轴、单向量、多向量、截断。
- `packages/formats/standards/nexus/tests/test_nexus_lazy.py`：连续块、峰值上界、
  递减轴、多 entry、chunked、截断。
- `packages/formats/envi/cube/tests/test_cube_lazy.py`：三种 interleave、32 MiB
  band 峰值、递减波长、uint16、大端回退、截断、LAN 回退。
