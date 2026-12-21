# 发布树洁净检查清单

每次发版前逐项走一遍。判定标准：外部开发者第一次打开仓库，看到的是干净、可信、
可用的开源项目，而不是中间工作现场。

检查项由 `tools/release/check_clean.py` 自动执行，CI 的 `hygiene` job 在每次 push
与 PR 上跑同一条命令；下面列出它拦什么、拦不住什么、需要人工确认什么。

```bash
python tools/release/check_clean.py            # 常规检查
python tools/release/check_clean.py --fix      # 删除缓存、日志与编辑器残留
python tools/release/check_clean.py --rules    # 列出全部规则
python tools/release/check_clean.py --strict   # warning 也当作失败
```

## 0. 补丁与 corpus 行尾

`tests/corpus/public/samples/**` 下的真实样本按字节校验 sha256，`.gitattributes`
已标为 `-text -diff`，checkout 与补丁应用都不能改写行尾。

- mbox 必须用 `git am --3way --keep-cr`；默认 `git am` 会把 CRLF 变成 LF，导致
  corpus 校验假失败。
- 纯 diff 用 `git apply --3way --binary`；`git apply` 不改行尾。
- 交付 `integrated.patch` 时在应用说明里写明 `git am --keep-cr`。

## 1. 发布边界

仓库保留：

- `README.md`、`README.zh-CN.md`、`LICENSE`、`NOTICE`、`CHANGELOG.md`、
  `SECURITY.md`、`CODE_OF_CONDUCT.md`、`CONTRIBUTING.md`
- `docs/architecture/`、`docs/formats/`、`docs/contributing/`、`docs/provenance.md`、
  `docs/capabilities.md`、`docs/release/`
- `packages/`、`tests/`（含合成样本、公开语料与外部清单）、`tools/`、`.github/`

仓库不保留：

| 类别 | 例子 | 处理 |
|---|---|---|
| 内部研究笔记 | `docs/research/` 下的调研与候选清单 | 移出仓库，结论写进 `docs/formats/` 与 `docs/provenance.md` |
| 验收快照与报告 | `docs/testing/`、`tools/acceptance/`、`*checklist.md`（版本专用） | 移出仓库，改放共享目录或 CI artifact |
| 批次补丁 | `*.patch`、`*.diff`、`*.mbox` | 走 PR；不要提交补丁文件 |
| 团队流程与协作记录 | 集成分支规程、共享目录路径、Agent/角色分工 | 移出仓库 |
| 交付清单 | 内部 `manifest.json` | 只有 `tests/corpus/external/manifest.json` 允许存在 |
| 本地环境与缓存 | `.venv/`、`__pycache__/`、`.pytest_cache/` | gitignore，必要时 `--fix` |
| 编辑器与个人文件 | `.idea/`、`.vscode/`、`.DS_Store` | gitignore，必要时 `--fix` |
| 日志与临时文件 | `*.log`、`*.tmp`、`*.bak` | 删除 |
| 密钥与凭据 | `.env`、`*.pem`、`*.key`、token | 立即撤销并轮换，见第 4 节 |

## 2. 自动检查项

| 规则 | 拦什么 | 失败后怎么做 |
|---|---|---|
| `path` | 上表的禁止路径、文件名、`manifest.json` 白名单外出现 | 删除；确实需要的文件改名并加入 `PATH_EXCEPTIONS`，在 PR 里说明理由 |
| `size` | 单个文件超过 1 MiB | 大样本用 `tools/fixtures-gen` 合成；真实文件走 `tests/fixtures/local/` |
| `secret` | GitHub/GitLab/AWS/Slack token、私钥块、硬编码口令 | 撤销并轮换 → 从文件与 Git 历史清除 → 不要在任何报告里回显密钥内容 |
| `private` | 绝对家目录、内部主机名、共享目录路径、Agent ID、个人邮箱 | 改成相对路径或占位符 |
| `lock` | `uv.lock` 等锁文件里出现 PyPI 之外的下载地址或 index 配置 | 用 `uv lock --default-index https://pypi.org/simple` 在干净环境下重新生成 |
| `tone` | 空泛营销词、夸张断言、一行三个以上 emoji、公告腔 | 改成可核查的事实；确有必要的行尾加 `release-check: allow <理由>` |

## 3. 人工确认项

自动检查看不到语义，以下四条每次发版人工过一遍：

1. **版本一致**：`pyproject.toml`、各包版本、`CHANGELOG.md` 最新小节、README 徽章
   写的是同一个版本号（版本号由发布工程师统一改，文档清理不动元数据）。
2. **文档不悬空**：新增/删除文件后，`README`、`docs/README.md`、`CHANGELOG` 里的
   相对链接还能打开。可用一次性脚本遍历 Markdown 链接确认。
3. **承诺可兑现**：README 里的能力、可选依赖、验证程度与 `docs/capabilities.md`、
   支持矩阵一致；删掉没有依据的时间承诺与「唯一/最全/领先」类断言。
4. **过程痕迹**：提交信息里不出现内部批次代号、共享目录路径、Agent 名称；
   `CHANGELOG` 只写对外可见的变化。

## 4. 发现密钥时

1. 立刻在对应平台撤销并轮换，assume 已泄露；
2. 从工作树删除，并确认没有进入 Git 历史（进入历史需要单独处理，由发布负责人决定）；
3. 报告里只写文件与行号，**不写密钥内容**；
4. 检查 `uv.lock`、CI 配置、示例代码里是否还有同类引用。

## 5. 删除类改动的要求

- 删除、移动文件单独成 commit，提交信息逐条列出路径与理由，便于 review。
- 删除后必须同步修掉悬空引用（文档索引、相对链接、`CHANGELOG` 条目）。
- 不重写 Git 历史；需要改写时由发布负责人明确授权。
- 不改 reader 行为，不改 `Dataset`/`FormatPlugin`/entry-point 契约。
- `docs/formats/README.md` 是生成物，删除文档后仍要用
  `tools/support-matrix/generate.py` 重新生成并确认无 diff。

## 6. 发版前命令序列

```bash
python tools/release/check_clean.py        # 洁净检查
uv run pytest -q                           # 全量测试
uv run ruff check .                        # lint
uv run ruff format --check .               # 格式
uv run python tools/support-matrix/generate.py && git diff --exit-code docs/formats/README.md
```

## 7. 打 tag 与建 GitHub Release

本项目从 1.6.0 起不再发布到 PyPI，发布动作只有两步：打 tag、建 Release。CI 在
`main` 上绿了之后按顺序做。

1. **确认版本一致**：`pyproject.toml`、各包版本、`CHANGELOG.md` 最新小节标题与
   日期、README 里的版本徽章写的是同一个版本号，日期就是发版日。
2. **打标注 tag**（历史 tag 都是标注型，不要用轻量 tag）：

   ```bash
   git switch main && git pull --ff-only
   git tag -a v1.6.1 -m "spectra-io 1.6.1"
   git push origin v1.6.1
   ```

   自检 tag 的树里版本号是对的：

   ```bash
   git show v1.6.1:pyproject.toml | sed -n '1,4p'
   ```

3. **建 Release**：正文取 `CHANGELOG.md` 对应小节（保留 Added / Fixed / Removed
   分类），首行加一句概括。不附加构建产物：本仓库不分发 wheel，源码 zip/tar.gz
   由 GitHub 自动生成。
4. **设为 Latest**：Release 建立后确认它带 “Latest” 标记。`/releases/latest` 应
   302 到该 tag；如果跳到 `/releases` 列表，说明没有 Latest，或该 Release 是
   draft / pre-release。
5. **回看发布面**：`/releases/tag/<tag>` 返回 200，仓库首页 Resources 出现
   Releases，About 的描述与 topics 仍然准确。
6. **不要 re-run 旧 tag 的 workflow**：历史 tag 的树里可能还带着已删除的发布配置，
   重跑没有意义，也不能发布任何东西。
