# Corpus

`tests/corpus/` 是**非合成样本**的入口。默认测试仍然只依赖
`tools/fixtures-gen` 生成的合成样本；这里的语料用来补齐真实世界的字节布局。

## 验证级别

级别属于**格式**，不是属于文件。每个格式键的当前级别记录在
[docs/formats/evidence.json](../../docs/formats/evidence.json)，由
`tests/conformance/test_corpus_evidence.py` 与这里的字节、清单互相校验。

| 级别 | 判据 | 当前 |
|---|---|---|
| **L1** | 只有合成样本（`tools/fixtures-gen` 生成，或测试里手写的字节）；没有任何真实世界字节 | 63 个格式 |
| **L2** | 至少一条**许可允许再分发**的真实文件已入库，且在 `PROVENANCE.json` 里带 `format`、`kind` 与 `expect`；`test_corpus_l2.py` 对点数、轴端点、单位、数值和、role 逐项断言 | 5 个格式 |
| **L3** | 在 L2 之上同时满足：① 同一格式至少两条不同来源的真实文件，或与厂商软件／论文数值独立对拍；② 异常路径（截断、明确拒绝、降序轴、缺单位）有真实文件覆盖；③ 默认 `read_dataset` 路由命中该插件，没有 xfail 兜着 | 0 个格式 |

两条判据上的说明：

- **L2 不等于路由正确。** 真实文件被默认 `read_dataset` 误判，是探测器缺口，  用 `test_corpus_routing.py` 的 strict xfail 单独记录，不因此降级 reader 已经
  通过的 L2 断言；反过来，路由命中也不能替代 L2 断言。
- **可选依赖缺失时的 L2 会 skip。** 例如 NetCDF-4 样本需要 `h5py`。这类格式在
  `PROVENANCE.json` 的 `notes` 里写明依赖；`docs/capabilities.md` 的"真实样本"
  标记指的就是这条断言在装齐 extras 的 CI 分支上必跑。

表格之外还有两个中间态，都不算 L2，但也不是"只有合成样本"：

- `external`：真实文件只在 `external/manifest.json` 登记，载荷不入库；
- `known-gap`：真实文件已入库，但当前读取器明确拒绝。

## 两层通道

| 目录 | 是否提交载荷 | 用途 |
|---|---|---|
| `public/` | 是 | 许可允许再分发的公开语料（CC0 / CC-BY / MIT / BSD / Apache-2.0） |
| `external/` | 否，只提交 `manifest.json` | 不能入库、但需要记录来源与校验值的样本 |

厂商私有文件、GPL/AGPL/EPL 代码附带的样本、来源不明的文件，仍然**一律不入库**。
完整规则见 [fixtures-policy.md](../../docs/contributing/fixtures-policy.md)。

`external/` 里的条目**不构成 L2**：载荷不在仓库里，任何人随时可以按清单取回，
所以它的级别记为 `external`，而不是"已验证"。

## public/

每个文件必须在 [public/PROVENANCE.json](public/PROVENANCE.json) 里有一条记录：

```json
{
  "path": "samples/raman-open-database/2100051.rod",
  "format": "raman-open-database",
  "kind": "standalone",
  "source": "https://solsa.crystallography.net/rod/2100051.rod",
  "license": "CC0-1.0",
  "sha256": "d46833d23843c8ae18ed63a28ed24f6c66316d228be85a7d7abb3906bc377e89",
  "attribution": "Raman Open Database entry 2100051; Missen et al., Acta Cryst. B74 (2018), doi:10.1107/S205252061701647X"
}
```

要求：

- `path` 是相对 `public/` 的 POSIX 路径，不能逃出目录；
- `format` 是已注册的格式键，测试会用注册表核对；
- `source` 写来源 URL 或"作者自建合成"，不能只写"网上找到"；
- `license` 必须在允许列表内；
- `sha256` 是文件字节的小写十六进制摘要，改一个字节就必须更新；
- `attribution` 是再分发时必须保留的署名文本；
- `kind` 说明这条记录在语料里扮演什么角色：

| `kind` | 含义 | 允许的附加字段 |
|---|---|---|
| `standalone` | 独立文件，一条记录就是一个完整样本 | `expect` / `expect_error` |
| `dataset-entry` | 目录型数据集的入口文件（如 Bruker TopSpin 的 `acqus`） | `dataset` + `expect` / `expect_error` |
| `dataset-member` | 同一目录数据集里的其它文件，不单独断言 | `dataset` |
| `known-gap` | 真实但当前读不了的文件，用于固定缺口 | `expect_error` |

目录型数据集的每个文件各一条记录：只有入口文件带 `expect`，其余标
`dataset-member` 并用 `dataset` 指回同一个目录，这样单个成员也有来源、
许可与哈希，又不会被重复计数成两个 L2 样本。

`expect` 字段见 [test_corpus_l2.py](../../tests/conformance/test_corpus_l2.py)：
`n_signals`、`dims`、`points`、`n_series`、`axis_unit`、`axis_first`、
`axis_last`、`y_sum`、`roles`、`metadata`。

`expect` 的数值必须来自实际读取，不允许手抄或推算。

`public/` 只收真实／公开语料。仓库自检用的合成两列样例已经移出到
`tests/fixtures/two-column-cc0.csv`，不再计入语料。

## external/

只允许 [external/manifest.json](external/manifest.json)，字段与 public 相同，另可加
`format` / `url` / `retrieved` / `blocker` / `notes`。`blocker` 说明为什么还不能入库
（`license`、`payload-size`、`read-gap` 等）；`format` 必须是已注册的格式键，
所以还没有插件键的候选格式先记在
[docs/testing/sample-gap-matrix.md](../../docs/testing/sample-gap-matrix.md)。
载荷文件不得出现在该目录；本地需要时按 manifest 自行获取，测试只校验清单结构。

## 真实但读不了的文件

`samples/known-gap/` 放"真实但当前读不了"的文件：它们证明缺口存在，不计入 L2，
对应格式在 `docs/formats/evidence.json` 里记为 `known-gap`。修复 reader 之后，
把记录改成 `standalone` + `expect`，再把 evidence 升级成 `real-l2`。

不允许为了让测试变绿而放宽 `expect`、删掉 `known-gap`，或者顺手改 reader。

## 校验

```bash
uv run pytest tests/conformance/test_corpus_provenance.py -q
uv run pytest tests/conformance/test_corpus_l2.py -q
uv run pytest tests/conformance/test_corpus_evidence.py -q
uv run pytest tests/conformance/test_corpus_routing.py -q -rxX
```

- `test_corpus_provenance.py`：每个公开文件都有且只有一条记录、路径不越界、许可在
  允许列表内、sha256 与文件一致、`kind` 字段与附加字段自洽、`format` 已注册、
  external 目录没有载荷。
- `test_corpus_l2.py`：真实样本的 `expect` / `expect_error` 与读取结果一致。
- `test_corpus_evidence.py`：`docs/formats/evidence.json` 覆盖每个已注册格式键，
  且 `real-l2` / `known-gap` / `external` 三类与语料、清单逐条对应；生成的
  `docs/formats/README.md` 的 `Evidence` 列与该文件一致。
- `test_corpus_routing.py`：真实文件被默认 `read_dataset` 误判的路由缺口，以 `xfail`
  固定；修好后会报 `XPASS`，届时删除标记。

级别判定以本文件的表格为准；每个格式的具体级别以
`docs/formats/evidence.json` 为准。
