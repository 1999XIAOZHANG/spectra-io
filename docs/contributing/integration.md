# 集成分支与 patch 应用

格式实现由交付方在各自环境完成，通过共享目录交付 patch；架构师在
`release/<version>` 上统一应用、解决冲突、重新生成文档并跑全量验证。

## 应用顺序

1. 纯 diff（`*.patch`）：`git apply --3way --binary <patch>`，然后按批次语义提交。
2. mbox（`*.mbox`）：`git am --3way --keep-cr <mbox>`。
3. 发布清理 patch 必须最后应用，并确认 `docs/research`、`docs/testing`、
   `tools/acceptance` 不在最终树。

**`--keep-cr` 是硬要求。** `tests/corpus/public/samples/**` 下的真实样本按字节校验
sha256；默认的 `git am` 会把 CRLF 规范化为 LF，造成 corpus 校验假失败。导出
`integrated.patch` 时 `git format-patch` 会保留原始行尾，应用方同样必须用
`git am --3way --keep-cr`（或 `git apply`，它不改行尾）。

`*.patch` 也建议在 `git apply` 前确认 `.gitattributes` 已把 corpus 标成
`-text -diff`，避免 `text=auto` 在 checkout 阶段改写文件。

## 冲突处理

- 以“保留双方语义”为准：新功能、P0 修复、发布清理都不能丢。
- 行为优先级：已发布版本的行为 > 新批次的扩展 > 文档措辞。
- 解决后重跑 default / `--all-extras` / `-m oracle` / ruff / `check_clean.py`，
  并在集成报告里记录冲突文件与解决方式。

## 验证与交付

```bash
uv sync --all-packages
uv run pytest -q
uv run --all-extras pytest -q
uv run pytest -q -m oracle
uv run ruff check . && uv run ruff format --check .
uv run python tools/release/check_clean.py
uv build --all-packages --out-dir dist
uvx twine check --strict dist/*
```

通过后导出 `integrated.patch`、`commits.txt`、`diffstat.txt`、`head.txt`，不 merge
`main`、不 tag、不 push，除非发布负责人明确要求。
