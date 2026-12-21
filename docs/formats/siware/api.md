# Si-Ware / Spectro API JSON 与 CSV

## 状态

- 插件：`spectra-io-siware-api`
- 格式键：`siware-api`
- 扩展名：`.json`、`.csv`
- 读：单次测量 JSON、配套 axis-first CSV
- 写：不支持
- 验证：合成样本；真实文件未验证。

## 布局

### JSON

```json
{
  "measurement": {
    "wavelength_units": "nm",
    "wavelengths": [1100.0, 1120.0],
    "absorbance": [0.15, 0.18],
    "instrument": {"vendor": "Si-Ware", "model": "NeoSpectra"},
    "predictions": {"protein": 12.4}
  }
}
```

也接受顶层直接带 `wavelengths` / `absorbance` 的对象。

### CSV

```text
# Si-Ware API companion CSV stream
Wavelength_nm,absorbance
1100.0,0.15
```

## 提取与映射

- `Dataset.x`：波长轴；单位取 `measurement.wavelength_units`，默认 `nm`。
- `Dataset.y`：absorbance 单信号。
- targets：`predictions` 中数值项，写入 `targets` 与 `target.<name>`。
- 元数据：`instrument.vendor/model/serial`、`siware.id`、`siware.timestamp`、
  `siware.operator`、`siware.temperature`、`siware.humidity`、
  `siware.gps.*`、`siware.variant`。
- 溯源：`format_name="siware-api"`。

## 已知缺口

- 只有合成样本，没有真实凭证 API 响应，无法评估 schema 漂移。
- 非数值 prediction 会被忽略。
- 嵌套 metadata 只提升常见字段，其余不保留原始 JSON。
- 不处理多测量数组或分页响应。
- CSV 变体要求 `Si-Ware API`、`Spectro Inc` 或 `NeoSpectra API` 标记，否则交给
  通用 CSV 读取器或 `spectra-io-siware-neospectra`。只写 `Si-Ware` / `Siware`
  的 axis-first 导出属于 NeoSpectra 插件，本插件不再认领，以免两个内容探测器
  同分导致 `AmbiguousFormatError`。
