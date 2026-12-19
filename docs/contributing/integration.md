# 集成分支与 Wave patch 流程

本文是集成操作规程，覆盖 1.0.0、1.1.0 与 1.2.0 三轮。格式实现由其他工程师在各自
环境完成，通过共享目录交付 patch，由架构师在 `release/<version>` 上统一应用、合并
目录、重新生成文档并跑全量验证。

## 分支

```bash
# 集成分支（本地创建，验证通过前不 push）
git switch -c release/1.2.0 main

# 每个 Wave 可选一个短分支，合并前删掉
git switch -c wave/3-text
```

历史基点：

| 版本 | 集成分支 | 起点 | 发布提交 |
|---|---|---|---|
| 1.0.0 | `release/1.0.0` | `c90d162`（批次 0） | `bdcae5b` |
| 1.1.0 | `release/1.1.0` | `bdcae5b` | `911ce6b` |
| 1.2.0 | `release/1.2.0` | `911ce6b` | 待定 |

- 不直接改 `main`；不在集成分支上做补丁范围之外的格式实现。
- `tools/oracles/` 由测试工程师维护，集成时**不要修改**；需要新 oracle 时走
  「Oracle 声明」一节。
- 交付方在独立分支开发，**不要**在共享目录里改集成分支的文件。

## 输入

批次 patch 放在共享目录（具体路径由交付方给出），按版本分层：

```
<shared>/agv2_2b8d6d394dc7bb83fa708897b87d688aa75a635f/
├── v1.1/
│   ├── base/        # 1.1.0-base.patch + manifest + acceptance.md
│   ├── tester/      # 边界测试与验收脚本
│   ├── binary-a/    # ENVI/ERDAS、BRML、Cary
│   ├── binary-b/    # BES3T、TopSpin、Varian NMR
│   ├── text/        # XRD ASCII、XRDML、VAMAS、VIAVI
│   └── final/       # 集成后的 patch、commits、diffstat、head
└── v1.2/            # 1.2.0 批次，结构同上
```

| 文件 | 处理方式 |
|---|---|
| `*.patch` / `*.mbox` | `git am --3way`（保留作者与提交信息） |
| `*.diff` | `git apply --3way --index`（不创建提交） |
| `catalogue.manifest.json` | `tools/integration/merge_catalogue.py` |
| `manifest.json` | 核对 base/head、patch sha256、commit 数量 |
| `acceptance.md` / `NOTES.md` | 人工阅读，确认范围与已知缺口 |

先确认共享根：

```bash
printenv TRAE_USER_SHARED_PATH
ls -la "$TRAE_USER_SHARED_PATH"
```

## 基线 patch

跨多人协作的版本（1.1.0 起）会先导出一份「基线 patch」，让所有工程师从同一个提交
起步，避免各自从旧 `main` 分叉：

```bash
# 架构师导出
git format-patch <base>..<head> --stdout > <shared>/v1.2/base/1.2.0-base.patch

# 工程师起步
git switch -c feat/<key> main
git am --3way <shared>/v1.2/base/1.2.0-base.patch
```

基线 patch 的 manifest 必须记录：base、head、commit 列表、patch sha256、测试基线
（default / all-extras 的通过数）、catalogue 计数。集成时先 `git am --3way` 在
detached worktree 里复验一次，确认 `git diff <head> HEAD` 为空再收格式 patch。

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

集成方修 patch 时（例如补一个 `.ras` 回退、改一个检测条件）另起一个 commit，
不要 `git am` 之后改写交付方的提交。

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
- `our_status` 只能是 `implemented` / `planned` / `partial` / `unsupported` /
  `rejected` / `covered` / `research` / `archived`；
- `implemented` 必须带 `our_package`，且 `priority` 一律写 `done`（P0–P3 只用于
  未实现条目）；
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

## Oracle 声明

Oracle 是「只用来对拍、不进入运行时」的外部读取器。1.1.0 起要求逐条声明，避免它们
悄悄变成依赖：

- 每个 oracle 依赖必须写进 `tools/oracles/requirements.txt`，并在同一文件顶部的
  许可注释里登记 SPDX 标识；
- 只允许 permissive 许可（BSD / MIT / Apache）。GPL / AGPL / EPL / CeCILL 一律
  只读格式事实，必要时做隔离 oracle，不进入 `requirements.txt` 的默认安装；
- 环境只建在 `tools/oracles/.venv`（gitignored），与 workspace 的 `.venv` 和
  `uv.lock` 完全隔离：

```bash
python tools/oracles/bootstrap.py --recreate
python tools/oracles/oracle_runner.py --help
```

- 默认 pytest **不 import** 任何 oracle 包；`pytest -m oracle` 才跑对拍用例；
- 新 oracle 必须在 `docs/research/reference-projects.md` 登记版本与许可，
  在 `docs/provenance.md` 记下用它确认过的断言。

## 代码来源评审

每个 Wave 合入前，集成者按下面 6 条做一次来源评审；缺任何一条都退回交付方，
不在集成分支上替交付方补来源说明。

1. **manifest 声明完整**：`manifest.json` 必须列出参考实现的名称、URL、commit（或
   tag）、查阅日期、许可、轨道（A/B/C），以及 `facts_used` / `facts_not_used`。
   只写仓库名、没有 commit 或日期的，视为不可审计。
2. **规格是事实规格**：交付的格式文档逐条使用「字节 / 类型 / 含义」表，每条断言
   都能在 `docs/provenance.md` 找到来源定位与置信度；没有来源的断言必须是
   `unknown`，对应插件保持 `experimental`。
3. **拒绝源码片段与伪代码**：patch 和文档中不得出现参考实现的源码片段、逐行伪代码、
   对方函数名/变量名/类名，或注释原文；出现即退回规格作者重写。
4. **相似度抽查**：对 `reader.py`、`constants.py` 与测试做抽样比对，检查命名、
   控制流、异常结构和注释是否与参考实现存在无法由格式事实解释的相似；有则按
   「逐行翻译」处理，重写实现。
5. **宽松许可登记 NOTICE**：MIT / BSD / Apache 等 permissive 参考实现的事实来源
   写进 `NOTICE` 与 `docs/provenance.md`；GPL / AGPL / EPL / CeCILL 只允许规格作者
   阅读并产出事实，不得进入依赖、仓库文件或 oracle 默认环境。
6. **评审结论留痕**：通过或退回的结论、评审人、日期与关键证据写进该 Wave 的
   manifest 或 `acceptance.md`；结论不是「通过」的 Wave 不得合入 `release/<version>`。

评审依据与角色分离规则见
[independent-implementation.md](independent-implementation.md)。

## 扩展名冲突

同一个扩展名被多家厂商占用时，按「证据强度」而不是「谁先注册」决定归属。1.1.0
集中处理了三条，后续遇到同类问题照此办理：

| 冲突 | 处理 | 原因 |
|---|---|---|
| `.dat`：ENVI 立方体 / Horiba LabSpec 文本 / 轴优先表格 | ENVI 去掉 `.dat` 扩展名，改成二进制内容探测（含 NUL 或非 UTF-8 头部） | 扩展名分只有 100，探测器分 5000；纯扩展名会让 `envi-cube` 抢走两列文本 |
| `.img`：ENVI 立方体 / Hamamatsu ITEX | 两边都保留扩展名，Hamamatsu 用 ITEX 魔数（探测器分）胜出 | `EVF` 文件有真魔数，ENVI 立方体没有，魔数天然更强 |
| `.spc`：Thermo GRAMS / Bruker ESP / Shimadzu 原生 | GRAMS 用版本字节 + 头长，ESP 用 `DOS` 键 + 成对 `.par`，Shimadzu 走 OLE2 容器 | 三者都有内容证据，纯扩展名不参与决胜 |

原则：

1. 有魔数的一方写 `magic`，没有的一方写 `detector`；
2. 双方都只有扩展名时，靠 `priority` 让位，并在规格文档里写明「谁是兜底」；
3. 目录型格式（`.d`、`.raw`）必须 `supports_files=False`，否则会抢普通文件；
4. 每次调整冲突都要在对应格式文档的「检测」一节写清理由，并补一条反例测试。

## 验证

```bash
uv sync --all-packages
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run python tools/acceptance/check_1_1_0.py --strict
```

要求：

- 默认环境（不装任何 extra）全绿；可选格式的路径允许 skip；
- 需要可选依赖时另跑一次带 extra 的套件：
  `uv sync --all-packages --all-extras --frozen && uv run pytest -q`；
- 验收脚本的 `--regression` 会额外核对版本号、插件数与矩阵一致性；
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

一个 Wave 只有在以下条件全部满足时才合入 `release/<version>`：

1. patch 已应用，工作树干净；
2. `catalogue.json` 与 `docs/formats/README.md` 已由工具重新生成；
3. 新格式有规格文档（`docs/formats/<vendor>/<format>.md`）与 `provenance.md` 行；
4. `pytest`、`ruff check`、`ruff format --check` 全绿，验收脚本无 pending；
5. 没有新增 GPL/AGPL/EPL 依赖，`tools/oracles/` 未被改动；
6. 没有厂商样本混入；公开语料都有 `PROVENANCE.json` 记录；
7. `uv.lock` 干净，包版本与 CHANGELOG 一致。
