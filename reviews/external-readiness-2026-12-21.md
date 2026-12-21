# spectra-io 对外成品审查（main @ `0e969bd`，版本 1.6.0）

审查人：产品经理（只读审查）
范围：新访客第一眼可见的对外物料 —— 双语 README、安装步骤、功能示例、支持矩阵、文档索引、包内 README、Issue 模板、SECURITY、CI 与发布状态。
方式：静态核对 77 个 `pyproject.toml`、72 个 `spectra_io.formats` entry point、`docs/formats/catalogue.json`、生成器与 CI；未运行测试、未改动任何产品文件、未 commit / push。

> 本报告本身是审查产物，位于 `reviews/`（untracked）。发版前请删除或移出仓库，避免触发 `tools/release/check_clean.py` 的"发布树洁净"预期。

## 0. 数量口径（后文统一使用）

代码里有三个不同的"格式数"，README 目前混用了：

| 口径 | 事实 | 来源 |
|---|---|---|
| FormatPlugin（reader/writer 插件） | **72** | `spectra_io.formats` entry points 计数 |
| 格式发行包（distribution） | **73** | `packages/formats/*/*/pyproject.toml`，含只注册拒绝规则的 `spectra-io-rejections` |
| catalogue `implemented` 格式记录 | **74** | `docs/formats/catalogue.json`；`erdas-lan` 与 `delimited-tables` 复用 `envi-cube`、`csv` 的包 |
| catalogue 全部记录 | 81（74 implemented / 3 covered / 2 rejected / 1 research / 1 archived） | 同上 |
| 声明 `experimental=True` 的插件 | **32**（仅合成样本） | 修 14 个包 README 时见问题 P1-5 |

## 1. 通过项

| # | 检查项 | 结论与证据 |
|---|---|---|
| 1 | 中英双语定位 | 两份 README 段落一一对应（banner → 一句话定位 → Why → Install → Quick start → 支持矩阵 → CLI → 文档 → 贡献 → 许可），命令、包名、表格行列一致；顶部互链 `[English](README.md) \| [简体中文](README.zh-CN.md)` |
| 2 | 首屏信息 | 一句话把"多厂商/多技术 → 同一个 `Dataset`"讲清（`README.md#L14`）；随后 5 条差异点都是可核查事实（内容嗅探、numpy-only、一格式一包、MIT、entry point），不是形容词堆砌 |
| 3 | 源码安装步骤 | `README.md#L28-L42`：明确写"not published to PyPI"，给出 `git clone` → `uv sync --all-packages` → `uv run spectra-io formats`，并说明 `uv run` 与 path 依赖两种用法；无 `pip install spectra-io*` 残留（根 README 范围内） |
| 4 | 功能示例可执行 | `read_dataset` / `write_dataset` 签名（`packages/core/src/spectra_io/api.py#L41`、`#L100`）、`Dataset.x/.y/.n_points/.n_series`（`model.py#L436-L467`）、`Provenance.format_name`（`model.py#L106`）全部存在；CLI 六个子命令及 `--json/--csv/--format/--to/--out` 与 `packages/cli/src/spectra_io_cli/main.py#L28-L56` 完全对应 |
| 5 | 支持矩阵可维护 | `docs/formats/README.md` 由 `tools/support-matrix/generate.py` 生成，CI 强制 `git diff --exit-code`（`.github/workflows/ci.yml#L103-L106`）；矩阵 72 行与 72 个 entry point 一一对应，包名列无悬空 |
| 6 | 版本号一致 | `packages/` 下 77 个 `pyproject.toml` 版本全部为 `1.6.0`，`spectra_io.__version__ = "1.6.0"`（`packages/core/src/spectra_io/__init__.py#L118`），`CHANGELOG.md#L8` 一致 |
| 7 | 链接不悬空 | 对 `README.md`、`README.zh-CN.md`、`docs/README.md` 的相对链接逐一解析，0 处缺失 |
| 8 | 文档深度 | 73 篇逐格式字节级规格 + `capabilities.md`（逐格式缺口）+ `provenance.md`（许可与来源）+ 3 篇架构文档 + 贡献/夹具政策；MIT + NOTICE + SECURITY + CODE_OF_CONDUCT 齐全 |
| 9 | 限制主动披露 | `README.md#L96` 点名 mzML 仅 MS1、MAT v7.3 需 extra、ASM 只写；矩阵有 `Evidence` 列标注 experimental，并写明"- 不代表已用真实样本验证" |
| 10 | 无内部术语（README 范围） | 两份 README 内 grep `agent` / `批次` / `batch` / `tools/` / `生成器` / `catalogue` 均无命中；未出现内部流程、角色分工、共享目录路径 |

## 2. 问题清单

级别定义：P0 = 新访客会直接踩空或拿到错误指令；P1 = 与代码/事实冲突，影响可信度；P2 = 影响体验或一致性。

### P0

| ID | 位置 | 问题 | 建议 |
|---|---|---|---|
| P0-1 | `packages/formats/*/*/README.md#L20`、`packages/meta/spectra-io/README.md#L3-L6, #L20-L26`（共 75 个包 README） | 仍在教用户 `pip install spectra-io-bruker-opus` / `pip install spectra-io` / `pip install spectra-io-core`。1.6.0 已停止 PyPI 发布，这些命令 100% 失败。1.6.0 的清理只改了根 README 和 `publish.yml` | 全部替换为源码安装：`uv sync --all-packages`（整仓）或 `uv pip install -e packages/formats/bruker/opus`（单包）；`packages/meta/spectra-io/README.md` 的 "All-in-one install" 段落应改为"从 checkout 安装 meta 包"。同时改 `tools/new-plugin.py` 模板，避免新包继续生成 pip 指令，并在 `tools/release/check-metadata.py` 增加一条"包内 README 不得出现 `pip install spectra-io`"的门禁 |
| P0-2 | 远端 refs：tag 止于 `v1.5.0` | `CHANGELOG.md#L8` 已写 `[1.6.0] - 2026-12-21`，但 `git ls-remote --tags` 无 `v1.6.0`，即没有对应 GitHub Release。停发 PyPI 后，Release 页面是唯一"可下载版本"入口，现在等于 1.6.0 无处可下 | 打 `v1.6.0` tag 并建 Release；notes 直接取 CHANGELOG 1.6.0 小节，首行写明"Not on PyPI — install from source"，附 `uv build` 产出的 sdist/wheel 包（否则用户只能 clone） |

### P1

| ID | 位置 | 问题 | 建议 |
|---|---|---|---|
| P1-3 | `README.md#L12`、`README.md#L14`、`README.md#L33`（`README.zh-CN.md#L12/#L14/#L33` 同） | 三处数字三个口径：badge/定位写 `70+`，安装注释写 `all 73 format plugins`，而代码是 72 插件 / 73 发行包 / 74 条格式记录。新访客对照矩阵（72 行）与注释（73）会认为文档不可信 | 统一为可核对表述：`72 format plugins in 73 distributions`（安装注释），定位句改 `70+` 为 `72` 或 `74`；并把这两个数字改为生成（见第 3 节） |
| P1-4 | `docs/assets/banner.svg#L66`；`README.zh-CN.md#L1-L3` | banner 里写死 `PRE-1.0`，而项目已是 1.6.0 —— 图片内的过期信息没人会 grep 到，这是"用图片承载事实"的直接代价。另外中文 README 复用英文 banner（`One API for spectroscopy...`），中文首屏出现英文标语 | 把 `PRE-1.0` 从 SVG 移出，改成 README 正文一行（如 `Status: alpha, API may change before 2.0`）；中文页换成本地化 SVG 或干脆去掉 banner，用 H1 + 一句话副标题 |
| P1-5 | 14 个包 README 的 `Status` 行（`#L15`）：`agilent/uvprobe`、`avantes/ascii`、`bruker/dpt`、`consumer-physics/scio`、`emsa/msa`、`envi/sli`、`horiba/labspec`、`jasco/jws`、`perkinelmer/sp`、`shimadzu/uvprobe`、`spectral-evolution/sed`、`standards/npy`、`standards/spectral-table`、`usgs/aref` | 这些插件在代码里是 `experimental=True`（仅合成样本），矩阵也标了 `synthetic samples (experimental)`，但包 README 写 `Status \| stable`。同一个格式两处结论相反 | 由插件属性生成 Status（`experimental=True` → `experimental (synthetic samples only)`），或直接删掉该行改为指向矩阵；顺带统一 18 个已写 experimental 的包 |
| P1-6 | `.github/ISSUE_TEMPLATE/bug_report.yml#L8-L18` | Format 下拉只有 8 个格式 + other（bruker-opus、thermo-grams、thermo-omnic、perkinelmer-sp、jasco-jws、renishaw-wdf、agilent-uvprobe、horiba-labspec），而插件有 72 个。用户报 Bug 只能选 other，等于没有分类 | 短期：改成 `type: input` 必填（自由填写插件名），或按技术列 10 个高频格式 + other；长期：由 `catalogue.json` 生成下拉候选并在 CI 校验（Issue Form 是静态 YAML，可用脚本生成块） |
| P1-7 | `SECURITY.md#L10` | 支持版本表写 `1.5.x \| yes`、`< 1.5 \| no`，当前是 1.6.0，1.6.x 反而被标成不支持 | 改为 `1.6.x yes` / `< 1.6 no`；建议把这张表纳入发版 checklist（该 checklist 目前只查 pyproject/CHANGELOG/README） |
| P1-8 | `tools/support-matrix/generate.py#L59`、`#L93`、`#L96-L98`；`docs/README.md` 全文 | 英文 README 的 "exhaustive inventory" 与 "Documentation index" 直链到一个中文文档树：矩阵表头是 `## 已实现` / `## 不读取的格式`，`docs/capabilities.md`、`docs/architecture/data-model.md` 等也是中文。英文读者点进去体验断裂 | 至少让生成物双语：矩阵用 `## Implemented` + `## Not read`（或 `已实现 / Implemented`），列名保持英文；`docs/README.md` 与 `capabilities.md` 增加英文摘要段或英文镜像。若要维持"文档中文优先"，就在英文 README 的文档表里注明 `docs are written in Chinese` |
| P1-9 | `README.md#L94-L96`（`README.zh-CN.md#L93-L95`） | "Coverage is deliberately uneven" 只举了 mzML/MAT/ASM 三个例子，没有说"72 个插件里 32 个只有合成样本验证"。首屏的 "opens the files that Bruker, Thermo... produce" 会让新访客高估成熟度 | 在限制段补一句可核查数字：`32 of 72 readers are marked experimental=True: they are validated against synthetic fixtures only.`（数字由生成器提供），并链到矩阵 `Evidence` 列 |

### P2

| ID | 位置 | 问题 | 建议 |
|---|---|---|---|
| P2-10 | `README.md#L42`（`README.zh-CN.md#L41`） | 写 "requires Python 3.10 to 3.13"，但 `requires-python = ">=3.10"`，3.14 环境下 pip/uv 不会拒绝安装；徽章也写 `3.10–3.13` | 二选一：元数据收紧为 `>=3.10,<3.14`，或文案改为 "Tested on Python 3.10–3.13"（更推荐后者，numpy-only 代码通常能跑 3.14） |
| P2-11 | `tools/support-matrix/generate.py#L25`、`#L71` | 生成物首行只有 `# Format support matrix`，没有"请勿手改"提示；`plugin.name.replace("-", "-")` 是空操作，包名靠 `spectra-io-` + 插件名字符串拼接，一旦某插件名与发行包名不同就会渲染错 | `HEADER` 加 `<!-- generated by tools/support-matrix/generate.py; do not edit -->`；包名改为从插件对象/entry point 的 distribution 读取，而非字符串拼接 |
| P2-12 | `CONTRIBUTING.md#L11` 与 `README.md#L139` | 贡献步骤一处 `uv sync`，一处 `uv sync --all-packages`。只用 `uv sync` 时 77 个 workspace 包不会全装，插件 entry point 缺失，新贡献者第一步就可能看到大量 skip/失败 | 统一为 `uv sync --all-packages`（与 CI 一致），必要时补 `uv run pytest -q -rs` |
| P2-13 | `README.md#L122-L130`（`README.zh-CN.md#L121-L129`） | 文档索引缺 1.6.0 新增的 `docs/architecture/lazy-loading.md`（`docs/README.md#L9` 已收录）。1.6.0 的头号特性在 README 文档表里看不到 | 补一行 lazy-loading，或让文档表由 `docs/README.md` 生成，避免两处维护 |
| P2-14 | `docs/release/clean-release-checklist.md#L43`、`#L57`、`#L65`；`docs/README.md` 未链接 | 公开仓库里保留了一份内部流程文档，内含 `Agent/角色分工`、`批次补丁`、`共享目录路径` 等团队工作痕迹；且第 1 条要求"README 徽章写版本号"，与现状（无版本徽章）不符 | 移出公开树（放共享目录/私有仓库），或删掉内部条目只保留"洁净检查规则"；如保留，修掉版本徽章这条过期要求 |
| P2-15 | `README.md#L16`（`README.zh-CN.md#L16`） | "It also writes the open formats ... — CSV, JCAMP-DX, NumPy `.npy`, Allotrope ASM and Thermo GRAMS `.spc`."：GRAMS `.spc` 是厂商私有格式，与 "open formats" 并列导致语义矛盾 | 改为 "It also writes CSV, JCAMP-DX, NumPy `.npy` and Allotrope ASM, plus Thermo GRAMS `.spc`." |
| P2-16 | `docs/capabilities.md#L10` 与 `#L50` | 正文说"目前有 4 个格式属于[真实样本]"，但表里 OpenSpecy 标"合成样本 + 1 个真实文件"，实际是 5 个 | 二选一：把 OpenSpecy 计入并改为 5，或明确"4 个格式有可再分发真实样本，OpenSpecy 另有 1 个真实文件抽查" |
| P2-17 | `README.md#L67-L69`（`README.zh-CN.md#L66-L68`） | 示例注释 `print(ds.provenance.format_name)  # thermo-grams`：`.spc` 同时被 `spectra-io-shimadzu-native` 认领，Shimadzu 的 `.spc` 会得到别的 format_name | 注释改成 `# e.g. thermo-grams`，避免把示例输出当成契约 |

## 3. 免图片 badge + 自动更新矩阵：可行性与具体改法

### 3.1 结论

**可行，且成本比想象低。** 仓库已经具备三块基础设施：`tools/support-matrix/generate.py` 能枚举全部插件；CI 已有"矩阵必须是最新的"job（`.github/workflows/ci.yml#L103-L106`）；生成器只 import 插件模块，而可选依赖（h5py/pyarrow/openpyxl）都是函数内 import（已验证无顶层导入），所以 `uv sync --all-packages` 就能在 CI 里跑起来，不需要 extras。

**当前 badge 的实际问题**（也正是换掉它们的理由）：

- `formats-70+` 是手写静态值，代码已是 72 插件 / 74 条格式记录，属于已经发生的漂移；
- shields.io 是第三方图片请求，离线镜像、终端、纯文本渲染、读屏器里都不可见；
- 图片里的字无法 grep，也无法翻译 —— banner 里的 `PRE-1.0`（`docs/assets/banner.svg#L66`）就是活证据；
- 中文 README 复用英文图片，双语定位在首屏就断了一半。

### 3.2 改法（三步，均不新增运行时依赖）

**第 1 步：把 README 的 4 个 badge 换成一个可生成的表格块。**
在 `README.md#L9-L12` 原位替换为下面这段（中文页用对应译文），并保留 marker 供生成器覆写：

```markdown
<!-- support-summary:start -->
| At a glance | |
|---|---|
| Python | 3.10 – 3.13 (CI matrix; tested on all four) |
| License | [MIT](LICENSE) |
| Formats | 72 reader plugins · 74 tracked formats · 73 distributions |
| Techniques | FT-IR · Raman · UV-Vis · NIR · XRD · XPS · NMR/EPR · MS · imaging · chromatography |
| Install | from a checkout: `uv sync --all-packages` (not on PyPI) |
| CI | [workflow status](https://github.com/1999XIAOZHANG/spectra-io/actions/workflows/ci.yml) |
| Version | 1.6.0 · [CHANGELOG](CHANGELOG.md) |
<!-- support-summary:end -->
```

中文页同结构，标签换成 `概览 / Python / 许可证 / 格式 / 技术 / 安装 / CI / 版本`。GitHub 渲染 Markdown 表格没有样式能力，但可读性、可检索、可翻译都优于图片；如果坚持 HTML `<table>`，注意 GitHub 会剥离 `style` 属性，只能靠 `<b>`/`<td>` 排版，收益不如 Markdown 表格。

**关键取舍：CI 状态没有"无图实时"方案。** 全去图时，CI 一行只能写成文字链接（"runs on every push/PR"）；如果要保留实时状态，就只留 GitHub 官方那一个动态徽章（`actions/workflows/ci.yml/badge.svg`），其余三个（python/license/formats）全部表内文化 —— 这是"零漂移 + 最少量图片"的折中，推荐这一档。

**第 2 步：让生成器同时产出这段表格。**
在 `tools/support-matrix/generate.py` 增加（骨架）：

```python
SUMMARY_START = "<!-- support-summary:start -->"
SUMMARY_END = "<!-- support-summary:end -->"
README_TARGETS = (("README.md", "en"), ("README.zh-CN.md", "zh"))

def support_counts() -> dict[str, int]:
    plugins = discover()
    catalogue = load_catalogue()
    return {
        "plugins": len(plugins),
        "experimental": sum(1 for p in plugins if p.experimental),
        "formats": sum(1 for e in catalogue["entries"] if e.get("our_status") == "implemented"),
        "distributions": len(list(FORMATS_DIR.glob("*/*/pyproject.toml"))),
    }

def render_summary(counts: dict[str, int], lang: str) -> str:
    ...  # 按 lang 选择标签，数字全部来自 counts

def update_readme(path: Path, block: str) -> None:
    text = path.read_text(encoding="utf-8")
    head, rest = text.split(SUMMARY_START, 1)
    _, tail = rest.split(SUMMARY_END, 1)
    path.write_text(f"{head}{SUMMARY_START}\n{block}\n{SUMMARY_END}{tail}", encoding="utf-8", newline="\n")
```

`main()` 里在写完矩阵后逐个调用 `update_readme`，并把 `print` 改成报告三类数字，方便 CI 日志核对。同步在 `HEADER` 加上"生成物、勿手改"注释。

**第 3 步：CI 分两条腿 —— PR 上校验、main 上刷新。**

- 校验（已有 job 扩展，`.github/workflows/ci.yml#L103-L106`）：

```yaml
      - name: The support matrix and README summary must be up to date
        run: |
          uv run python tools/support-matrix/generate.py
          git diff --exit-code docs/formats/README.md README.md README.zh-CN.md
```

- 刷新（新增 `.github/workflows/support-matrix.yml`，建议开 PR 而不是直推 main，符合本仓库"删除/改文档单独 review"的规则）：

```yaml
name: Refresh support matrix
on:
  push:
    branches: [main]
    paths: ["packages/formats/**", "docs/formats/catalogue.json", "tools/support-matrix/**"]
  workflow_dispatch:
permissions:
  contents: write
  pull-requests: write
jobs:
  refresh:
    if: github.actor != 'github-actions[bot]'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with: {enable-cache: true}
      - run: uv sync --all-packages --locked
      - run: uv run python tools/support-matrix/generate.py
      - uses: peter-evans/create-pull-request@v6
        with:
          commit-message: "docs: refresh format counts and support matrix"
          title: "docs: refresh format counts and support matrix"
          branch: bot/support-matrix
          delete-branch: true
```

注意事项：

- `if: github.actor != 'github-actions[bot]'` + `paths` 过滤，防止 bot 提交再次触发自己的 workflow 造成循环；
- 生成器要 import 全部插件，job 必须 `uv sync --all-packages`（约 1 分钟），`--locked` 保证不悄悄改 `uv.lock`；
- 若仓库开了 main 分支保护，`git push` 直推会失败，所以走 `create-pull-request`；这也让数字变化有人工 diff 可看；
- 回滚成本低：删掉 workflow、把 marker 之间改回静态表格即可，不影响任何包。

### 3.3 不建议的做法

- 用 shields.io 的 `dynamic/json` 端点读取仓库内文件：仍是外部图片，且 GitHub Camo 有缓存，数字更新延迟不可控；
- 在 README 里写"见矩阵"却不给数字：首屏失去"覆盖最全"这一核心卖点的可量化证据；
- 让 Action 直接改写 `docs/formats/README.md` 之外再生成一套"人读版矩阵"：两套矩阵必然再次漂移。

## 4. 对外成品还缺什么

按"新访客从看到仓库到真正用起来"的顺序：

1. **GitHub Release + tag `v1.6.0`**（P0-2）。停发 PyPI 后这是唯一的版本化分发入口；Release 附 sdist/wheel，notes 里说明安装方式与"ASM 只写、32 个插件仅合成样本"等边界。
2. **`examples/` 目录**（当前仓库没有）。README 只有 5 行快速开始，没有可运行脚本；建议 `examples/quickstart.py`、`examples/convert_spc_to_jdx.py`、`examples/batch_convert.py`，样本用 `tools/fixtures-gen` 生成的合成文件，README 增加 "Examples" 一行链接。这是"最全格式"卖点最有效的转化路径。
3. **修 Issue 模板**（P1-6）+ 新增 `.github/ISSUE_TEMPLATE/config.yml`（指向 Discussions / Security advisory / 文档）。
4. **包内 README 全面去 PyPI 化**（P0-1，75 个文件），并让 `tools/new-plugin.py` 模板与 `check-metadata.py` 门禁同步。
5. **文档语言策略**（P1-8）：要么矩阵/索引/capabilities 至少双语表头与摘要，要么在英文 README 明确"docs 以中文为主"。当前"英文 README + 全中文 docs"是双语定位最大的裂缝。
6. **成熟度声明**（P1-4、P1-5、P1-9）：版本 1.6.0、classifier `Development Status :: 3 - Alpha`、banner `PRE-1.0`、14 个包 README `stable` 四种说法并存。建议在 README 首屏固定一行 `Status: alpha — API may change before 2.0`，其余全部由生成器/属性派生。
7. **`SECURITY.md` 版本表更新**（P1-7），并把该表纳入发版 checklist。
8. **可选但值得**：`CITATION.cff`（科研用户引用）、`docs/comparison.md`（vs RosettaSciIO / SpectroChemPy / nirs4all-formats，说明零依赖、MIT、单格式深度与许可边界 —— 这是"覆盖最全"最需要的竞品锚点）、`docs/` 静态站点（现在只能读 GitHub Markdown）。

## 5. 建议执行顺序

| 顺序 | 动作 | 负责 | 验收 |
|---|---|---|---|
| 1 | 打 `v1.6.0` tag + Release（含构建产物） | 发布工程师 | Release 页面可下载，notes 与 CHANGELOG 一致 |
| 2 | 75 个包 README 去 PyPI + 14 个 Status 修正 + 模板/门禁 | 文档 + 发布工程师 | `grep -r '^pip install' packages` 为 0；Status 与 `experimental` 一致 |
| 3 | README 数字口径统一 + 免图表格 + 生成器/Action | 文档 + 架构师 | CI 校验通过；改一个插件后 Action 自动开 PR 更新数字 |
| 4 | banner 去 `PRE-1.0`、中文页本地化或去图 | 文档 | 首屏无过期信息，中英页面语言一致 |
| 5 | Issue 模板、SECURITY、CONTRIBUTING 步骤对齐 | 产品 + 发布工程师 | 模板覆盖 72 插件；SECURITY 写 1.6.x |
| 6 | `examples/`、文档双语、对比页 | 产品 | 新访客 10 分钟内跑通第一个示例 |
