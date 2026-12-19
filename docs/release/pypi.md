# 发布到 PyPI / TestPyPI

本文是 spectra-io 的发布手册：账号与 2FA、Trusted Publisher 字段、TestPyPI 演练、
首次发布检查表、回滚与撤销、tag 规则，以及本地可复现的构建与验收命令。

发布走 **GitHub Actions OIDC 可信发布**：仓库里不保存任何 PyPI token，上传权限来自
短时有效的 OIDC 令牌；每个历史文件带 PEP 740 证明（attestation）。

| 环节 | 位置 |
|---|---|
| 工作流 | [.github/workflows/publish.yml](../../.github/workflows/publish.yml) |
| 发布集（分波次） | [tools/release/publish-set.json](../../tools/release/publish-set.json) |
| 元数据闸门 | [tools/release/check-metadata.py](../../tools/release/check-metadata.py) |
| 构建产物筛选 | [tools/release/select-dist.py](../../tools/release/select-dist.py) |
| 干净环境冒烟 | [tools/release/smoke-test.py](../../tools/release/smoke-test.py) |

## 1. 版本与 tag 规则

- **一个仓库一个版本**：`packages/` 下 76 个发行包共用 `packages/core/pyproject.toml`
  里的 `version`；任何包的版本漂移都会被 `check-metadata.py` 拦下。
- **tag 必须是 `vX.Y.Z`**，且等于工作区版本：`v1.4.0` ↔ `version = "1.4.0"`。
  带 `+local`、`rc`、`post` 的版本号不进 tag 流程。
- **预发布**（`1.5.0rc1`）同样打 tag，但只发 TestPyPI；正式版才允许进入 `pypi` 环境。
- **不可重复上传**：PyPI 与 TestPyPI 都不允许同一版本覆盖上传。需要重发时提升版本号，
  不要在 tag 上 `--force`。
- 包版本与 `spectra-io` 的兼容约束绑定：所有插件依赖 `spectra-io>=1.4,<2`，
  CLI 与 bundle 同样约束其内部依赖。跨大版本时必须同时改约束。

```bash
# 正确
git tag -a v1.4.0 -m "spectra-io 1.4.0"
git push origin v1.4.0
```

## 2. 首批发布集

`publish-set.json` 把 76 个包拆成两波，避免一次推 72 个插件：

| 波次 | 内容 | 数量 |
|---|---|---|
| wave-1 | 核心 `spectra-io`、CLI、`spectra-io-thermo` bundle、Top 10 插件 | 13 |
| wave-2 | 其余 63 个插件 | 63 |

wave-1 的 10 个插件按“下载量 × 厂商/格式覆盖”选出：`csv`、`jcamp-dx`（开放交换格式）、
`bruker-opus`（FTIR 事实标准）、`bruker-topspin`（NMR）、`thermo-omnic`、`thermo-grams`
（FTIR）、`renishaw-wdf`、`horiba-labspec`（Raman）、`agilent-chemstation`（UV-Vis/FTIR）、
`perkinelmer-sp`（FTIR）。

**依赖顺序**（`select-dist.py` 按此顺序复制，上传顺序也按它）：

```
spectra-io
├── spectra-io-csv
├── spectra-io-jcamp-dx
├── spectra-io-bruker-opus
├── spectra-io-bruker-topspin
├── spectra-io-thermo-grams
├── spectra-io-thermo-omnic
├── spectra-io-thermo        (依赖上面两个 Thermo 插件)
├── spectra-io-renishaw-wdf
├── spectra-io-horiba-labspec
├── spectra-io-agilent-chemstation
├── spectra-io-perkinelmer-sp
└── spectra-io-cli           (依赖 spectra-io + csv + jcamp-dx)
```

解析层面不要求这个顺序（PyPI 允许先上传依赖者），但按顺序上传让首个正式版在部分失败时
可以从中断处继续，而不是回滚整批。

## 3. 账号与 2FA（待用户执行）

1. 在 <https://pypi.org> 与 <https://test.pypi.org> 各注册一个账号（两个站点账号独立）。
2. 两个账号都开启 **2FA**：优先 WebAuthn 硬件密钥，其次 TOTP 应用；保存好恢复码。
3. 确认邮箱已验证，`Account settings → Publishing` 可见。
4. 13 个包的 owner 都是同一账号即可，不需要 organization；若以后加组织，
   Trusted Publisher 的 owner 字段改成组织名。
5. **不要**创建 API token 并塞进仓库 Secret。本流程不使用长期凭据。

## 4. Trusted Publisher 配置字段（待用户执行）

GitHub 侧（Settings → Environments）：

| environment | 需要做的事 |
|---|---|
| `testpypi` | 新建即可；建议限制 deployment branches 为 `v*` |
| `pypi` | 新建；**Required reviewers 添加至少 1 人**（这是“人工批准”闸门）；同样限制为 `v*` |

PyPI 侧，对 13 个包**逐个**添加 pending trusted publisher（包尚未存在时入口是
`Publishing → Add a pending publisher`）。字段完全一致，只有 Environment 名不同：

| 字段 | 值 |
|---|---|
| PyPI Project Name | `spectra-io`、`spectra-io-csv`、…（13 个） |
| Owner | `1999XIAOZHANG` |
| Repository name | `spectra-io` |
| Workflow name | `publish.yml` |
| Environment name | `testpypi`（TestPyPI）/ `pypi`（PyPI） |

同一份配置需要在 <https://test.pypi.org> 再做一遍：TestPyPI 与 PyPI 是两套独立的
trusted publisher 记录，environment 分别填 `testpypi` 与 `pypi`。

首次上传成功后，pending publisher 自动转成正式 publisher，不需要再手工确认。

## 5. 本地可复现构建与验收

```bash
uv sync --all-packages
uv run python tools/release/check-metadata.py --tag v1.4.0   # 元数据 + 版本一致性
uv run pytest -q
uv build --all-packages --out-dir dist                        # 76 个包 + fixtures-gen
uvx twine check --strict dist/*                              # 全部产物
uv run python tools/release/select-dist.py --dist dist        # 只留 wave-1 的 26 个文件
uvx twine check --strict dist/wave-1/*
uv run python tools/release/smoke-test.py --dist dist/wave-1 --expect-plugins 10
uv run python tools/release/smoke-test.py --dist dist --expect-plugins 72
```

`smoke-test.py` 会新建一次性 venv，用 `--no-deps` 装本地 wheel（保证解析到刚构建的
`spectra-io` 而不是索引上的旧版），`pip check` 验证声明完整，然后读一个 CSV、
转成 JCAMP-DX 再读回，并核对 entry point 声明数与注册数一致。

`tools/fixtures-gen` 是仓库内部工具，会被 `uv build --all-packages` 构建，
但不在 `publish-set.json` 里，`select-dist.py` 不会把它放进发布目录；
它没有 README，`twine check --strict` 对它只报 warning，因此校验只针对发布目录。

## 6. TestPyPI 演练（待用户执行）

1. 在 `publish.yml` 上 `Run workflow`，`rehearsal` 保持默认 `true`。
2. 工作流只跑到 `publish-testpypi`；`pypi` job 因 `if` 条件被跳过。
3. 验证安装（TestPyPI 缺依赖时用 `--extra-index-url` 兜底）：

   ```bash
   python -m venv /tmp/tp && /tmp/tp/bin/pip install \
     --index-url https://test.pypi.org/simple/ \
     --extra-index-url https://pypi.org/simple/ \
     spectra-io-cli==1.4.0
   /tmp/tp/bin/spectra-io formats
   ```

4. 检查 13 个项目页面的 README、license、classifiers、project URLs 是否都渲染正常。
5. 同一版本在 TestPyPI 上重复演练会报 `File already exists`：到 TestPyPI 项目页
   `Manage → Delete release` 删掉该版本后重跑（TestPyPI 允许删除，PyPI 不允许）。

## 7. 正式发布检查表

发布前（本地）：

- [ ] `CHANGELOG.md` 有对应版本小节，日期正确
- [ ] `check-metadata.py --tag vX.Y.Z` 通过
- [ ] `uv run pytest -q` 全绿，`ruff check`/`ruff format --check` 无差异
- [ ] `uv sync --all-packages` 后 `uv.lock` 无未提交改动
- [ ] `docs/formats/README.md` 已用 `tools/support-matrix/generate.py` 重新生成
- [ ] 全量 `uv build` + `twine check --strict` 通过
- [ ] `smoke-test.py` 全量与 wave-1 两种安装都通过
- [ ] `publish-set.json` 的 wave-1 是本轮要发的包，没有多也没有少

发布中：

- [ ] tag `vX.Y.Z` 已推送，`build` job 绿
- [ ] TestPyPI 上传成功，`testpypi` 环境的部署记录可查
- [ ] 在 `pypi` 环境的审批卡片上逐项确认后批准
- [ ] PyPI 上传成功，13 个包页面显示 attestation

发布后：

- [ ] `pip install spectra-io-cli` 与 `spectra-io formats` 在新环境可用
- [ ] PyPI 项目页 README、license（MIT）、链接正常
- [ ] GitHub Release 附带 `CHANGELOG.md` 对应小节与 tag
- [ ] 观察一周无回滚后，再把 wave-2 加入 `publish-set.json` 发下一波

## 8. 回滚与撤销

PyPI 不允许重复上传同一版本，也不允许删除后复用包名，所以**回滚靠 yank，不靠删除**：

| 场景 | 做法 |
|---|---|
| 单个版本有严重缺陷 | 项目页 `Manage → Releases → Yank`，写清原因；`pip install` 不带精确版本时会跳过 yank 版本 |
| 依赖约束把用户锁死在坏版本 | 发 `X.Y.Z+1` 修复版，不改 tag、不 yank 旧版（yank 只影响新解析） |
| 刚上传几分钟、包内容错误 | 仍优先 yank + 补丁版；删除只用于 TestPyPI 演练 |
| 上传失败在半途 | 不要改 tag；补发缺失包即可（同名同版本不能重传时，提升版本） |
| bundle 依赖了未发布的插件 | 先发插件，再发 bundle；已发的 bundle 用 yank 或补丁版处理 |

撤销 tag 不会撤销已上传的包：PyPI 是只增的。tag 与包版本一旦分叉，以 PyPI 上的版本为准，
在下个 patch 版本里对齐版本号。

## 9. 故障排查

| 现象 | 原因与处理 |
|---|---|
| `InvalidDistribution: '2.5' is not a valid metadata version` | hatchling ≥1.33 默认输出 Core Metadata 2.5，twine/PyPI 尚不支持。所有包在 `[tool.hatch.build.targets.*]` 固定 `core-metadata-version = "2.4"`，新增包必须带上 |
| `File already exists` | 该版本已上传过；提升版本号，或（TestPyPI）删除后重试 |
| OIDC 报 `trusted publisher mismatch` | Owner / 仓库名 / 工作流文件名 / environment 四项任一不符；注意 TestPyPI 与 PyPI 各配一次 |
| `pypi` job 排队等待 | 这是 environment 的 Required reviewers 闸门，等人工批准即可 |
| 装完 `spectra-io` 却看不到插件 | 插件包未安装；entry point 组名必须是 `spectra_io.formats`，`smoke-test.py` 会核对声明数与注册数 |
| `pip check` 报缺依赖 | 某个包的 `dependencies` 漏声明；补在包的 pyproject，而不是在 CI 里放宽 |

## 10. 待用户执行清单

以下步骤需要账号或仓库管理员权限，代码仓内已就绪但不能代替人工完成：

1. PyPI 与 TestPyPI 注册账号并开启 2FA，保存恢复码。
2. GitHub 仓库创建 `testpypi`、`pypi` 两个 environment；`pypi` 配置 Required reviewers。
3. 在 PyPI 与 TestPyPI 为 13 个包各添加 pending trusted publisher（字段见第 4 节）。
4. 推送 tag `v1.4.0` 或手动触发一次 `rehearsal` 演练。
5. 演练通过后，在 `pypi` 环境的审批卡片上批准正式发布。
