# Thermo Fisher OMNIC

Format key: `thermo-omnic` · Plugin: `spectra-io-thermo-omnic` · Status: **implemented (.spa/.spg/.srs/.srsx)** · 验证：仅合成样本（L1）

## 文件家族

| 扩展名 | 含义 | 状态 |
|---|---|---|
| `.spa` | 单条光谱 | **已实现** |
| `.spg` | 光谱组 | **已实现** |
| `.srs` | 时间序列 | **已实现** |
| `.srsx` | 时间序列（较新的写法） | **已实现**（与 `.srs` 共用签名与载荷） |

`.srsx` 没有观察到独立签名，因此按 `Spectral Exte File` 签名识别、按 `.srs` 布局读取；
它新增的导航数组（`ORGN`/`WMAP`）不解码。`.srsx` 暂不写进 `plugin.extensions`，
但签名证据足以让注册表选中本插件。

## 容器判定（内容优先）

容器由签名与目录内容决定，扩展名只用于事后对照：

| 内容 | `omnic.container` | 接受的扩展名 |
|---|---|---|
| `Spectral Data File` + 1 个谱头 | `spa` | `.spa` |
| `Spectral Data File` + 多个谱头 | `spg` | `.spg` |
| `Spectral Exte File` | `series` | `.srs`、`.srsx` |

metadata 固定写入：

- `omnic.container`：`spa` / `spg` / `series`；
- `omnic.extension`：实际后缀；
- `omnic.extension_matches_content`：后缀是否属于该容器；
- 不匹配时另写 `omnic.extension_mismatch`（`suffix` / `container` / `expected_suffixes`），
  只报告，不重命名、不换读取路径。

序列容器另写 `omnic.series_variant`（`srs` / `srsx`）；`.srsx` 还写
`omnic.navigation_axis_decoded = False`。

## .spa 结构

```
[0..18)   "Spectral Data File\r\n"
[30..286) 原始文件名（NUL 填充）
[294..296) 键表条目数 u16
[296..300) 采集时间戳 u32（自 1899-12-31 起的秒数）
[304..)   键表：每条 16 字节
```

键表条目：`+0` 键码 u8、`+2` 载荷偏移 u32、`+6` 载荷长度 u32。

## 键码

| 键 | 含义 |
|---|---|
| 2 | 谱头位置 |
| 3 | 强度数据（float32 数组） |
| 4 | 用户自定义注释 |
| 27 | History 文本 |
| 82 | Experiment Information |
| 102 / 103 | 样品 / 背景干涉图 |
| 107 | 谱标题 + 时间戳（.spg） |
| 0 | 目录结束 |

## 谱头字段

| 偏移 | 类型 | 字段 |
|---|---|---|
| +4 | u32 | nx（点数） |
| +8 | u8 | X 单位码（1=波数, 3=nm, 4=µm, 32=拉曼位移） |
| +12 | u8 | 数据单位码（17=吸光度, 16=透过率, 11=反射率, 31=拉曼强度…） |
| +16 | f32 | first_x |
| +20 | f32 | last_x |
| +28 | u32 | 扫描点数 |
| +32 | u32 | ZPD |
| +36 | u32 | 扫描次数 |
| +52 | u32 | 背景扫描次数 |
| +68 | u32 | 采集时长（1/100 s） |
| +80 | f32 | 参考频率 |
| +188 | f32 | 光速 |
| +208 | 文本 | 处理历史（NUL 结尾） |

## 坐标轴

`.spa/.spg/.srs` 里**没有显式 X 数组**，用 `linspace(first_x, last_x, nx)` 重建。
OMNIC 通常是**递减**波数（实测 6000.04 → 649.90），我们规范为升序并记录 `x.reversed`。

## 已知缺口

- `.spa/.spg/.srs` 已接入注册表：插件同时声明三种扩展名与两种文件签名
  （`Spectral Data File` / `Spectral Exte File`）。
- `.spa` 目录中的 key 102/103（样品/背景干涉图）会作为额外 `Signal` 暴露：
  样品干涉图 `role="interferogram"`、`name="sample"`；背景干涉图 `role="background"`、
  `name="background"`。长度为 0 或不足 4 字节的块直接忽略。
- `.spg` 的多个谱头堆叠成一条 `(x, series)` 信号；`.srs` 的序列同样堆叠，
  `series` 轴单位是分钟。两者主信号 `role` 都是 `sample`。
- 谱头 +0 的 u32 实测为 3，含义未知。
- `.srsx` 的独立签名、导航轴数值、子文件注释仍未验证；当前按 `.srs` 布局读取。
- 扩展名与内容不一致时只写 `omnic.extension_mismatch`，不做纠正。
