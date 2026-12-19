# 发布到 PyPI / TestPyPI

本文是 spectra-io 的发布手册：账号与 2FA、API token 认证（Trusted Publisher 作为备选）、
TestPyPI 演练、首次发布检查表、回滚与撤销、tag 规则，以及本地可复现的构建与验收命令。

上传走 **PyPI API token**：`TEST_PYPI_API_TOKEN` 与 `PYPI_API_TOKEN` 存放在仓库
secrets 里，工作流把它们作为 `TWINE_PASSWORD` 交给
[tools/release/upload-all.py](../../tools/release/upload-all.py)，由后者按
`publish-set.json` 顺序逐包调用 `twine upload --skip-existing`。token 用
Entire account 作用域，一个 token 覆盖全部 78 个包，不需要逐包配置发布者。
**token 上传不生成 PEP 740 证明（attestation）**：显式 token 会关闭 trusted
publishing，所以工作流不申请 `id-token: write`。需要 attestation 时只能改走 §4.3
的 OIDC trusted publisher。

| 环节 | 位置 |
|---|---|
| 工作流 | [.github/workflows/publish.yml](../../.github/workflows/publish.yml) |
| 发布集（分波次） | [tools/release/publish-set.json](../../tools/release/publish-set.json) |
| 元数据闸门 | [tools/release/check-metadata.py](../../tools/release/check-metadata.py) |
| 构建产物筛选 | [tools/release/select-dist.py](../../tools/release/select-dist.py) |
| 干净环境冒烟 | [tools/release/smoke-test.py](../../tools/release/smoke-test.py) |

## 1. 版本与 tag 规则

- **一个仓库一个版本**：`packages/` 下 77 个发行包共用 `packages/core/pyproject.toml`
  里的 `version`；任何包的版本漂移都会被 `check-metadata.py` 拦下。
- **tag 必须是 `vX.Y.Z`**，且等于工作区版本：`v1.5.0` ↔ `version = "1.5.0"`。
  带 `+local`、`rc`、`post` 的版本号不进 tag 流程。
- **预发布**（`1.5.0rc1`）同样打 tag，但只发 TestPyPI；正式版才允许进入 `pypi` 环境。
- **不可重复上传**：PyPI 与 TestPyPI 都不允许同一版本覆盖上传。需要重发时提升版本号，
  不要在 tag 上 `--force`。
- 包版本与 `spectra-io-core` 的兼容约束绑定：所有插件依赖 `spectra-io-core>=1.5.0`，
  CLI 与 bundle 同样约束其内部依赖。跨大版本时必须同时改约束。
- **发行名分工**：`spectra-io-core` 提供 import 包 `spectra_io`；`spectra-io` 是只含
  `spectra_io_meta` 标记模块的元包，依赖 core、CLI 与全部格式插件。

```bash
# 正确
git tag -a v1.5.0 -m "spectra-io 1.5.0"
git push origin v1.5.0
```

## 2. 首批发布集

`publish-set.json` 覆盖 78 个可发布包：5 包演练集、13 包 wave-1、63 包 wave-2、
1 包 `meta` 最终批，以及 78 包的 `full` 一次性集合。`spectra-io` 元包依赖全部
73 个格式包，只能最后发。**tag push 走 `full`**：一次上传 78 个包、元包最后；
wave-1 / wave-2 只作为分批手动上传的备选路径，不参与 tag 发布。

| 集合 | 内容 | 数量 |
|---|---|---|
| `rehearsal` | 依赖闭包最小的 5 个包（`workflow_dispatch` 演练，只发 TestPyPI） | 5 |
| wave-1 | 核心 `spectra-io-core`、CLI、`spectra-io-thermo` bundle、Top 10 插件（分批上传备选） | 13 |
| wave-2 | 其余 63 个插件（分批上传备选） | 63 |
| `meta` | 元包 `spectra-io`，依赖 core + CLI + 全部 73 个格式包 | 1 |
| `full` | core、CLI、bundle、fixtures-gen、73 个格式包、最后 `meta`；**tag push 的上传集** | 78 |

wave-1 的 10 个插件按“下载量 × 厂商/格式覆盖”选出：`csv`、`jcamp-dx`（开放交换格式）、
`bruker-opus`（FTIR 事实标准）、`bruker-topspin`（NMR）、`thermo-omnic`、`thermo-grams`
（FTIR）、`renishaw-wdf`、`horiba-labspec`（Raman）、`agilent-chemstation`（UV-Vis/FTIR）、
`perkinelmer-sp`（FTIR）。

### 2.1 元包最终批（meta）

`meta` 只含 `spectra-io` 一个包。它依赖 core、CLI 与全部 73 个格式包，所以必须在
其余 77 个包之后上传。tag push 用 `full` 一次性带上元包并排在最后，依赖闭包天然完整；
如果改走 wave-1 / wave-2 分批，则必须等 wave-2 全部成功后才能单独发 `meta`，否则
`pip install spectra-io` 会因缺少格式依赖而解析失败。

### 2.2 五包演练集（rehearsal）

| 顺序 | 项目名 | 为什么在这一集里 |
|---|---|---|
| 1 | `spectra-io-core` | 所有包的公共依赖；Dataset / registry / sniff 全在这里 |
| 2 | `spectra-io-csv` | CLI 的硬依赖，也是冒烟脚本读写用的交换格式 |
| 3 | `spectra-io-jcamp-dx` | CLI 的硬依赖，同时提供**写**能力（CSV→JCAMP-DX 往返依赖它） |
| 4 | `spectra-io-bruker-opus` | 唯一一个“纯 numpy 厂商格式”样本：验证非标准格式的 entry point 注册与嗅探，不引入任何 extra |
| 5 | `spectra-io-cli` | 把上面四个串起来：`spectra-io formats` 能列出插件才说明依赖与 entry point 都对 |

依赖闭包：`spectra-io-cli` → `spectra-io-core` + `spectra-io-csv` + `spectra-io-jcamp-dx`；
`spectra-io-bruker-opus` → `spectra-io-core`。即 5 个包是**闭合**的，装完即可跑通
`spectra-io convert a.csv a.jdx`，不需要任何 extra。选 `bruker-opus` 而不是别的插件，
是因为它只用 numpy、没有可选依赖，演练失败时不会被 `h5py`/`pyarrow` 之类的缺失干扰。

这 5 个都是 wave-1 的子集。演练用 TestPyPI 的 API token（`TEST_PYPI_API_TOKEN`），
不需要逐包配置发布者；正式 tag 发布走 `full`，用同一个 PyPI token 一次上传 78 个包。

**依赖顺序**（`select-dist.py` 按此顺序复制，上传顺序也按它）：

```
spectra-io-core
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
└── spectra-io-cli           (依赖 spectra-io-core + csv + jcamp-dx)
```

解析层面不要求这个顺序（PyPI 允许先上传依赖者），但按顺序上传让首个正式版在部分失败时
可以从中断处继续，而不是回滚整批。

### 2.3 full 一次性集合

`full` 是 78 个包的全集，**tag push 的上传集**：core、CLI、thermo bundle、
fixtures-gen 与 73 个格式包，元包 `spectra-io` 排在数组**最后**，所以
`select-dist.py --wave full` 复制出来的目录里元包也在最后。元包只要排在格式包之前，
`select-dist.py` 就会直接报错退出。它**不用于** TestPyPI 演练；演练仍然只有 5 个包。

```bash
uv run python tools/release/select-dist.py --dist dist --wave full --out dist/full
```

### 2.4 发布顺序

正式全量必须按依赖方向推进：

```text
spectra-io-core
  → spectra-io-csv / spectra-io-jcamp-dx
  → 其余格式包（wave-1 十个插件 → wave-2 六十三个插件）
  → spectra-io-cli
  → spectra-io（元包，最后）
```

即 **core → csv/jcamp → 格式包 → CLI → 元包**。`select-dist --wave full` 就按这个顺序
产出 156 个文件，最后两个是 `spectra_io-1.5.0` 的 sdist 和 wheel；分批上传才需要人工
保证同样的先后关系。

## 3. 账号与 2FA（待用户执行）

1. 在 <https://pypi.org> 与 <https://test.pypi.org> 各注册一个账号（两个站点账号独立）。
2. 两个账号都开启 **2FA**：优先 WebAuthn 硬件密钥，其次 TOTP 应用；保存好恢复码。
3. 确认邮箱已验证，`Account settings → Publishing` 可见。
4. 13 个包的 owner 都是同一账号即可，不需要 organization；若以后加组织，
   Trusted Publisher 的 owner 字段改成组织名。
5. **正式全量用 API token**：Entire account 作用域的 token 一次覆盖 `full` 的 78 个包，
   存进仓库 secrets 即可，不需要逐包 pending publisher。trusted publisher 只作为备选
   （见 §4.3），维护成本是每包一条记录。

## 4. 发布认证配置（待用户执行）

### 4.1 API token（当前工作流使用）

1. <https://pypi.org> → `Account settings` → `API tokens` → `Add API token`，
   scope 选 **Entire account**（78 个包共用一条），复制 `pypi-` 开头的值。
2. GitHub → `Settings` → `Secrets and variables` → `Actions` → `New repository secret`，
   名称 **`PYPI_API_TOKEN`**，值粘贴上一步的 token。
3. <https://test.pypi.org> 重复同样步骤，GitHub 侧名称 **`TEST_PYPI_API_TOKEN`**。
   两个站点的 token 不通用。
4. 工作流通过 `password: ${{ secrets.PYPI_API_TOKEN }}` / `${{ secrets.TEST_PYPI_API_TOKEN }}`
   读取；token 不写进 workflow、文档或命令历史。
5. 首次用 token 上传某个项目名后，该名字立即归账号所有，后续版本继续用同一个 token。

### 4.2 environment 闸门

| environment | 需要做的事 |
|---|---|
| `testpypi` | 不限制 deployment branches（No restriction）；一旦限制成只允许 tag `v*`，从 `main` 手动 `workflow_dispatch` 的演练会被 environment 规则挡下 |
| `pypi` | 限制 deployment branches 为 `v*`；**Required reviewers 添加至少 1 人**（人工批准闸门） |

### 4.3 Trusted Publisher（备选）

如果以后想回到 OIDC（并要回 PEP 740 证明），把两个上传步骤的 `password:` 删掉、
`attestations:` 改成 `true`，并在两个 job 的 `permissions` 里加回 `id-token: write`，
然后按下面配置。

PyPI 侧，**逐个**添加 pending trusted publisher（包尚未存在时入口是
`Publishing → Add a pending publisher`）。按发布方式区分：

| 场景 | pending publisher 数量 | 说明 |
|---|---|---|
| TestPyPI 演练 | **5 条** | core、csv、jcamp-dx、bruker-opus、cli；**不含元包** |
| PyPI 只发 wave-1（OIDC） | 13 条 | 演练的 5 条 + 其余 8 个 wave-1 包 |
| PyPI 全量（OIDC） | **78 条** | 每个发行包一条，含 `spectra-io-core` 与 `spectra-io`；不现实 |
| PyPI 全量（API token） | **0 条** | token 一次性上传 `full`；首次上传即占用包名 |

如果先用 OIDC 占名，至少要为 `spectra-io-core` 和 `spectra-io` 建 pending publisher；
但正式全量更实际的做法是用 API token，避免 78 条记录。字段完全一致，只有 Environment
名不同：

| 字段 | 值 |
|---|---|
| PyPI Project Name | `spectra-io-core`、`spectra-io-csv`、…（按上表数量） |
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
uv run python tools/release/check-metadata.py --tag v1.5.0   # 元数据 + 版本一致性
uv run pytest -q                                             # numpy-only：1185 passed / 72 skipped / 1 xfailed
uv sync --all-packages --all-extras                          # 装 h5py / openpyxl / pyarrow
uv run pytest -q --require-extras                            # 可选依赖
uv sync --all-packages                                       # 回到默认的 numpy-only 环境
uv build --all-packages --out-dir dist                        # 78 个包（含 meta 与 fixtures-gen）
uvx twine check --strict dist/*                              # 全部产物
uv run python tools/release/select-dist.py --dist dist --wave rehearsal --out dist/rehearsal
uvx twine check --strict dist/rehearsal/*
uv run python tools/release/smoke-test.py --dist dist/rehearsal --expect-plugins 3
uv run python tools/release/select-dist.py --dist dist --wave wave-1 --out dist/wave-1
uvx twine check --strict dist/wave-1/*
uv run python tools/release/smoke-test.py --dist dist/wave-1 --expect-plugins 10
uv run python tools/release/smoke-test.py --dist dist --expect-plugins 72
```

`smoke-test.py` 会新建一次性 venv，用 `--no-deps` 装本地 wheel（保证解析到刚构建的
`spectra-io-core` 而不是索引上的旧版），`pip check` 验证声明完整，然后读一个 CSV、
转成 JCAMP-DX 再读回，并核对 entry point 声明数与注册数一致。

### 5.1 元包与本地 wheelhouse 验证

`spectra-io` 元包依赖 core、CLI 与全部 73 个格式包；其中 HDF5/NeXus/Allotrope/FGI/
MATLAB 走 `[hdf5]`、Excel 走 `[xlsx]`、Parquet 走 `[parquet]`，所以一条命令会同时装上
`h5py`、`openpyxl` 与 `pyarrow`。TestPyPI 上没有这 73 个依赖，元包不进 rehearsal。

本地用 wheelhouse 验证“一条命令装全”（第三方依赖也先下载到同一目录）：

```bash
rm -rf dist wheelhouse
uv build --all-packages --out-dir dist
python -m pip download --dest dist numpy h5py openpyxl pyarrow
python -m venv /tmp/spectra-io-all
/tmp/spectra-io-all/bin/python -m pip install --no-index --find-links dist spectra-io
/tmp/spectra-io-all/bin/spectra-io formats
```

预期：安装成功，`spectra-io formats` 列出 **72** 个插件；`spectra_io.__version__`
仍来自 `spectra-io-core`，`spectra_io_meta` 只提供标记模块。

### 5.2 两套测试环境（P1-4）

默认只装 numpy，因此 8 个走可选依赖的格式（hdf5、netcdf、nexus、allotrope-adf、
fgi、matlab、excel、parquet）长期零覆盖：默认环境只跑 1185 passed / 72 skipped，
另有 1 个 strict xfail（XPS 路由）；`--all-extras` 下为 1263 passed / 19 skipped /
1 xfailed，多执行 78 个可选依赖用例，skip 减少 53 个。

两套的 skip 构成必须能对上：

- numpy-only：72 = 53 个缺 h5py/pyarrow/openpyxl + 2 个本地样本 + 6 个 corpus 去重
  + 11 个 oracle 未启用。
- all-extras：19 = 2 个本地样本 + 6 个 corpus 去重 + 11 个 oracle 未启用，没有缺
  extra 的 skip。

CI 的 `test-extras` job 用矩阵跑两套：

| 环境 | 安装 | pytest | 期望 |
|---|---|---|---|
| numpy-only | `uv sync --all-packages --no-install-package spectra-io --no-install-package h5py --no-install-package pyarrow --no-install-package openpyxl` | `pytest -q -rs` | 1185 passed / 72 skipped / 1 xfailed（skip 带原因） |
| optional-dependencies | `uv sync --all-packages --all-extras` | `pytest -q -rs --require-extras` | 1263 passed / 19 skipped / 1 xfailed |

`--require-extras` 是 [tests/conftest.py](../../tests/conftest.py) 里的开关：装了 extras
还缺 `h5py`/`openpyxl`/`pyarrow` 就**直接报错退出**，所以“缺 extra 的 skip”在第二套里
不可能出现，剩下的 19 个 skip 只有三类——`SPECTRA_IO_LOCAL_FIXTURES` 未设置（2 个）、
corpus 正负记录去重（6 个）和 oracle 对拍需显式 `-m oracle`（11 个）。这样两套的结果
就能区分：

- numpy-only 的 skip = 预期内的能力缺口，日志里带安装提示；
- optional-dependencies 的失败 = 真失败（读不出来、写入不对、元数据缺失）。

本地等价命令：`make test` / `make test-extras`。

`tools/fixtures-gen` 是仓库内部工具，会被 `uv build --all-packages` 构建，并包含在
`full` 集合里；wave-1 / wave-2 / rehearsal 的发布目录都不含它。它现在有 README，
`twine check --strict` 覆盖全部 156 个产物。

## 6. TestPyPI 演练（待用户执行）

演练只构建并发布 `rehearsal` 那 5 个包（`spectra-io-core`、`spectra-io-csv`、
`spectra-io-jcamp-dx`、`spectra-io-bruker-opus`、`spectra-io-cli`），产物体积和
pending publisher 数量都是最小的；元包 `spectra-io` 不在其中。

1. 在 `publish.yml` 上 `Run workflow`，`set` 选 `rehearsal`（默认），`target` 选
   `testpypi`（默认）。
2. `build` job 按 `set` 筛选：手动触发只把 5 个包筛进 `dist/release-set`
   （78 个包仍会全量构建并 twine check，只是不进发布目录）；`publish-testpypi`
   只上传这 5 个。
3. `publish-testpypi` 带 `if: dispatch && target == 'testpypi'`，tag push 时
   直接跳过，不会重复上传 TestPyPI；`publish-pypi` 的
   `if: push || (dispatch && target == 'pypi')` 在演练时不成立，工作流停在
   TestPyPI 之后。
4. 验证安装（TestPyPI 缺依赖时用 `--extra-index-url` 兜底）：

   ```bash
   python -m venv /tmp/tp && /tmp/tp/bin/pip install \
     --index-url https://test.pypi.org/simple/ \
     --extra-index-url https://pypi.org/simple/ \
     spectra-io-cli==1.5.0
   /tmp/tp/bin/spectra-io formats    # 必须列出 csv / jcamp-dx / bruker-opus
   ```

5. 检查这 5 个项目页面的 README、license、classifiers、project URLs 是否渲染正常；
   走 API token 时演练不需要 pending publisher。
6. 同一版本重复演练会撞上 TestPyPI 的重复文件检查：两个上传步骤都通过
   `tools/release/upload-all.py` 调 `twine upload --skip-existing`，重复文件会被
   跳过而不是失败；如果想让演练产物与 tag 完全一致，仍建议到 TestPyPI 项目页
   `Manage → Delete release` 删掉该版本再跑。

## 7. 正式发布检查表

发布前（本地）：

- [ ] `CHANGELOG.md` 有对应版本小节，日期正确
- [ ] `check-metadata.py --tag vX.Y.Z` 通过
- [ ] `pytest -q` 与 `pytest -q --require-extras` 两套都全绿，`ruff check`/`ruff format --check` 无差异
- [ ] `uv sync --all-packages` 后 `uv.lock` 无未提交改动
- [ ] `docs/formats/README.md` 已用 `tools/support-matrix/generate.py` 重新生成
- [ ] 全量 `uv build` + `twine check --strict` 通过
- [ ] `smoke-test.py` 全量、wave-1、rehearsal 三种安装都通过
- [ ] `publish-set.json` 的 `full` 是本轮要发的包，没有多也没有少（78 个，`meta` 最后）
- [ ] 全量确认 `meta` 排在 78 个包最后；分批上传时确认 `meta` 没有提前进上传目录
- [ ] TestPyPI 演练已跑过，5 个包都能从 TestPyPI 安装
- [ ] 仓库 secrets 里 `TEST_PYPI_API_TOKEN` / `PYPI_API_TOKEN` 已配置

发布中：

- [ ] tag `vX.Y.Z` 已推送，`build` job 绿，筛选集是 `full`（78 个包）
- [ ] `publish-testpypi` 在 tag run 里是 skipped（不会重复上传 TestPyPI）
- [ ] 在 `pypi` 环境的审批卡片上逐项确认后批准
- [ ] PyPI 上传成功：78 个包，`spectra-io` 最后（token 上传不带 attestation，属预期）


发布后：

- [ ] `pip install spectra-io-cli` 与 `spectra-io formats` 在新环境可用
- [ ] PyPI 项目页 README、license（MIT）、链接正常
- [ ] GitHub Release 附带 `CHANGELOG.md` 对应小节与 tag
- [ ] 观察一周无回滚后，再把 wave-2 加入 `publish-set.json` 发下一波，最后单独发 `meta`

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
| `File already exists` | 该版本已上传过。两个上传步骤都带 `--skip-existing`，重复文件会被跳过；被跳过的包不会更新，要换内容只能提升版本号 |
| `429 Too Many Requests` | PyPI 对短时间新建大量项目限流。`upload-all.py` 每包间隔 30 秒，遇 429 按 60/120/300 秒退避重试 3 次；仍失败的包记进报告的 `failed` 行，用 `target=pypi` 重新 dispatch 续传即可 |
| `403 Invalid or non-existent authentication information` | token 错了或不是对应站点的：PyPI 与 TestPyPI 的 token 不通用，检查 secret 名与 scope |
| `trusted publisher mismatch`（仅在切回 OIDC 备选时） | Owner / 仓库名 / 工作流文件名 / environment 四项任一不符；注意 TestPyPI 与 PyPI 各配一次 |
| `pypi` job 排队等待 | 这是 environment 的 Required reviewers 闸门，等人工批准即可 |
| 装完 `spectra-io` 却看不到插件 | 插件包未安装；entry point 组名必须是 `spectra_io.formats`，`smoke-test.py` 会核对声明数与注册数 |
| `pip check` 报缺依赖 | 某个包的 `dependencies` 漏声明；补在包的 pyproject，而不是在 CI 里放宽 |
| `--require-extras was passed but ... missing` | extras 没同步：`uv sync --all-packages --all-extras`；如果是 CI 的 optional-dependencies job，说明 extras 声明或 lock 有问题 |

## 10. 待用户执行清单

以下步骤需要账号或仓库管理员权限，代码仓内已就绪但不能代替人工完成：

1. PyPI 与 TestPyPI 注册账号并开启 2FA，保存恢复码。
2. GitHub 仓库创建 `testpypi`、`pypi` 两个 environment；`pypi` 配置 Required reviewers。
3. 创建两条 Entire account 级 API token：PyPI 存成仓库 secret `PYPI_API_TOKEN`，
   TestPyPI 存成 `TEST_PYPI_API_TOKEN`（见 §4.1）。
4. 手动触发一次 `workflow_dispatch`（`set=rehearsal`、`target=testpypi`）跑 TestPyPI 演练。
5. 推 tag `v1.5.0`（或演练通过后再推），在 `pypi` 环境的审批卡片上批准 `full` 的 78 个包
   （`spectra-io` 排在最后）。
6. 半途失败时不要再推 tag：用 `workflow_dispatch` 选 `set=full`、`target=pypi` 续传，
   `--skip-existing` 会跳过已经上传的文件。
7. 分批上传（wave-1 / wave-2 / `meta`）只作为备选路径；如果改用 OIDC 备选，则需补齐
   78 条 trusted publisher。
