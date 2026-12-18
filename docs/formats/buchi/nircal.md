# BUCHI NIRCal `.nir`

## 状态

- 插件：`spectra-io-buchi-nircal`
- 格式键：`buchi-nircal`
- 扩展名：`.nir`
- 读：项目中的光谱块 + 文本波数轴
- 写：不支持
- 验证：合成样本；真实 NIRCal 文件尚未交叉验证

## 布局

NIRCal 是“文本头 + 二进制光谱块”的混合容器：

- 文件前两行含 `NIRCAL Project File`。
- `\nbegin\n ... \nend\n` 包围一条 float64 小端光谱。
- `\n38/{` 是光谱信息块标记；第一个是全局块，之后每个光谱一个。
- `N Values` 文本标记后面的 `1/4000.0` 行是波数轴。
- 本实现按以下顺序确定结构：
  1. 用 `begin/end` 切出候选光谱块；
  2. 统计块长度，取出现次数最多的 `len/8` 作为点数；
  3. 用 `38/{` 数量减一确定光谱数，并与可用块数取较小值；
  4. 找与点数匹配的 `N Values` 文本块，解析波数；找不到则用点序号。

## 已知缺口

- 只读取光谱与波数；样本 ID、温度、增益、响应变量、校准模型等元数据尚未解析。
- 依赖 `begin/end` 与 `38/{` 标记；不同 NIRCal 版本的压缩/加密布局可能不兼容。
- 光谱默认为小端 float64；大端文件未验证。
- 未使用真实厂商文件验证，置信度为 `reported`。

## 来源与许可

| 事实 | 来源 | 许可 | 置信度 |
|---|---|---|---|
| NIRCal 的 `begin/end`、`38/{`、`N Values` 标记与 float64 光谱 | prospectr `read_nircal`（仅读事实，不复制代码） | MIT | reported |
| NIRCal 文件用途与仪器范围 | BUCHI NIRCal 技术数据表 | 公开文档 | reported |

测试样本由 `tools/fixtures-gen/src/fixtures_gen/buchi_nircal.py` 生成；未提交厂商样本。
