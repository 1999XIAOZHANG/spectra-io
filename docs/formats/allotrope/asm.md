# Allotrope Simple Model (ASM) JSON

## 状态

- 插件：`spectra-io-allotrope-asm`
- 格式键：`allotrope-asm`
- 扩展名：`.asm.json`（主）、`.json`
- 写：分光光度（spectrophotometry）ASM 文档
- 读：不支持（ASM 是纯 JSON 信封，没有可安全认领的内容签名）
- 验证：合成样本；与公开词表字段名逐项对照

## 用法

```python
from spectra_io import write_dataset

write_dataset("sample.asm.json", dataset)  # 按扩展名
write_dataset("sample.json", dataset)  # 按扩展名
write_dataset("sample.data", dataset, format="allotrope-asm")  # 显式指定
```

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | 无（ASM 是纯 JSON 信封，没有可安全认领的内容签名） |
| `container` | 无（`None`） |
| `priority` | `PRIORITY_EXTENSION_ONLY` = 90 |
| 扩展名 | `.asm.json`（主）、`.json` |

检测端与写出端都按**整个文件名**匹配扩展名（`name.lower().endswith(ext)`），
因此 `sample.asm.json` 会命中 `.asm.json` 这条声明；与同样声明 `.json` 的
`siware-api` 并列（都只有扩展名证据）时，声明更长的扩展名优先，所以写出的
`.asm.json` 能被 `detect` 认回 `allotrope-asm`。读这条路径仍然是“不支持”：
`read_dataset` 抛 `UnknownFormatError: plugin 'allotrope-asm' cannot read files`。

注意 `.json` 单独使用时没有这个优势：`siware-api` 也声明 `.json`，两者都只有
扩展名证据，按 priority 由 `siware-api` 胜出（1.4.0 起既有行为，本插件只写）。

## 文档结构（仅字段名）

顶层与嵌套字段都取自 Allotrope 公开词表，未复制任何 schema 片段：

- `$asm.manifest`：技术清单的公开地址，指向 spectrophotometry manifest。
- `spectrophotometry aggregate document`
  - `$asm.tfl`：技术字段级别，值为 `spectrophotometry`。
  - `measurement aggregate document`
    - `measurement document`：每个系列一条。
    - `data system document`：`ASM converter name`、`ASM converter version`、`file name`。
- `measurement document`
  - `measurement identifier`、`experiment type`（固定 `Spectrum`）。
  - `sample document`（`sample identifier`、`sample name`，有才写）。
  - `device system document`（`product manufacturer`、`model number`、`equipment serial number`，有才写）。
  - `spectrum data cube`
    - `measures`：`name`、`unit`、`values`。
    - `dimensions`：`name`、`unit`、`values`。

官方资料：<https://www.allotrope.org/> 与
<https://purl.allotrope.org/manifests/spectrophotometry/REC/2024/09/spectrophotometry.manifest>。

## 值来源

| 来源 | 写入位置 |
|---|---|
| 主信号轴值 | `dimensions[0].values` |
| 轴单位（缺省 `arbitrary unit`） | `dimensions[0].unit` |
| 轴标签（缺省 `x`） | `dimensions[0].name` |
| 主信号每个系列 | 一条 `measurement document` 的 `measures[0].values` |
| `metadata["y.label"]` / 信号名（缺省 `value`） | `measures[0].name` |
| `metadata["y.unit"]`（缺省 `arbitrary unit`） | `measures[0].unit` |
| `metadata["sample.id"]` / `["sample.name"]` | `sample document` |
| `metadata["acq.instrument.*"]` | `device system document` |

## 已知缺口

- 只有 writer，没有 reader；写出的文档不校验 manifest 版本。
- 只覆盖 spectrophotometry 技术，其他技术的 `$asm.tfl` 未实现。
- 只导出主信号（与 CSV/JCAMP-DX writer 的约定一致），背景/参考信号不写。
- 多系列写成多条 measurement，而不是一个带 series 维的 data cube。
- 不含审计追踪、签名、附件等可选段。
- 未与 Allotrope 官方校验器对照。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `$asm.manifest` / `$asm.tfl` 信封与 spectrophotometry 字段名 | Allotrope Foundation 公开词表与 manifest（仅读字段名与链接） | 公开词表 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/allotrope_asm.py` 生成；未提交厂商样本。
