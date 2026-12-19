# 样本合规政策

## 三层语料

| 层 | 位置 | 提交载荷 | 默认 CI | 用途 |
|---|---|---|---|---|
| 合成样本 | `tools/fixtures-gen/` → `tests/fixtures/` | 是 | 是 | 按规格逐字节构造，确定性、可复现 |
| 公开语料 | `tests/corpus/public/` | 是 | 是 | 许可允许再分发的真实/公开样本 |
| 外部清单 | `tests/corpus/external/` | 否，只提交 `manifest.json` | 只校验清单 | 记录不能入库的样本来源与校验值 |
| 本地样本 | `tests/fixtures/local/`（gitignore） | 否 | 否 | 你自己拥有的厂商文件，本地验证 |

## 硬规则

1. **未登记不入库。** `tests/corpus/public/` 里每个文件都必须在 `PROVENANCE.json`
   有一条记录；没有记录的字节不允许提交。
2. **公开语料只接受数据许可。** 白名单：`CC0-1.0`、`CC-BY-3.0`、`CC-BY-4.0`、
   `MIT`、`BSD-2-Clause`、`BSD-3-Clause`、`Apache-2.0`。
3. **代码许可 ≠ 样本许可。** GPL/AGPL/LGPL/EPL 只覆盖代码，不会自动把仓库里的
   厂商样本变成可再分发；反过来，MIT 代码仓库里的样本也不一定允许再分发。
4. **GPL/AGPL/EPL 仓库附带的样本**只能登记到 `external/manifest.json`，
   不提交载荷；需要时由开发者自行获取到仓库外。
5. **厂商私有文件默认不允许入库。** 即使能免费下载、即使做了裁剪或混淆，也不等于授权。
6. **公开语料必须可复核。** 每条记录包含来源、许可、sha256、署名；sha256 与文件
   字节不一致时 CI 直接失败。
7. **外部清单不得夹带载荷。** `tests/corpus/external/` 只允许 `manifest.json` 和
   说明文档；出现样本文件即失败。
8. **不要复制参考实现的代码。** 样本合规与代码许可是两条独立的红线，见
   [research/reference-projects.md](../research/reference-projects.md)。

## 公开语料（`tests/corpus/public/`）

`PROVENANCE.json` 的每条记录：

```json
{
  "path": "samples/two-column-cc0.csv",
  "source": "spectra-io contributors (synthetic, CC0 dedication)",
  "license": "CC0-1.0",
  "sha256": "661f07fc6b7f1f0f9ae738b595e4f8486ecac71ff230f107a6ee4ee74cb2660d",
  "attribution": "spectra-io contributors",
  "notes": "可选说明"
}
```

要求：

- `path` 是相对 `public/` 的 POSIX 路径，不能含 `..` 或绝对路径；
- `source` 写来源 URL 或“作者自建合成”，不能只写“网上找到”；
- `license` 必须在白名单内，且是**样本本身的许可**；
- `sha256` 是文件字节的小写十六进制摘要；
- `attribution` 是再分发时必须保留的署名文本。

新增公开语料的步骤：

1. 确认许可与署名要求，保存许可文本或链接；
2. 放入 `public/` 下的子目录，避免与合成样本混放；
3. 在 `PROVENANCE.json` 增加记录（sha256 用 `sha256sum` 计算）；
4. 运行 `uv run pytest tests/conformance/test_corpus_provenance.py -q`。

### 真实样本的额外字段（L2 证据）

只有“许可合规”还不够证明读取器在真实数据上可用。真实样本要补：

| 字段 | 用途 |
|---|---|
| `format` | 指定应由哪个插件读取，避免路由歧义掩盖 reader 结论 |
| `dataset` | 实际读取路径；Bruker TopSpin 这类目录型格式指向目录，默认等于 `path` |
| `expect` | 结构/轴/数值/元数据断言，由 `tests/conformance/test_corpus_l2.py` 校验 |
| `expect_error` | 真实文件当前的明确拒绝（如 JCAMP-DX NTUPLES），不计入 L2 |

规则：

- `expect` 的数值必须来自实际读取，不能手抄或推算；
- 目录型数据集每个文件各一条记录，只有入口文件带 `dataset` 与 `expect`；
- 读不了的真实文件放 `public/samples/known-gap/` 或 `external/`，**不要**为了过测试
  放松断言，也不要顺手改 reader；
- 等级变更要同步 `tools/corpus/sample-gap.json` 并重跑
  `python tools/corpus/gap_matrix.py`，`test_sample_gap.py` 会检查 L2 声明是否有入库证据。

验收口径（L1/L1+/L2/L3 定义与 L2/L3 清单）见
[testing/sample-roadmap.md](../testing/sample-roadmap.md)。

## 外部清单（`tests/corpus/external/`）

只放 `manifest.json`，字段与公开语料相同，另可加 `url`、`retrieved`、`blocker`、
`notes`：

```json
{
  "path": "vendor/sample.spc",
  "source": "https://example.org/sample.spc",
  "license": "unknown",
  "sha256": "<64 位小写十六进制>",
  "attribution": "Example University",
  "url": "https://example.org/sample.spc",
  "retrieved": "2026-12-18"
}
```

`license` 记录真实情况即可（可以是 `unknown` 或 `GPL-3.0`），因为载荷不入库。
测试只检查清单结构、路径不越界、目录里没有载荷。

## 你自己有的真实文件

1. 放到 git 之外的目录（默认 `tests/fixtures/local/`，已 gitignore）；
2. 把 `SPECTRA_IO_LOCAL_FIXTURES` 指向该目录；
3. 本地样本测试会跑起来；没设环境变量时自动 skip。

```bash
export SPECTRA_IO_LOCAL_FIXTURES="$HOME/data/my-samples"
uv run pytest -m local_fixture
```

文件不会离开你的机器，而测试通过就足以证明读取器在真实数据上可用。

## 确定性

合成生成器必须可复现：固定种子、固定字段顺序、固定浮点格式，无时间戳、无主机相关
路径。重新生成的样本必须与入库版本逐字节一致，CI 会检查这一点。
