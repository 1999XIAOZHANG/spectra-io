# Corpus

`tests/corpus/` 是**非合成样本**的入口。默认测试仍然只依赖
`tools/fixtures-gen` 生成的合成样本；这里的语料只用于补齐真实世界的字节布局。

## 两层通道

| 目录 | 是否提交载荷 | 用途 |
|---|---|---|
| `public/` | 是 | 许可允许再分发的公开语料（CC0 / CC-BY / MIT / BSD / Apache-2.0） |
| `external/` | 否，只提交 `manifest.json` | 不能入库、但需要记录来源与校验值的样本 |

厂商私有文件、GPL/AGPL/EPL 代码附带的样本、来源不明的文件，仍然**一律不入库**。
完整规则见 [fixtures-policy.md](../../docs/contributing/fixtures-policy.md)。

## public/

每个文件必须在 [public/PROVENANCE.json](public/PROVENANCE.json) 里有一条记录：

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

- `path` 是相对 `public/` 的 POSIX 路径，不能逃出目录；
- `source` 写来源 URL 或“作者自建合成”，不能只写“网上找到”；
- `license` 必须在允许列表内；
- `sha256` 是文件字节的小写十六进制摘要，改一个字节就必须更新；
- `attribution` 是再分发时必须保留的署名文本。

真实样本还要补三个可选字段，测试会消费它们（见
[tests/conformance/test_corpus_l2.py](../conformance/test_corpus_l2.py)）：

| 字段 | 含义 |
|---|---|
| `format` | 该文件应由哪个插件读取，例如 `raman-open-database` |
| `dataset` | 实际读取路径；目录型格式（Bruker TopSpin `.d`）指向目录，默认等于 `path` |
| `expect` | L2 断言：`n_signals`、`dims`、`points`、`n_series`、`axis_unit`、`axis_first`、`axis_last`、`y_sum`、`roles`、`metadata` |
| `expect_error` | 记录一条真实文件当前的明确拒绝：`{"type": "FormatError", "contains": "..."}` |

`expect` 的数值必须来自实际读取，不允许手抄；目录型数据集每个文件各一条记录，
只有入口文件带 `dataset` 与 `expect`。

`samples/known-gap/` 放“真实但当前读不了”的文件：它们证明缺口存在，不计入 L2，
对应的格式在矩阵里仍是 L1。

## external/

只允许 [external/manifest.json](external/manifest.json)，字段与 public 相同，另可加
`format` / `url` / `retrieved` / `blocker` / `notes`。`blocker` 说明为什么还不能入库
（`license`、`payload-size`、`read-gap` 等）。载荷文件不得出现在该目录；本地需要时按
manifest 自行获取，测试只校验清单结构。

## 校验

```bash
uv run pytest tests/conformance/test_corpus_provenance.py -q
uv run pytest tests/conformance/test_corpus_l2.py -q
uv run pytest tests/conformance/test_sample_gap.py -q
uv run pytest tests/conformance/test_corpus_routing.py -q -rxX
```

- `test_corpus_provenance.py`：每个公开文件都有且只有一条记录、路径不越界、许可在
  白名单内、sha256 与文件一致、external 目录没有载荷。
- `test_corpus_l2.py`：真实样本的 `expect` / `expect_error` 与读取结果一致。
- `test_sample_gap.py`：每个插件与 catalogue 条目都有矩阵行，L2 声明必须有入库证据，
  矩阵文档不过期。
- `test_corpus_routing.py`：真实文件被默认 `read_dataset` 误判的路由缺口，以 `xfail`
  固化；修好后会报 `XPASS`，届时删除标记并升级等级。

等级定义、L2/L3 验收口径与 Top 10 样本请求见
[docs/testing/sample-roadmap.md](../../docs/testing/sample-roadmap.md)。
