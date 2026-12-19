# SVC / GER SIG ASCII 光谱

## 状态

- 插件：`spectra-io-svc-ger-sig`
- 格式键：`svc-ger-sig`
- 扩展名：`.sig`
- 读：Spectra Vista / GER 四列 ASCII 光谱
- 写：不支持
- 验证：合成样本；真实文件未验证。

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
