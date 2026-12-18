# Excel XLSX 光谱表

## 状态

- 插件：`spectra-io-excel`
- 格式键：`excel`
- 扩展名：`.xlsx`、`.xlsm`
- 读：活动工作表中的 x 列 + 一个或多个数值 y 列
- 写：不支持
- 可选依赖：`openpyxl>=3.1`，通过 `spectra-io-excel[xlsx]` 安装
- 验证：合成样本（stdlib 生成的最小 OOXML）

## 检测

- `.xlsx`/`.xlsm` 是 ZIP 容器，**不把 ZIP 魔数当 Excel 格式魔数**。
- detector 同时要求：
  - 后缀是 `.xlsx` 或 `.xlsm`；
  - 文件头以 `PK\x03\x04` 开头；
  - 头部包含 `[Content_Types].xml` 与 `xl/workbook.xml`。
- priority 使用 `PRIORITY_GENERIC_DETECTOR`，避免抢占更具体的格式。

## 读取规则

1. 读取活动工作表；跳过全空行。
2. 第一行作为表头；表头名识别 `wavelength`、`wavenumber`、`x`、`axis`、
   `lambda`、`nm`、`cm-1`，找不到时用第一列。
3. 其余列转 float；整列非数值则忽略；空值转 NaN。
4. 单 y 列输出 1D，多 y 列输出 2D；x 单位从表头推断。
5. metadata 记录工作表名、列名与行数。

## 已知缺口

- 只读活动工作表；多 sheet 选择尚未暴露。
- 只处理数值单元格；日期、公式缓存、合并单元格、多层次表头未处理。
- 不写 XLSX。
- `openpyxl` 缺失时抛 `MissingDependencyError`，消息包含安装命令。
- 合成样本由 stdlib zipfile 生成；真实 Excel 导出尚未交叉验证。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| OOXML 包结构、Content Types、workbook/worksheet 关系 | ECMA-376 / ISO 29500 公开标准 | 文档事实 | verified（合成样本） |
| 读取实现依赖 | openpyxl | MIT | — |

未复制 openpyxl 代码；它是可选运行时依赖。
