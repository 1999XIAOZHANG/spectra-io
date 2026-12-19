# Microtops / AERONET MAN 太阳光度计文本导出

## 状态

- 插件：`spectra-io-microtops-sun-photometer`
- 格式键：`microtops-sun-photometer`
- 扩展名：`.txt`、`.csv`、`.lev10`、`.lev15`、`.lev20`
- 读：Microtops `AOT_<nm>` 文本、AERONET MAN `AOD_<nm>nm` 文本
- 写：不支持
- 验证：合成样本；真实文件未验证。

## 布局

### Microtops

```text
Microtops II Sun Photometer
Site: La Jolla
Operator: spectra-io
Date,Time,AOT_1020,AOT_870,AOT_675,AOT_500,AOT_440,AOT_380
2026-01-01,12:00:00,0.050000,...
```

### AERONET MAN

```text
Maritime Aerosol Network
Version 3: Level 1.5
Campaign: Okeanos
Date(dd:mm:yyyy),Time(hh:mm:ss),AOD_380nm,AOD_440nm,...,STD_380nm,...
01:01:2026,12:00:00,0.050000,...
```

## 提取与映射

- `Dataset.x`：AOT/AOD 滤光片波长，`nm`，按升序排列。
- `Dataset.y`：`(n_filters, n_records)`，每行一个观测。
- `-999` 转为 NaN。
- 元数据：`microtops.filters_nm`、`microtops.rows`（站点/日期/时间等逐行字段）、
  `microtops.variant`（`microtops-text` 或 `aeronet-man-ascii`）。
- MAN 的 `STD_<nm>nm` 保存为 `microtops.std_filters_nm` 与
  `microtops.aot_std`，不单独发出 uncertainty 信号。
- 溯源：`format_name="microtops-sun-photometer"`。

## 已知缺口

- 不做大气校正或单位换算。
- 一个 Dataset 只有一条共享轴；某行缺某个通道时只能记 NaN，不能按记录省略该波长。
- `STD` 只保留在 metadata，不是独立 uncertainty 信号。
- NetCDF 路径不在本包。
- 仅合成样本验证。
