# 懒加载 / memmap 设计（RFC）

状态：**Phase 1 已落地**（核心工具 + 数据模型承载），Phase 2/3 待评审。
目标版本：1.5.0（最小实现），1.6.0（`lazy_reader` 插件钩子）。
关联：[plugin-model.md](plugin-model.md)、[data-model.md](data-model.md)、
[`tools/bench/bench_core.py`](../../tools/bench/bench_core.py)。

## 1. 问题

`read_dataset` 现在的语义是“读完整 → 返回完整 Dataset”。这对谱图合适，对
立方体和 HDF5 不合格：

| 场景 | 磁盘 | 读峰值 | 读耗时 |
| --- | ---: | ---: | ---: |
| ENVI 立方体 256×256×128 float32 | 32 MiB | 96 MiB | 64–75 ms |
| ENVI 立方体 64×64×32 float32 | 512 KiB | 1.5 MiB | 1.5 ms |
| 通用 HDF5 1024×64 float64 | 527 KiB | 535 KiB | 2.2 ms |

（1.5.0 基线，见 `tools/bench/baseline.json`。）

放大系数来自三处拷贝：`payload.read_bytes()` 的整块 bytes、`np.frombuffer` 的
只读视图、`_to_cube()` 的 `astype(np.float64)` + `transpose` 重排。一个 2 GiB 的
立方体在 8 字节 float64 下需要 16 GiB，直接越过程序员的预期。

NeXus/HDF5 更直接：reader 用 `MAX_DATASET_BYTES`（512 MiB）拒绝超大 dataset，
并一次性 `dataset[()]` 载入。也就是说，超过阈值不是变慢，而是不可用。

## 2. 目标与非目标

目标：

1. 大 payload 可以**只映射不读**，切片访问不触发整文件读；
2. `read_dataset` 的返回契约（完整 `Dataset`、`Signal.values` 为 float64、
   `Dataset.x/y/n_points` 等兼容属性）不变；
3. 不新增运行时依赖（numpy `memmap` 即可）；
4. 显式的“我要内存版”出口（`Dataset.load()`），不靠隐式行为。

非目标（本 RFC 明确不做）：

- 不引入 dask / zarr / xarray / h5py 作为核心必需依赖；
- 不改变 `read_dataset` 的签名与语义，不新增 `lazy=True` 参数（Phase 3 再议）；
- 不做跨进程共享内存、写回、缓存目录；
- 不改任何格式 reader（1.5.0 约束），`Signal.values` 若由插件提供，也可由调用方
  自行构造。

## 3. 约束

- `Signal.__post_init__` 强制 `np.asarray(values, dtype=np.float64)`：dtype 不符
  会拷贝，lazy 属性会丢。要想保留视图，必须在 core 里显式辨识 `np.memmap`。
- `Signal.dims` 的名字顺序就是数组轴顺序，`axis_dim` 默认 `"x"`。ENVI 立方体是
  `(row, col, x)`，而 BSQ 磁盘布局是 `(band, row, col)`：整块映射后无法在不拷贝的
  情况下同时满足“轴最后”和“C 连续”。
- `Dataset.y` / `Signal.to_2d()` 对 >2 维信号做 `moveaxis` + `reshape`，非连续
  视图会**拷贝**。因此大立方体真正省内存要靠按序列切片，而不是暴露整块。
- 插件独立发行：格式布局知识必须留在插件，core 不能认识 ENVI 或 HDF5。

## 4. 方案比较

| 方案 | 做法 | 优点 | 代价 |
| --- | --- | --- | --- |
| A 全局 memmap | reader 一律 `open_memmap` | 改一处 | 违反“完整 Dataset”契约；小文件变慢；文件被外部改动时数据漂移 |
| B 契约新增 `lazy_reader` | `FormatPlugin` 加可选字段，`read_dataset(..., lazy=...)` 走另一条路 | 布局知识在插件，契约可控 | 需要动 plugin 契约 + 所有相关 reader；1.5.0 里风险偏高 |
| C 通用 LazyArray 包装 | 包一层 `__array__` 代理 | 对上层透明 | 手写 ndarray 语义（reshape/ufunc/广播）极易出错；numpy 2 兼容成本高 |
| **D 工具 + 模型承载（本次）** | core 提供 `MemmapSpec`/`open_memmap`/`materialize`，`Signal` 保留 float64 memmap，`Dataset.load()` 显式落盘 | 零契约破坏、零新依赖、可单测；插件与调用方可立即使用 | 还没接入 `read_dataset`，省内存要靠 Phase 2 的每格式布局描述 |

选择 D 作为 1.5.0 最小实现，B 作为 1.6 的目标形态。C 不采用（自研 ndarray 代理的
维护成本与 numpy 版本兼容风险不成比例）。

## 5. Phase 1：已落地的最小实现

```python
from spectra_io import MemmapSpec, open_memmap

spec = MemmapSpec(path="scene.dat", dtype="f4", shape=(128, 256, 256), offset=0)
view = spec.open()  # np.memmap, mode="r"，先校验文件长度
cube = view[64]  # 只触碰需要的页
```

- `MemmapSpec`：`path/dtype/shape/offset/order`；构造时校验 shape 为正、offset
  非负、order ∈ {C,F}、dtype 可解析；`nbytes` 给出视图字节数。
- `MemmapSpec.open()` / `open_memmap()`：先 `stat` 校验 `offset + nbytes <= size`，
  不足直接 `FormatError`，避免访问时才 `SIGBUS`。
- `materialize()`：显式拷贝为普通 float64 数组。
- `Signal.is_lazy` / `Dataset.is_lazy`：判断是否 memmap 承载。
- `Signal.load()` / `Dataset.load()`：返回内存版；已加载对象原样返回（不重复拷贝）。
- `Signal` 只对**原生 float64** memmap 保留视图；其它 dtype（如 `<f4`、`>f8`）
  仍按原逻辑转成 float64 普通数组，`is_lazy` 为 False——不谎报。

`read_dataset` 与所有 reader 均未改动：ordinary read 仍是 `is_lazy == False`，
有测试锁定（`packages/core/tests/test_lazy.py`）。

## 6. Phase 2：插件侧 `lazy_reader`（待评审）

```python
@dataclass(frozen=True)
class FormatPlugin:
    ...
    lazy_reader: Callable[[Path], Dataset] | None = None  # 新增可选字段
```

- 纯增量：`api_version` 仍是 2，旧插件不受影响；`read_dataset` 默认仍走 `reader`。
- 每个格式在自己的 `constants.py` 里描述布局，例如 ENVI：
  BSQ → `shape=(bands, lines, samples)`，BIL/BIP → 对应 `order`；`offset` 来自
  `header offset`；BIP 的 `(lines, samples, bands)` 天然轴最后，可整块映射；BSQ/BIL
  需要 per-band 视图（`view[band]` 连续，`view[band].T` 是零拷贝，`.reshape` 会拷贝）。
- HDF5/NeXus：h5py 不支持对压缩/chunked dataset 做 memmap，Phase 2 的规则是
  “连续且未压缩 → 用 `MemmapSpec`；否则用 h5py 分块切片”，并在 metadata 里标注
  `lazy=False` 的原因，不静默降级。
- `Dataset` 增加 `source_specs: tuple[MemmapSpec, ...]`（或 metadata 键）以便复现，
  但不参与相等/哈希。

Phase 2 的验收：立方体读峰值 ≤ 磁盘大小 + 常数开销；随机取一个 band 的耗时与
文件大小无关；`Dataset.load()` 结果与 `read_dataset` 逐值一致。

## 7. 风险与缓解

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 文件被外部修改/截断 | 读到旧页或 `SIGBUS` | `open()` 时校验长度；文档声明视图只在文件不变期间有效；`load()` 可随时固化 |
| Windows 文件锁 | 映射期间无法删除/覆盖 | 只读模式；测试只在 Linux CI 跑 memmap 相关断言 |
| 非连续布局（BSQ/BIL） | `reshape` 隐式拷贝，内存回到 O(n) | Phase 2 规定“整块只映射连续布局”，立方体按 band 切片；文档给出反例 |
| `Dataset.y` 对大立方体拷贝 | 用户以为省了内存 | 文档明确 `y`/`to_2d()` 会展平；省内存用 `Signal.series()` / band 视图 |
| dtype 不符导致静默拷贝 | `is_lazy` 与预期不一致 | 只对原生 float64 保留视图；其余如实返回 `is_lazy=False` |
| 内存统计口径 | 把页缓存算进 RSS 造成误判 | benchmark 用 `tracemalloc` 统计分配量，另注明 RSS 不含页缓存 |
| 插件忘记关闭映射 | 句柄泄漏 | `MemmapSpec.open()` 每次新建；`Dataset.load()` 后可 `del`；不持有全局缓存 |

## 8. 测试与基准

- `packages/core/tests/test_lazy.py`：视图保留、`load()` 拷贝、非 float64 转换、
  截断拒绝、越界 spec 拒绝、8 MiB 视图切片分配 < 512 KiB、`read_dataset` 仍非 lazy。
- `tools/bench/bench_core.py`：大立方体 / HDF5 / 目录输入的 detect+read 耗时与峰值
  内存基线；`--json` 写 `tools/bench/baseline.json`。
- `tests/perf/test_bench_core.py`：脚本可运行、报告结构稳定、8 MiB 未知文件 detect
  分配 < 512 KiB（证明探测是前缀读）。

## 9. 决策点（需要架构评审）

1. Phase 2 的 `lazy_reader` 是加在 `FormatPlugin` 上，还是单独 entry-point 组？
   倾向：加字段（发现机制不变，插件仍是一个 entry point）。
2. `read_dataset(lazy="auto")` 是否进入 1.6？倾向：先只暴露 `lazy_reader`，
   由调用方显式调用；`read_dataset` 语义保持“完整 Dataset”。
3. 立方体的默认表示是否改为 per-band 视图集合（`signals` 多 Signal）？
   倾向：不改数据模型，Phase 2 只提供视图 + 文档。
