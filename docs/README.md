# Documentation

| Document | What it answers |
|---|---|
| [capabilities.md](capabilities.md) | **到底能解析哪些文件**，逐格式的覆盖范围与缺口 |
| [architecture/overview.md](architecture/overview.md) | 仓库怎么组织的，为什么这么分 |
| [architecture/data-model.md](architecture/data-model.md) | `Dataset` 是什么，插件必须返回什么 |
| [architecture/plugin-model.md](architecture/plugin-model.md) | 插件怎么注册、怎么被识别 |
| [formats/README.md](formats/README.md) | 支持矩阵（自动生成）与完整路线图 |
| [formats/catalogue.json](formats/catalogue.json) | 机器可读的格式目录与我们的实现状态 |
| [formats/](formats/) | 每种格式的字节级规格与置信度 |
| [provenance.md](provenance.md) | 每条格式断言的来源与置信度 |
| [testing/oracle-report.md](testing/oracle-report.md) | Oracle 对拍结果、批次 0 差异与修复记录 |
| [research/reference-projects.md](research/reference-projects.md) | 参考实现的调研与许可红线 |
| [research/v1.1-format-candidates.md](research/v1.1-format-candidates.md) | 1.1.0 格式候选、目录契约与批次分工 |
| [contributing/adding-a-format.md](contributing/adding-a-format.md) | 怎么写一个新格式插件 |
| [contributing/integration.md](contributing/integration.md) | 集成分支、Wave patch 应用与 catalogue 合并流程 |
| [contributing/independent-implementation.md](contributing/independent-implementation.md) | 独立实现原则：什么可参考、什么必须自己写 |
| [contributing/fixtures-policy.md](contributing/fixtures-policy.md) | 测试样本的合规政策 |

## 三条贯穿全局的规则

1. **核心不认识任何厂商。** `packages/core/` 只认 `Dataset`、魔数、扩展名；
   厂商知识一律在插件包里，插件之间互不依赖。
2. **每条格式事实都要有出处。** 偏移量、类型码、端序都写进 `docs/formats/`，
   并在 `docs/provenance.md` 登记来源与置信度。
3. **不复制别人的代码。** 可以读别人的实现来核对文件格式的客观事实，
   但实现必须自己写；默认运行时依赖只允许 numpy，可选能力走插件 extras
   （例如 Excel 的 openpyxl）。公开语料按文件登记许可，**代码许可 ≠ 样本许可**。