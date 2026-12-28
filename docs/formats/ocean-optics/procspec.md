# Ocean Optics / OceanView `.ProcSpec` 二进制档案

## 状态

- 插件：`spectra-io-ocean-optics-procspec`
- 格式键：`ocean-optics-procspec`
- 扩展名：`.procspec`
- 读：ZIP 档案中的 `ps_*.xml` 光谱数组、版本成员与可选 SHA-512 签名
- 写：不支持
- 验证：外部语料；真实文件只在 `tests/corpus/external/manifest.json` 登记来源与 sha256，载荷不入库（GPL(>=2)，不能入库），该真实文件还暴露了一个读取缺口。

## 检测

- 扩展名必须是 `.procspec`。
- ZIP 本地文件头（`PK\x03\x04`）/ 空档案头（`PK\x05\x06`）是**容器事实**，没有写进 `magic`；
  detector 把它与 OceanView 固定的成员名组合：出现 `OOIVersion.txt`，或同时出现 `ps_` 与 `.xml`。
- 其它 ZIP（例如 Excel、Allotrope ADF）不会命中。

## 容器与 XML 结构

- 档案成员：
  - `ps_<name>.xml`：光谱数组与采集元数据；
  - `OOIVersion.txt`：OceanView 版本字符串；
  - `OOISignatures.xml`（可选）：`fileName`、`hashAlgorithm`、`hashValue`。
- `ps_*.xml` 中的数组：
  - `<channelWavelengths>`：波长轴，单位 nm；
  - `<sourceSpectra><pixelValues>`：原始样品通道；
  - `<darkSpectrum><pixelValues>`：暗参考；
  - `<referenceSpectrum><pixelValues>`：白参考；
  - `<processedPixels>`：处理后光谱。
- 处理后信号的类型由 XML 里的核心处理器名决定：
  `Transmission*` → 透过率（%），`Reflection*` → 反射率（%），`Absorbance*` → 吸光度（AU），
  其余记为 `processed`（类型 `unknown`）。
- 签名校验：对 `ps_*.xml` 的原始字节做 SHA-512，与 `OOISignatures.xml` 的 `hashValue` 比较；
  结果写入 `ocean_optics.signature_status`（`valid` / `mismatch` / `missing` / `missing_hash` /
  `file_mismatch` / `unsupported_algorithm`）。

## 角色映射

| XML 数组 | Dataset Signal |
|---|---|
| `processedPixels` | 主信号，`name` 由处理器决定 |
| `sourceSpectra/pixelValues` | `role="sample"`，`name="sample"` |
| `referenceSpectrum/pixelValues` | `role="reference"`，`name="white_reference"` |
| `darkSpectrum/pixelValues` | `role="background"`，`name="dark_reference"` |

## 已知缺口

- 只支持 ZIP 形式的 `.ProcSpec`；Ocean Optics 的 ASCII 导出（`SpectraSuite Data File`、
  `Jaz Data File` 等）不在本插件范围。
- 档案里其余成员（图像、方法、签名之外的历史）不解析。
- 数组长度不一致时按轴长度截断；短于轴长度直接报错。
- 签名使用 SHA-512 之外的算法时只记录状态，不验证。
- 真实文件未交叉验证。
