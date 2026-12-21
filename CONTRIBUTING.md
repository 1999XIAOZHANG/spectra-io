# 贡献指南

最有价值的贡献是**一个新格式插件**。

## 快速开始

```bash
git clone https://github.com/1999XIAOZHANG/spectra-io.git
cd spectra-io
uv sync --all-packages
uv run pytest
```

## 我们最需要的

1. **格式插件** —— 见 [docs/contributing/adding-a-format.md](docs/contributing/adding-a-format.md)。
2. **格式文档** —— 每个你依赖的偏移都要写下来，并注明出处。
3. **真实样本描述** —— 厂商样本不能入库，但结构描述（哪怕手写笔记）非常宝贵。

## 硬性规则

- 许可证只用 MIT / Apache-2.0。
- 不提交厂商样本文件，用 `tools/fixtures-gen` 的合成样本。
- 每个非常量都注明出处。
- core 保持通用，厂商知识只放插件里。
- 新插件至少要有：合成样本、断言测试、支持矩阵一行。

## 架构决策

涉及数据模型、插件边界与打包的决策记录在 [docs/architecture/](docs/architecture/)；
改变公开契约需要同步更新对应文档与 conformance 测试。

## 报告问题

请写明文件格式、产出该文件的厂商软件版本，以及最小复现步骤。