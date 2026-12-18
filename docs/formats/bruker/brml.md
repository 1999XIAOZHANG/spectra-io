# Bruker AXS BRML

Format key: `bruker-brml` · Plugin: `spectra-io-bruker-brml` · Status: **experimental (synthetic samples only)**

BRML 是 Bruker AXS 粉末衍射的数据容器，不是单一字节布局。公开资料（Profex
文件格式表、GSAS-II 导入器）确认了三种子形态；本插件三种都读，且**不只认 ZIP**。

## 三种子形态

| 子形态 | 判别 | 读取方式 |
|---|---|---|
| ZIP 压缩包 | 首 4 字节 `PK\x03\x04` | 找 `**/RawDataN.xml` 成员，逐成员解析 |
| 单 XML + XML 数据容器 | 文本以 `<?xml` 或 `<RawData` 开头 | 直接解析 `Datum` 文本行 |
| 单 XML + 二进制数据容器 | 同一 XML 根，含自描述的 `BinaryData` | base64 解码为 `(x, y)` 浮点对 |

ZIP 只检查容器还不够：包内必须至少有一个 `RawData*.xml`；否则
`FormatError` 并建议导出 `.uxd` / `.xrdml`。

## ZIP 成员布局

```
Experiment0/RawData0.xml     第 1 次扫描
Experiment0/RawData1.xml     第 2 次扫描
Experiment0/InstructionContainer.xml   仪器参数，读取器忽略
```

成员按名称中的数字排序，因此 `RawData10.xml` 排在 `RawData2.xml` 之后，而不是
按字典序。

## XML 扫描形态

```xml
<RawData>
  <DataRoutes>
    <DataRoute>
      <ScanInformation VisibleName="Coupled TwoTheta/Theta"
                       MeasurementPoints="64" TimePerStepEffective="1.0">
        <ScaleAxes>
          <ScaleAxisInfo Start="10.0" Stop="11.26" Increment="0.02"/>
        </ScaleAxes>
      </ScanInformation>
      <Datum>1.0,25.0,10.000000,100,100</Datum>
      ...
    </DataRoute>
  </DataRoutes>
</RawData>
```

`Datum` 每行是逗号分隔的列：

| 列 | 含义 |
|---|---|
| 0 | 计数时间 / 时间戳 |
| 1 | 温度或保留列 |
| 2 | 2-theta（度） |
| 3 | 原始计数 |
| 4 | 计数时间归一化后的计数（可选） |

读取器优先使用第 4 列；当第 4 列缺失或在整段扫描内为常数时退回第 3 列。
这样既保留 GSAS-II 对变计数时间的处理，又不会把常数归一化列当成数据。

`MeasurementPoints` 存在即走本形态；一个 `DataRoute` 一条 `Datum`，也允许
一个文档多个 `DataRoute`，每个 `DataRoute` 生成一条 Signal。

## 静止探测器形态

没有 `MeasurementPoints` 时，用 `ScaleAxisInfo` 的 `Start` / `Stop` /
`Increment` 生成 2-theta 轴，`Datum` 只有一行，前 3 个值是元数据，计数从第 4 个
值（索引 3）开始：

```xml
<ScanInformation VisibleName="Locked Coupled">
  <ScaleAxes><ScaleAxisInfo Start="10" Stop="11.26" Increment="0.02"/></ScaleAxes>
</ScanInformation>
<Datum>25.0,0.0,10.0,100,101,102,...</Datum>
```

点数由 `Start/Stop/Increment` 与可用计数共同决定，取两者较小值，避免把尾部
其他列误当计数。

## 二进制数据容器

公开资料只说明存在「单 XML + binary data container」，没有给出可引用的字节
级规范。本读取器只接受**自描述**容器，缺少声明就拒绝，绝不猜：

```xml
<BinaryData encoding="base64" dtype="float64" endian="little"
            columns="2theta,counts">AAECAwQFBgc...</BinaryData>
```

- `encoding` 必须是 `base64`；
- `dtype` 只接受 `float32` / `float64`；
- `endian` 为 `little`（缺省）或 `big`；
- 解码后必须是 `(x, y)` 浮点对。

这套声明是本项目的合成契约；真实 Bruker 二进制容器的字段名与编码仍待样本
确认，因此插件保持 `experimental=True`。

## 输出模型

每个扫描一条 1 维 `Signal`：

```python
Signal(
    values=counts,  # float64
    dims=("x",),
    coords={"x": Axis(two_theta, unit="deg", label="2theta")},
    role="sample",
    name="Experiment0/RawData0.xml",
)
```

多扫描 = 多 Signal，不压成匿名 `series`。2-theta 递减时反转轴并记录
`metadata["x.reversed"]`。数据集级元数据：

| 键 | 含义 |
|---|---|
| `brml.container` | `zip` / `xml` / `xml-binary` |
| `brml.scan_count` | Signal 数 |
| `brml.members` | 来源成员或文件名 |
| `brml.scan.<i>.name` | `ScanInformation@VisibleName` |
| `brml.scan.<i>.time_per_step` | `TimePerStepEffective` |
| `brml.two_theta_unit` / `brml.counts_unit` | `deg` / `counts` |

## 拒绝路径

| 情况 | 行为 |
|---|---|
| 非 ZIP 且非 XML | `FormatError`，建议导出 `.uxd` / `.xrdml` |
| ZIP 内没有 `RawData*.xml` | `FormatError`，点名缺失的成员模式 |
| XML 根不是 `RawData` | `FormatError` |
| 既无 `MeasurementPoints`、`ScaleAxes`，也无 `BinaryData` | `FormatError` |
| `BinaryData` 缺 `encoding`/`dtype` 或 base64 非法 | `FormatError` |
| 点数少于 2 | `FormatError` / 跳过该扫描；全部为空时 `FormatError` |

## 嗅探

内容探测器同时接受：

- ZIP 头 + `.brml` 扩展名；
- ZIP 头 + 头部已出现 `RawData` 成员名；
- 以 `<?xml` / `<RawData` 开头且包含 `RawData` 的文本。

因此一个改名成 `.bin` 的 BRML ZIP（首个成员含 `RawData`）也能被认领；反过来，
普通 ZIP 改名 `.brml` 会被认领后在读取阶段明确报错，不会静默当成数据。

## 已知缺口

- 无真实 Bruker 样本；三种子形态均由合成 fixture 覆盖，`experimental=True`。
- 二进制容器的字段名/编码是合成契约，真实文件可能不同。
- 只读粉末扫描曲线，不做峰识别、结构精修或仪器参数还原。
- 多扫描轴不同时各自成 Signal；没有自动共轴合并。
- `InstructionContainer.xml` 中的波长、狭缝等参数未提取。

## 验收对照

| §6.7 要求 | 对应实现/测试 |
|---|---|
| 嗅探优先于扩展名 | `detect` + `test_detects_zip_and_single_xml_by_content` |
| 合成样本 + 契约测试 | `fixtures_gen.bruker_brml` + 12 个包内测试 |
| 认不出就拒绝 | `test_an_archive_without_rawdata_is_rejected`、`test_a_plain_file_is_rejected_with_a_suggestion` 等 |
| 三种子形态 | ZIP、XML 文本、XML 二进制各一组测试 |
| 多扫描 | `test_reads_every_scan_in_a_zip`、`test_reads_several_routes_from_one_document` |
