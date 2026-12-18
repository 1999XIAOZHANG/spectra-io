# SVC / GER SIG ASCII 光谱

## 状态

- 插件：`spectra-io-svc-ger-sig`
- 格式键：`svc-ger-sig`
- 扩展名：`.sig`
- 读：Spectra Vista / GER 四列 ASCII 光谱
- 写：不支持
- 验证：合成样本；覆盖 PDA / laptop 共用头、三条信号通道

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| Acer-PDA export | 已实现 | 四列数值块 |
| Laptop-firmware export | 已实现 | 同一 `data=` 布局 |
| Matched-overlap-corrected | 部分 | 保留 `factors` 与 overlap 头字段，不重算重叠区 |
| GER 3700 PDA | 已实现 | 头字段按 key=value 统一读取 |
| HR-1024i field / resampled | 部分 | 轴范围不限，但未按固件版本分支 |
| HR-1024i firmware ≥3.0 | 未验证 | 需要更多独立样本 |

## 布局

```text
Spectra Vista SIG Data
instrument=HR-1024i
HI: 1234 (HR-1024i)
units=Radiance
factors=[1.0000, 1.0000, 1.0000]
data=
350.000	1.20000000	0.40000000	0.33333333
370.000	1.21000000	0.42000000	0.34710744
```

`data=` 之前是 `key=value` / `key: value` 头；之后必须恰好四列：波长、参考、
目标、反射率。空白分隔；制表符保留字段位置。允许显式 `NaN` 信号值。

## 提取与映射

- 三条 `Signal`，主信号是 `reflectance`：
  - `reflectance`，role `sample`
  - `target`，role `sample`
  - `reference`，role `reference`
- 共用 `x` 轴，单位 `nm`，要求严格递增。
- 元数据：原始头保存在 `svc.<key>`；`svc.radiometric_factors`、
  `svc.source_units`、`svc.instrument` 等做轻量提升。
- 溯源：`format_name="svc-ger-sig"`。

## 已知缺口

- 不解析 per-detector（Si / InGaAs1 / InGaAs2）积分时间和温度到结构化字段；
  原始字符串仍在 `svc.*`。
- 不计算 overlap 断点或重采样；只保留头里的值。
- 参考/目标通道的单位只记录 `units=` 原文，不声明 calibrated radiance。
- 非有限波长、列数错误、非递增轴会抛 `FormatError`。
- 仅合成样本验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `Spectra Vista SIG Data` 头、`data=` 标记、四列顺序 | nirs4all-formats `docs/formats/svc-ger-sig.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| `HI:` 序列号/型号行、`factors=[…]` 辐射因子 | 同上 | 同上 | reported |
| `NaN` 保留与严格递增轴要求 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/svc_ger_sig.py` 生成；未提交厂商文件。
