# ASD FieldSpec 二进制光谱

## 状态

- 插件：`spectra-io-asd`
- 格式键：`asd`
- 扩展名：`.asd`、`.ASD`
- 读：revision 1、6、7、8，目标光谱、白参考与内嵌校准序列
- 写：不支持
- 验证：合成样本；真实文件未验证。

## 布局

- 前 3 字节：`ASD`（rev 1）或 `as2`…`as8`。
- 从偏移 3 开始是 481 字节公共头，目标光谱从偏移 484 开始。
- 公共头关键字段：
  - 157 字节注释、18 字节时间；
  - 偏移 178/179：程序版本/文件版本；
  - `channels`：通道数；
  - `channel1Wavelength`、`wavelengthStep`：轴起点与步长；
  - `dataFormat`：0=float32、1=int32、2=float64；
  - `dataType`、`integrationTime`、`instrument`、`serial`；`integrationTime` 取厂商
    枚举（8、17、34、68、…），校准头同用该枚举。
- rev ≥2：参考头（VB6 bool，true 为 `-1`；两个 double + 描述 bstr）+ 参考光谱。
- rev ≥6：20 个分类器字符串 + 依赖变量字段。
- rev ≥7：校准头（序列数 + 每序列 29 字节的 `<b 20s i h h`）+ 校准光谱。
- rev 8 的审计/签名块不解析；校准数据之后停止。

## 角色映射

| 文件内容 | Dataset Signal |
|---|---|
| 目标光谱 | `role="sample"`, `name="sample"` |
| 白参考 | `role="reference"`, `name="white_reference"` |
| 校准序列 | `role="reference"`, `name="calibration_absolute"` 等 |

## 已知缺口

- 只支持二进制 ASD；ASCII `.txt` 导出不在本插件范围。
- 独立 `.cal` 文件未接入；只解析文件内嵌校准。
- 分类器/依赖变量的内容只跳过，不写入 metadata。
- rev 8 的审计/签名块未解析。
- 轴步长为负时翻转轴与信号；其他异常轴未验证。
