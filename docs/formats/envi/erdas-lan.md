# ERDAS LAN

Format key: `erdas-lan` · Shared plugin: `spectra-io-envi-cube` · Status: **experimental (synthetic samples only)**

`erdas-lan` 是 `envi-cube` 包覆盖的变体 key。它没有独立插件包，但与
`envi-cube` 在 catalogue 中各自保留条目；本文记录 LAN 自己的布局。

## 文件结构

```
offset 0     6 B      "HEAD74"
offset 8     4 B      bands,  little-endian uint32
offset 16    4 B      rows,   little-endian uint32
offset 20    4 B      cols,   little-endian uint32
offset 128   ...      uint16 BIL payload: row -> band -> col
```

已知公开样本是 AVIRIS Indian Pines：145 × 145 × 220、uint16。读取器必须把它
读成**一条** 3 维 `Signal`（`signals == 1`），而不是 21025 条光谱记录。

## 输出模型

```python
Signal(
    values=...,  # (rows, cols, bands), float64
    dims=("row", "col", "x"),
    coords={
        "row": Axis((0.0).rows - 1),
        "col": Axis((0.0).cols - 1),
        "x": Axis((0.0).bands - 1),  # 只有波段索引
    },
    axis_dim="x",
)
```

LAN 文件内没有波长表，`metadata["wavelength_source"]` 固定为
`"band_index"`。AVIRIS 的 `.spc` 波段中心文本是独立旁车，本 key 不自动读取；
需要波长时请先导出 ENVI 头或自行注入。

## 拒绝路径

| 情况 | 行为 |
|---|---|
| 缺 `HEAD74` | `FormatError`，建议导出 ENVI/GeoTIFF |
| 文件短于 128 字节 | `FormatError` |
| `bands/rows/cols` 任一为 0 | `FormatError` |
| 载荷短于 `rows × cols × bands × 2` | `FormatError` |

## 嗅探

`HEAD74` 是格式魔数，插件同时声明
`magic=(b"HEAD74",)` 与内容探测器，因此 `.lan` 即使被改名也能由内容认领。

## 已知缺口

- 只支持 128 字节头 + uint16；其他 ERDAS 版本（`.img` 的 HFA、压缩 LAN）未覆盖。
- 不读 `.spc`（波段中心）与 `.GIS`（地面真值）。
- 无真实样本；`experimental=True`。

## 验收对照

| 验收点 | 对应测试 |
|---|---|
| E4 不拉成 21025 条 record | `test_lan_is_one_three_dimensional_signal` |
| E7 `HEAD74` + 128 字节头、145×145×220 uint16 BIL | `test_lan_is_one_three_dimensional_signal` |
| 缺魔数拒绝 | `test_lan_without_head74_is_rejected` |
| 内容优先于扩展名 | `test_detects_the_lan_magic_from_content` |
