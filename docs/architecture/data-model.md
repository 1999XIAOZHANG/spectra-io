# Data model

所有插件返回同一个对象，这是本项目最重要的契约。

```python
@dataclass
class Dataset:
    x: Axis  # 主轴（波数 / 波长 / ppm ...）
    y: np.ndarray  # (n_points,) 或 (n_points, n_series)
    z: Axis | None  # 序列表征的第二轴（时间、探测器）
    metadata: Metadata  # 扁平字符串键值表
    provenance: Provenance  # 数据来源与可信度
```

## 形状规则

- `x.values` 长度等于 `n_points`，必须严格升序；升序检查由 `Axis.is_increasing()`
  提供。
- `y` 只能是 1 维或 2 维，**行永远代表数据点**，永不转置。
- `y` 的 dtype 统一为 `float64`；NaN 保留，不做插补。
- `z` 只有多序列数据才有，描述 `n_series` 那一维。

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