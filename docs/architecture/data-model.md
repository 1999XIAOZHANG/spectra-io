# Data model

所有插件返回同一个对象，这是本项目最重要的契约。模型分三层：

```
Dataset
├── signals: tuple[Signal, ...]
├── metadata: Metadata
└── provenance: Provenance

Signal
├── values: np.ndarray
├── dims: tuple[str, ...]
├── coords: Mapping[str, Axis]
├── role: str
├── name: str | None
└── axis_dim: str
```

## Dataset

`Dataset` 持有至少一个 `Signal`，外加数据集级的 `metadata` 和 `provenance`。
`primary` 指向主信号，兼容属性都作用在它上面：

```python
dataset.x  # primary.x，即 axis_dim 对应的坐标
dataset.y  # primary 的兼容视图（1D/2D 原样，高维展平为 n_points × n_series）
dataset.z  # primary 显式声明的 series 坐标，否则 None
dataset.n_points  # primary 的 axis_dim 长度
dataset.n_series  # primary 除 axis_dim 外所有维度长度的乘积
dataset.signals  # 全部信号
dataset.primary  # 主信号
dataset.sample / background / interferogram / reference
dataset.fid / time_domain  # 时域信号（NMR/EPR）
dataset.get_signal(name=..., role=...)
dataset.with_signal(signal, primary=False)
dataset.with_provenance(provenance)
```

`to_table()`、`select()`、`mean()` 默认操作 `primary`；可通过
`signal=` 选择名字、role、索引或 `Signal` 实例：

```python
dataset.to_table(signal="background")
dataset.select(0, signal="bg")
dataset.select(role="fid")  # 按 role 直接取时域信号
dataset.mean(signal=1)
```

`to_table()` 一次只导出一条信号：数值列仍是 `x` 与 `y0..yn`，另加一列常量
`role`（`sample` / `background` / `fid` / ...），让表格离开数据集后仍能说明来源；
`to_dataframe()` 同样带这一列。

`select()` / `mean()` 返回只含所选信号结果的单信号 Dataset，不会保留其他信号；
需要保留时先用 `get_signal()` 取出目标信号再构造新 Dataset。

`normalized()` 会对每个信号分别按全局绝对值峰值缩放，保留各自的 role/name。

## Signal

```python
Signal(
    values=np.zeros((2, 3, 256)),
    dims=("x", "y", "wavelength"),
    coords={
        "x": Axis([0.0, 1.0], label="x"),
        "y": Axis([0.0, 10.0, 20.0], label="y"),
        "wavelength": Axis(np.linspace(400, 2500, 256), unit="nm"),
    },
    axis_dim="wavelength",
    role="sample",
    name="map-01",
)
```

- `values.ndim == len(dims)`；坐标名必须与维度名完全一致，且长度匹配对应轴。
- `axis_dim` 是自变量维度（波长、波数、OPD、时间等），默认 `"x"`。
  `Signal.x`、`n_points`、`to_2d()` 都以它为准，因此高光谱立方体可以用
  `("x", "y", "wavelength")` 而不必把波长硬命名为 x。
- `to_2d()` 把 `axis_dim` 移到最前，其余维度按 C 顺序展平成 series。
- `role`：`sample`、`background`、`interferogram`、`reference`、`unknown`、
  `fid`、`time_domain`，也允许厂商自定义字符串。`name` 用于同一 role 下的多个信号。
  - `fid`（`ROLE_FID`）表示原始自由感应衰减，轴是**时间**，单位 `s`，必须升序。
  - `time_domain`（`ROLE_TIME_DOMAIN`）是更宽泛的时域信号（瞬态、动力学曲线等）。
  - 处理后的频域谱仍然是 `sample`，轴单位 `ppm` 或 `Hz`；**不要**用
    `unknown` + `axis.unit="s"` 反推时域语义。
  - role 仍是自由字符串，新增常量只是约定，不是闭集枚举。

### 常见形状

| 场景 | dims | axis_dim | n_series |
|---|---|---|---|
| 单条光谱 | `("x",)` | `"x"` | 1 |
| 多条光谱 | `("x", "series")` | `"x"` | 序列数 |
| 时间序列 | `("x", "time")` | `"x"` | 时间点数 |
| 高光谱立方体 | `("x", "y", "wavelength")` | `"wavelength"` | x × y |
| 干涉图 | `("x",)` | `"x"`（OPD/point） | 1 |

## 兼容层

旧构造方式仍然可用，并会被翻译成一个 `sample` 信号：

```python
Dataset(x=Axis(x), y=y)  # dims=("x",)
Dataset(x=Axis(x), y=y, z=Axis(z))  # dims=("x", "series")
Dataset.from_arrays(x, y, z=z)  # 同上
```

- `y` 仍只接受 1D/2D；3D 及以上请用 `signals=` / `from_signals()`，错误信息会提示。
- 旧 2D 数据未提供 `z` 时，内部仍有 series 索引坐标，但 `dataset.z` 继续返回
  `None`，保持旧行为。
- `Dataset.select/mean/normalized/to_table/to_dataframe/with_provenance` 的旧调用
  方式不变。
- writer 默认导出 `primary` 信号；多信号数据集转换为 CSV/JCAMP/SPC/NPY 时不会
  丢失 primary，背景/干涉图需先 `get_signal(...)` 后单独导出。

## Metadata

`Metadata` 是 dict 的子类，支持点号路径：`metadata.get_path("acq.instrument.model")`。

- 键统一 snake_case；嵌套用点号展开（`acq.instrument.model`）。
- 常用前缀：`acq.` 采集、`inst.` 仪器、`file.` 文件、`sample.` 样品、
  `proc.` 厂商软件做过的处理。
- **插件不许丢弃自己不认识的厂商字段**，一律以原名放进 metadata。

## Provenance

回答"数据从哪来、我们多相信它"：格式名、生产软件、源路径、规格修订号、备注。
由核心填充，不由插件决定。

## 序列化

`convert(src, dst)` 走 `Dataset` 中转，因此任何可读格式都能写成任何可写格式。
`.jdx`（JCAMP-DX）是默认的输出格式：开放、文本、被所有光谱软件识别。
