# Si-Ware / Spectro API JSON 与 CSV

## 状态

- 插件：`spectra-io-siware-api`
- 格式键：`siware-api`
- 扩展名：`.json`、`.csv`
- 读：单次测量 JSON、配套 axis-first CSV
- 写：不支持
- 验证：合成样本；真实 API 响应尚未接入

## nirs4all 行与变体

| nirs4all 变体 | 本包状态 | 说明 |
|---|---|---|
| Single-measurement JSON | 已实现（partial） | `measurement.wavelengths` + `absorbance` |
| Companion CSV stream | 已实现 | axis-first 表 + `Si-Ware` 标记 |
| 真实凭证 API 响应 / schema 漂移 | 未验证 | 需要真实响应样本 |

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
- CSV 变体要求 `Si-Ware` / `Siware` / `NeoSpectra API` / `Spectro Inc` 标记，
  否则交给通用 CSV 读取器。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `measurement.wavelengths/absorbance` 与 `predictions` 结构 | nirs4all-formats `docs/formats/siware-api.md`（只读事实） | CECILL-2.1 / AGPL-3.0 文档 | reported |
| 单位默认 `nm`、instrument/prediction 提升规则 | 同上 | 同上 | reported |
| 配套 CSV 为 axis-first 表 | 同上 | 同上 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/siware_api.py` 生成；未提交厂商文件。
