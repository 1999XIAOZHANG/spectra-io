# Horiba LabSpec 6 `.l6m` 二进制拉曼面扫

## 状态

- 插件：`spectra-io-horiba-l6m`
- 格式键：`horiba-l6m`
- 扩展名：`.l6m`
- 读：一种观测到的 LabSpec 6 面扫布局（光谱轴 + 强度矩阵 + 二维空间轴）
- 写：不支持
- 验证：合成样本；真实 `.l6m` 文件尚未交叉验证

## 检测

- 文件以 ASCII 签名 `LabSpec6` 开头（写入 `magic`），且扩展名为 `.l6m`。
- 单光谱 `.l6s` 由 `spectra-io-horiba-labspec` 读取；其他 LabSpec 6 布局与校准文件不在本插件范围。

## 容器结构

容器是一串带标签的浮点块，没有全局目录：

| 标签 | 字节 | 含义 |
|---|---|---|
| 类型标签 | `typm\x01\x00\x00\x00` + 名称 + `\x00` | 命名块（`Spectr`、`Intens`、`X`、`Y`） |
| 单位标签 | `uni│\x01\x00\x00\x00` + NUL 结尾字符串 | 块的单位，位于名称后 96 字节内 |
| 计数标签 | `db d4 6c 7d` | 值个数 `u32` 位于标签起点 +12 |
| 数据标签 | `e3 74 61 6d` | `float32` 载荷位于标签起点 +16 |

读取顺序：

1. 取第一个严格单调的 `Spectr` 块作为光谱轴；
2. 取最大的、长度是轴长整数倍的 `Intens` 块作为强度矩阵，按 `(光谱点数, 面扫点)` 重排；
3. 取 `X`、`Y` 块，二者长度乘积等于面扫点数时作为空间轴，顺序为 **x 最慢、y 最快**；
4. 单位规范化：`cm-1`、`cm^-1`、`1/cm` → `cm-1`，`nm` → `nm`，`eV` → `eV`，其余原样保留。

## 角色映射

| 文件内容 | Dataset Signal |
|---|---|
| `Intens` 矩阵 | 主信号 `role="sample"`，`name="intensity"` |
| `Spectr` | `x` 轴 |
| `X`/`Y` | metadata 中的 `horiba_l6m.spatial_x` / `spatial_y` 与 `point` 轴 |

每次读取都带 `horiba_labspec6_binary_experimental` 警告，并写入 `metadata["horiba_l6m.warnings"]`。

## 已知缺口

- 只解码一种观测到的面扫布局；`.l6s` 单光谱由 `spectra-io-horiba-labspec` 负责，
  其他 LabSpec 6 布局、校准文件均不支持。
- 标签扫描依赖 ASCII 标签与固定计数/数据标签；若 LabSpec 改了块编码，会读不到块并报错。
- 空间轴只在长度乘积恰好等于面扫点数时启用；否则只给 `point` 序号，不做猜测。
- 完整元数据（激光、光栅、采集时间）未提升为类型化字段。
- 真实文件未交叉验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| `LabSpec6` 签名、`typ`/`uni`/计数/数据标签、`Spectr`/`Intens`/`X`/`Y` 语义、x 最慢 y 最快 | nirs4all-formats `docs/formats/horiba-labspec.md` 与其 l6m 读取器的结构事实（仅读事实，未复制代码） | AGPL，仅读事实 | reported |
| LabSpec 6 `.l6m` 为压缩/非压缩二进制面扫 | SPECTROview 支持的格式说明 | 公开文档 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/horiba_l6m.py` 生成；未提交厂商样本。
