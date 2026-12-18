# Public corpus

这里只放**允许再分发**的公开语料。提交文件前先确认：

1. 许可属于 CC0-1.0、CC-BY-3.0/4.0、MIT、BSD-2/3-Clause、Apache-2.0 之一；
2. 在 `PROVENANCE.json` 增加一条记录（`path` / `source` / `license` / `sha256` / `attribution`）；
3. 运行 `uv run pytest tests/conformance/test_corpus_provenance.py -q`。

不确定许可、只有“免费下载”字样、或来自 GPL/AGPL 仓库的样本，走 `../external/`，
只登记 manifest，不提交文件。
