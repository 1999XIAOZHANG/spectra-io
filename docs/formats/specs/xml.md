# SPECS SpecsLab 2 XML（`.xml`）

## 状态

- 插件：`spectra-io-specs-xml`
- 格式键：`specs-xml`（入口点 `specs_xml`）
- 扩展名：`.xml`（仅作提示，检测靠内容三元组）
- 读：SpecsLab 2 通过 CORBA XMLSerializer2 写出的 XPS 区域数据，每个区域一条 Signal
- 写：不支持（`writer=None`）
- 验证：仅合成样本（`tools/fixtures-gen/src/fixtures_gen/specs_xml.py`），插件声明 `experimental=True`；
  另外用公开示例文件做过本地手工对拍（不入库、不作为验收依据）

范围只有 SpecsLab 2 的 XML。`.sle`（SpecsLabProdigy 二进制）与 `.xy`（Prodigy 的 XY 导出）
本批次不做，也不注册 rejection。

## 检测

| 项 | 取值 |
|---|---|
| `magic` | `()`，没有格式魔数 |
| `detector` | `detect(head, suffix)`，要求三个标记全部命中，`suffix` 不参与判定 |
| 三元组 | `<?xml` + `XMLSerializer2` + `specs.de` |
| `container` | 无 |
| `priority` | `PRIORITY_VENDOR_DETECTOR` = 20 |
| 扩展名 | `.xml` |

三个标记的来源：`<?xml` 是 XML 声明；`XMLSerializer2` 出现在文档开头的注释里
（`<!-- CORBA XML document created by XMLSerializer2 1.6 ... -->`）；`specs.de` 出现在序列化
结构的 `type_id` 属性里（`IDL:specs.de/Serializer/RegionGroup:1.0`）。命名空间不是稳定判据，
所以插件不用 `xmlns`、也不用 `root.tag == "ENTRY"` 做判定（真实文件的根元素是 `<any>`）。

注释与 DOCTYPE 内联子集占了文件开头近 4 kB，第一处 `specs.de` 在示例文件里位于偏移 3963，
因此三元组必须全部落在 `spectra_io.sniff.HEAD_BYTES`（默认 64 KiB）之内才会命中；
窗口与边界见「已知缺口」。

`.xml` 由三个插件共用，探测器命中得 5000 分，扩展名 100 分，所以内容永远压过扩展名：

| 文件 | 命中 | 结果 |
|---|---|---|
| SpecsLab 2 文档 | `specs-xml` 5000 | `specs-xml` |
| FGI sidecar | `fgi-hdf5-xml` 5000（需 `.xml` 后缀 + 两个标记） | `fgi-hdf5-xml` |
| Horiba LabSpec 文本 | `horiba-labspec` 5000（`.txt`/`.dat`） | `horiba-labspec` |
| 其它 XML | 只有扩展名命中 | 扩展名同分时按 priority/名称落到 `fgi-hdf5-xml`，不会被 `specs-xml` 认领 |

互斥用例在 `tests/conformance/test_specs_xml_detection.py`。

## 结构

文件不是厂商 schema，而是 CORBA 序列化后的**值树**：元素名是类型名，语义靠属性。

```
<?xml version="1.0"?>
<!-- CORBA XML document created by XMLSerializer2 1.6 ..., from SL 2.81-r39274 ... -->
<!DOCTYPE any [ ...ATTLIST... ]>
<any version="1.6">                        根元素，属性的 version 是序列化器版本
  <sequence length="1" type_name="RegionGroupSeq">
    <struct type_name="RegionGroup">
      <string name="name">PBTTT</string>                区域组名
      <sequence name="regions" length="3">
        <struct type_name="RegionData">
          <string name="name">1 Survey</string>         区域名
          <struct name="region" type_name="RegionDef">  扫描参数
          <ulong name="mcd_head">8</ulong>              通道块前导填充点数
          <ulong name="mcd_tail">7</ulong>              通道块尾部填充点数
          <struct name="analyzer_info">…</struct>       分析器名、detector 列表
          <struct name="source_info">…</struct>         激发源与能量
          <sequence name="cycles" length="1">
            <struct type_name="Cycle">
              <sequence name="scans" length="10">
                <struct type_name="ScanData">
                  <sequence name="counts" length="7090">
                    <ulong type_name="Counts">30</ulong> …
          <sequence name="transmission" length="1403">…</sequence>
```

- 值元素标签：`ulong`、`double`、`string`、`boolean`、`enum`、`any`；`any` 包一个具体类型的子元素。
- `sequence`/`array` 是列表；`struct` 是记录，字段名取子元素的 `name` 属性。
- 一个元素内可以有多个以空白分隔的数字（`<double>1.0 1.2 1.4</double>`），读取时展平。
- `type_name` / `type_id` 标明结构类型；老版本可能不写 `type_name`，此时区域组/区域身份落在
  `name` 字段文本里，形如 `RegionGroup_1`、`RegionData_1 Survey`（前缀形式，插件同样识别）。

## 映射

1. **区域发现**：遍历解码后的字典树，`type_name == "RegionData"` 或 `name` 文本以
   `RegionData_` 开头的记录即一个区域；包含它的最近一个 `type_name == "RegionGroup"`（或
   `name` 以 `RegionGroup_` 开头）的记录是它的区域组。没有组的区域也接受，组名记为 `""`。
2. **排序**：区域按 `(组名, 区域名)` 的自然序（数字段按数值比较）排序，主 Signal 取第一条。
   文件内出现顺序不稳定时输出仍然确定；重名区域追加组名或序号。
3. **计数合并**：`cycles` → `scans` → `counts` 全部取回；点数不同的 scan 少数派被丢弃并记在
   `scans_skipped`。保留的 scan 逐点求和（同一区域的多遍扫描视为累加）。
4. **多通道反交织**：`RegionDef.values_per_curve × curves_per_scan` 是每 scan 的点数。
   原始 counts 长度等于 `通道数 × (点数 + mcd_head + mcd_tail)` 时，按步长 `通道数` 取每个通道的
   块，去掉首尾填充后逐点相加；`analyzer_info.detectors` 的个数用于交叉校验。
   长度等于点数时视为单通道，直接使用。
5. **能量轴**：文件不存轴，由扫描参数重建（单位 eV）：
   - 有 `excitation_energy` 与 `kinetic_energy`：`BEᵢ = excitation_energy − kinetic_energy + kinetic_energy_base + 1 − i·scan_delta`，
     `axis_kind="binding_energy"`；
   - 只有 `kinetic_energy`：`KEᵢ = kinetic_energy + kinetic_energy_base + i·scan_delta`，`axis_kind="kinetic_energy"`；
   - 没有 `scan_delta`：退回 `0..n-1` 的索引轴，`axis_kind="index"`，单位 `None`。
6. **方向**：结合能轴由高到低写入，读取后**反转为升序**，`metadata["specs.axis_reversed"]=True`。
7. **角色**：每个区域一条 Signal，`role="sample"`，`dims=("x",)`，`name=区域名`。

### `+1 eV` 偏移

`BE₀ = excitation_energy − kinetic_energy + kinetic_energy_base + 1`。这个 `1 eV` 来自参考实现，
并用物理边界验证过：示例文件的 survey 是 1403 点、步长 0.5 eV、`excitation 1253.6`、
`kinetic 553.6`，带 `+1` 时轴正好从 701 eV 走到 0 eV；不带时末点会落到 −1 eV。
因此它是分析器能量标尺与首通道中心的固定偏移，不是随机常数。物理含义仍属「reported」，见
「已知缺口」。

## metadata

| 键 | 内容 |
|---|---|
| `specs.region_count` | Signal 数 |
| `specs.region_groups` | 出现过的区域组名（去重、保序） |
| `specs.regions` | 逐区域记录列表，见下 |
| `specs.serializer_version` | 注释里的 `XMLSerializer2` 版本（如 `1.6`） |
| `specs.specslab_version` | 注释里的 `SL` 版本（如 `2.81-r39274`） |
| `specs.axis_kind` / `specs.axis_unit` | 主 Signal 的轴类型与单位；各区域不一致时 `mixed` |
| `specs.axis_reversed` | 主 Signal 是否因升序要求被反转 |
| `specs.document_element` | 根元素名（真实文件是 `any`） |
| `specs.synthetic_only` | 恒为 `True`：只验证过合成样本 |
| `x.unit` | 轴单位 |

`specs.regions[i]` 逐区域记录：`name`、`group`、`n_points`、`axis_kind`、`axis_reversed`、
`scan_mode`、`excitation_energy`、`kinetic_energy`、`kinetic_energy_base`、`scan_delta`、
`dwell_time`、`pass_energy`、`effective_workfunction`、`curves_per_scan`、`values_per_curve`、
`scans_used`、`scans_skipped`、`detector_channels`、`mcd_head`、`mcd_tail`、`analysis_method`、
`analyzer`、`analyzer_lens`、`analyzer_slit`、`excitation_source`（名称与激发能量列表）、
`transmission_points`（`transmission` 序列的点数，内容不入 Signal）。

## 已知缺口

- **检测窗口**：1.5.0 起核心探测窗口为 `HEAD_BYTES`（默认 64 KiB，可用
  `SPECTRA_IO_HEAD_BYTES` 覆盖，上限 1 MiB），三元组落在窗口内即命中；
  `tests/conformance/test_detection_window.py` 用 8 KiB 注释填充把首个
  `specs.de` 推到 4 KiB 之后，锁定该回归。仍有两个边界：① 三元组超窗时只剩
  `.xml` 扩展名这一条弱证据，若同时注册了别的 `.xml` 插件，可能按 priority 被
  它们认领（不是“未知格式”）；② 探测窗口是前缀读，不做全文搜索，超窗即不命中。
- **`+1 eV` 偏移**只由一份参考实现与一个公开示例支撑，没有多台仪器验证。
- **多通道反交织**的布局（按通道步长取值、首尾填充也按通道交错）来自同一参考实现，只用合成样本
  与一个公开示例验证过；`curves_per_scan > 1` 的分段拼接没有样本覆盖。
- **多遍扫描求和**：逐 scan / 逐 cycle 的原始数据不再保留，只给合计值与 `scans_used`；需要逐遍
  数据时应先导出为表格。
- **`compact_cycles`**（压缩后的 cycle 编码）明确拒绝并报 `FormatError`，不做半读。
- **`y_curves` / `xy_curves`**（文件内自带的曲线导出）忽略；只读 `counts`。
- **其它结构**：`array`、`union`、`typecode`、`objectref` 未专门实现，按「有子元素当 struct、只有
  文本当字符串」的宽松规则处理，未知字段忽略而不报错。
- **`.sle` 与 `.xy`** 不做，也不注册 rejection：`.sle` 会落到「未知格式」，`.xy` 归通用表格。
- **真实样本**：没有可入库的厂商样本，也没有与 `pynxtools-xps` 的自动化对拍；L2 验证仍待做。

## 来源与许可

参考实现 `pynxtools-xps` 是 **Apache-2.0**（轨道 A：可直接借鉴，保留 attribution）。本插件没有复制
它的代码：只提取了检测三元组、值树编码、区域/区域组的字段名与 counts 布局等格式事实，解析器是
本仓库自己的实现（通用值树解码 + 区域发现 + 独立的反交织与轴重建）。

| 事实 | 来源 | 许可 | 日期 | 置信度 |
|---|---|---|---|---|
| 检测三元组 `<?xml` + `XMLSerializer2` + `specs.de`（读 5120 字节） | `pynxtools-xps` 解析器 `src/pynxtools_xps/parsers/specs/xml/parser.py`，main = `03c2178bb6655303c8bf345ef8f10eb8bfb438bd` | Apache-2.0 | 2026-12-19 | verified（示例文件命中） |
| SpecsLab 2 XML 支持版本 ≥ 4.63 | `pynxtools-xps` 文档 `docs/reference/specs.md` | Apache-2.0 | 2026-12-19 | reported |
| 根元素是 `<any version="…">`，`<?xml` 后是含 `XMLSerializer2` 与 `SL` 版本的注释，随后是 DOCTYPE 内联子集 | 公开示例 `examples/specs/xml/In-situ_PBTTT_XPS_SPECS.xml` 实测（仅本地读取，未入库） | 仓库 Apache-2.0，样本权利独立 | 2026-12-19 | verified（单文件） |
| 值元素标签 `sequence`/`struct`/`ulong`/`double`/`string`/`boolean`/`enum`/`any`，字段名在 `name` 属性，类型在 `type_name`/`type_id` | 同上 + `pynxtools-xps` 解析器的类型分派 | Apache-2.0 | 2026-12-19 | verified |
| 区域组 `RegionGroup`、区域 `RegionData`：`name`、`regions`；区域含 `region`(RegionDef)、`mcd_head`/`mcd_tail`、`analyzer_info`、`source_info`、`cycles`、`transmission` | 示例文件实测 | 同上 | 2026-12-19 | verified |
| 扫描参数：`values_per_curve`、`curves_per_scan`、`scan_delta`、`excitation_energy`、`kinetic_energy`、`kinetic_energy_base`、`dwell_time`、`pass_energy`、`scan_mode/name` | 示例文件实测 + 参考实现字段名 | 同上 | 2026-12-19 | verified |
| counts 按通道步长交错，通道块首尾各有 `mcd_head`/`mcd_tail` 个填充点；`length = 通道数 × (点数 + head + tail)` | 示例文件实测（7090 = 5 × (1403 + 8 + 7)）+ 参考实现的通道切片 | 同上 | 2026-12-19 | verified |
| 结合能轴 `BE₀ = excitation − kinetic + kinetic_base + 1`，逐点减 `scan_delta` | 参考实现 | Apache-2.0 | 2026-12-19 | reported（合成样本 + 一个示例文件自洽） |
| 老版本用 `RegionGroup_*` / `RegionData_*` 前缀写在 `name` 字段里 | 参考实现的路径拼装规则 | Apache-2.0 | 2026-12-19 | reported（无样本） |

合成样本由 `tools/fixtures-gen/src/fixtures_gen/specs_xml.py` 生成，确定性、无时间戳，可入库。
公开示例文件只在本地用于结构核对，未复制进仓库。
