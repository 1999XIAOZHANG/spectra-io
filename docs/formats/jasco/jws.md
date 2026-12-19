# JASCO .jws

Format key: `jasco-jws` · Plugin: `spectra-io-jasco-jws` · Status: **experimental (synthetic samples only)**

## 容器结构

.jws 不是纯文本，而是 **OLE2 复合文档**（Microsoft Compound File）：

```
magic  D0 CF 11 E0 A1 B1 1A E1
streams:
  DataInfo     数据集描述（通道数、点数、首末 X）
  Y-Data       采样值（float32 小端，通道优先）
  BaseInfo     仪器路径（UTF-16 **大端**）
  ModuleInfo / SampleInfo / UserInfo / MeasParam（可选，UTF-16 **小端**）
```

## 字段

| 流 | 偏移 | 类型 | 含义 |
|---|---|---|---|
| DataInfo | 12 | u32 LE | 通道数 |
| DataInfo | 20 | u32 LE | 每通道点数 |
| DataInfo | 24 | f64 LE | 首 X 值 |
| DataInfo | 32 | f64 LE | 末 X 值 |
| Y-Data | 0 | f32[] | 通道优先：y[ch] = vals[ch*pts:(ch+1)*pts] |
| BaseInfo | 20 | u16 **BE** | 路径长度 |
| BaseInfo | 24 | UTF-16 **BE** | 仪器路径 |

## 坐标与单位

- X = `linspace(first, last, pts)`，可能递减。
- 单位靠启发式：若 `150 ≤ min(first,last)` 且 `max(first,last) ≤ 2500` 判为 `nm`，
  否则判为 `cm-1`。（该启发式来自参考实现，未经厂商文档确认。）
- 通道语义靠拼接 BaseInfo 路径与各 hint 流后匹配 `cd-/j-1500`、`fp-`、`ft/ir` 等关键字。

## 实现状态

- 读取：已实现（单通道与多通道）。
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/jasco_jws.py` 与 `jasco_jws_mini.py`）；
  三个反推样本未入库；插件标记 `experimental=True`（支持矩阵 `Evidence` 列显示
  `synthetic samples (experimental)`）。
- OLE2 容器由我们自己的 `ole.py` 解析（不依赖 olefile）：文件头、FAT 链、目录项、
  **迷你流（mini FAT）**都支持，两条路径各有合成样本覆盖。
- 写出：未实现（需要写 OLE2 复合文档）。
- 未知：`DataInfo` 布局只由三个样本反推；替代流（`Data`/`Header`/`XdataValue`）未知；
  BaseInfo 用 UTF-16BE 而其余流用 UTF-16LE 的原因未解释。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| OLE2 容器与 `DataInfo` / `Y-Data` / `BaseInfo` 流名 | `docs/provenance.md` 的 `JASCO .jws` 行；`catalogue.json` 的 `reference_doc` 指向 nirs4all-formats `docs/formats/jasco-jws.md`（本次未访问，也未读其代码） | 上游 AGPL-3.0，仅作文档线索 | unknown |
| `DataInfo` 偏移 12/20/24/32、`Y-Data` float32 LE、`BaseInfo` 的 u16 BE 长度与 UTF-16BE 路径 | 三个 JASCO `.jws` 样本反推；样本未入库，也未登记 `tests/corpus/external/manifest.json`，无 sha256 | 样本许可未登记 | unknown |
| X 单位启发式与通道关键字匹配 | 规格文档自述来自参考实现，参考实现名称与版本未登记 | 未登记 | unknown |

`docs/provenance.md` 已登记本格式的全部断言，置信度均为 `unknown`：既没有可核验的公开规格或 URL，
也没有入库样本。按 `provenance.md` 规则 5，插件标记 `experimental=True`，支持矩阵 `Evidence`
列显示 `synthetic samples (experimental)`。