# 集成分支与 Wave patch 流程

本文是 1.0.0 的集成操作规程：批次 A/B 的实现由其他工程师在各自环境完成，通过共享
目录交付 patch，由架构师在 `release/1.0.0` 上统一应用、合并目录、重新生成文档并跑全量验证。

## 分支

```bash
# 集成分支（已创建，不 push）
git switch release/1.0.0

# 每个 Wave 可选一个短分支，合并前删掉
git switch -c wave/1-text
```

- `release/1.0.0` 从 `c90d162`（批次 0）切出，验证通过前**不 push**。
- 不直接改 `main`；不在集成分支上做批次 A/B 之外的格式实现。
- `tools/oracles/` 由测试工程师维护，集成时**不要修改**。

## 输入

批次 patch 放在共享目录（路径由交付方给出）：

```
<shared>/agv2_2b8d6d394dc7bb83fa708897b87d688aa75a635f/wave1/{text,binary}/
```

| 文件 | 处理方式 |
|---|---|
| `*.patch` / `*.mbox` | `git am --3way`（保留作者与提交信息） |
| `*.diff` | `git apply --3way --index`（不创建提交） |
| `catalogue.manifest.json` | `tools/integration/merge_catalogue.py` |
| `NOTES.md` | 人工阅读，确认范围与已知缺口 |

先确认共享根：

```bash
printenv TRAE_USER_SHARED_PATH
ls -la "$TRAE_USER_SHARED_PATH"
```

## 预检

```bash
git status --short          # 必须干净
git log -1 --oneline        # 必须是预期的集成基点
uv sync --all-packages --frozen
uv run pytest -q            # 基线全绿后再收 patch
```

基线不绿时先停下，不要用新 patch 掩盖旧失败。

## 应用 patch

```bash
# 邮件格式（推荐，保留作者与说明）
git am --3way path/to/0001-*.patch

# 普通 diff，不创建提交
git apply --3way --index path/to/change.diff
git status
```

冲突处理：

1. `git am --abort` 或 `git apply --abort` 回到干净状态；
2. 逐个文件看冲突，不要用 `--ours` / `--theirs` 整文件覆盖；
3. 如果 patch 改了 `packages/core` 的 `Dataset` / `FormatPlugin` / entry-point 契约，
   或改了共享的 `ole.py` / `binary.py` / `table.py`，**停下来找架构师对齐**；
4. 解决后 `git add`，`git am --continue`；普通 diff 则重新 `git apply --3way --index`。

## 合并 catalogue

每个 Wave 应携带 `catalogue.manifest.json`：

```json
{
  "entries": [
    {
      "key": "foss-winisi",
      "name": "Foss / WinISI",
      "vendor": "Foss (NIRSystems)",
      "extensions": "native `.cal`; `.txt`, `.csv` (exports)",
      "nirs4all_status": "Supported (scoped)",
      "our_status": "implemented",
      "our_package": "spectra-io-foss-winisi",
      "priority": "done",
      "reference_doc": "nirs4all-formats docs/formats/foss-winisi.md"
    }
  ]
}
```

规则：

- `key` 是唯一键；同名 key 更新现有条目，新 key 追加到末尾；
- `our_status` 只能是 `implemented` / `planned` / `partial` / `unsupported`；
- `implemented` 必须带 `our_package`；
- `counts` 由工具重算，不手写；
- 合并后必须重新生成支持矩阵，禁止手改 `docs/formats/README.md`。

```bash
python tools/integration/merge_catalogue.py path/to/catalogue.manifest.json
python tools/support-matrix/generate.py
git diff -- docs/formats/catalogue.json docs/formats/README.md
```

`--check` 可用于确认目录是否已是最新：

```bash
python tools/integration/merge_catalogue.py --check path/to/catalogue.manifest.json
```

## 验证

```bash
uv sync --all-packages
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

要求：

- 默认环境（不装任何 extra）全绿；可选格式的路径允许 skip；
- 需要可选依赖时另跑一次带 extra 的套件，例如
  `uv run --with 'openpyxl>=3.1' pytest -q`；
- `tools/oracles/` 不参与默认测试，也不出现在 `dependencies` / `optional-dependencies`。

## uv.lock

- 锁文件只允许 pypi.org 源；不能出现内部镜像地址。
- 新增/删除依赖后重新生成：

```bash
uv lock --default-index https://pypi.org/simple
```

- 本地配置了镜像时，验证用冻结模式，避免把镜像写回锁文件：

```bash
uv sync --all-packages --frozen
```

- 提交前检查：

```bash
rg -n "mirrors\.|index-url|extra-index" uv.lock
```

有输出就说明锁文件被本地环境污染，必须用干净源重新生成后再提交。

## 完成标准

一个 Wave 只有在以下条件全部满足时才合入 `release/1.0.0`：

1. patch 已应用，工作树干净；
2. `catalogue.json` 与 `docs/formats/README.md` 已由工具重新生成；
3. `pytest`、`ruff check`、`ruff format --check` 全绿；
4. 没有新增 GPL/AGPL/EPL 依赖，`tools/oracles/` 未被改动；
5. 没有厂商样本混入；公开语料都有 `PROVENANCE.json` 记录；
6. `uv.lock` 干净，包版本与 CHANGELOG 一致。
