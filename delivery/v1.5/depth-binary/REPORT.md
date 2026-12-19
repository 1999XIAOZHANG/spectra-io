# v1.5.0 二进制格式深度批次（depth-binary）

- 基线：`main` / `323112d`（v1.4.0）
- 工作分支：`trae/agent-bcbfdcc818b3b1b6`
- 提交：`6e3c829eaa680e4861e3c8715b2bc76e827a4c86`
- 补丁：`depth-binary-1.5.0.mbox`（git format-patch，单提交）
  - sha256 `098f71c79b95fee5a50a0c00056b6e2003ebed7e4ccef815adf110463d49648e`
  - 已在 `323112d` 的干净克隆上 `git apply --check` + `git am` 通过（得到 `18f2ad5`）

## 1. Bruker OPUS：一个数据块一条 Signal

- 角色来自块类型位域，与文件顺序无关：
  - `pos3 == 2` → `interferogram`（`pos1 == 2` 时名为 `background_interferogram`，否则 `sample_interferogram`）；
  - `pos1 == 2`（参考光束）→ `background`；
  - 其余 → `sample`，名称取 `pos3`（`absorbance` / `transmittance` / `spectrum` …）。
- 主信号按块类型排序：吸光度（`pos3=4`）→ 透过率（`5`）→ 原始谱（`1`）→ 其余，
  同档按 `pos1`；因此把样品块放在文件最后，主信号仍是样品谱（有测试）。
- 每条 Signal 用自己块的 `FXV`/`LXV`/`NPT`/`DXU` 重建 X 轴，所以干涉图可以是
  `points` 轴而样品谱是 `cm-1`。
- metadata 保留完整块类型：`opus.blocks[*].pos0..pos5`、`beam`、`quantity`、
  `signal`、`role`；另加 `opus.signals`（每条 Signal 的角色/名称/点数/单位）与
  多块时的 `opus.signal_roles`。
- `NPT == 0` 或空载荷块跳过；全部为空才报 `FormatError`。

## 2. Thermo OMNIC：`.srsx` 与容器审计

- 容器由内容决定：`Spectral Data File` + 单谱头 → `spa`，多谱头 → `spg`，
  `Spectral Exte File` → `series`。扩展名只做事后对照：
  `omnic.container` / `omnic.extension` / `omnic.extension_matches_content`，
  不一致时写 `omnic.extension_mismatch`，不重命名、不换读取路径。
- `.srsx` 按 `Spectral Exte File` 签名 + `.srs` 载荷读取，写
  `omnic.series_variant="srsx"` 与 `omnic.navigation_axis_decoded=false`。
- role 映射经审计：key 3 → `sample`（主信号）；key 102 → `interferogram`（`name=sample`）；
  key 103 → `background`（`name=background`）；长度 0/不足 4 字节的干涉图块忽略。
- 边界测试：`spg` 谱头/数据数量不符、锚点不足 3 个、空干涉图、签名错误、
  内容与后缀交叉错配（`.spg` 内容 + `.spa` 后缀、`.spa` 内容 + `.srsx` 后缀）。

## 3. Avantes 二进制：legacy 五变体 + AVS8 变体

- Legacy `.trm/.abs`：载荷 `>= 3×点数` 走 scope+white+dark 三通道；`== 点数`
  视为单通道已处理值（`avantes.channel_layout="single-channel"`，缺失通道写入
  `avantes.missing_channels`）；介于两者之间直接 `FormatError`，不猜。
- Legacy `.roh/.drk/.ref`：单通道 raw，角色分别为 `sample`/`background`/`reference`，
  五个扩展名都有路由与角色测试。
- AvaSoft 8：载荷向量数由声明的子文件跨度界定（`(end - 322) / (点数×4)`，上限 4）。
  `AVS82` 的 2 条（x+scope）与 3 条（再加 dark）变体现在可读；处理模式仍要求 4 条，
  缺一条即 `FormatError`，不伪造白/暗参考。实际条数与缺失通道写入
  `avantes.payload_vectors` / `avantes.missing_payload_vectors`。
- 积分时间、探测器温度、平均次数（AVS8 另加 SPC 日期、注释）偏移未验证：每个键显式
  写 `None`，原因写进 `avantes.unresolved_fields`，不猜值。

## 测试

| 命令 | 结果 |
|---|---|
| `uv run pytest -q` | **1000 passed, 56 skipped**（基线 951/56） |
| 三个插件包内测试 | 47 passed |
| 三个新 conformance 文件 | 24 passed |
| `test_registration.py` + `test_corpus_provenance.py` | 17 passed |
| `uv run ruff check .` | All checks passed |
| 干净克隆 `323112d` 上应用 mbox | `git apply --check` / `git am` 均通过 |

新增测试：包内 +24（OPUS 6、OMNIC 8、Avantes 10），conformance +24。

## 约束

- 未新增运行时依赖（仍只有 numpy）。
- 未改 `Dataset`/`FormatPlugin`/entry-point 契约，未动共享 `ole.py`/`binary.py`/`table.py`。
- 未改 `docs/formats/catalogue.json`、`docs/formats/README.md` 支持矩阵、根 README、`uv.lock`。
- `.srsx` 因此没有加进 `plugin.extensions`（矩阵会随之变化）；它由
  `Spectral Exte File` 签名被选中，读取行为已完整。矩阵下次 regenerate 时可安全加入。
- 无真实样本可用：未提交厂商样本，`tests/corpus/external/manifest.json` 保持为空。

## 风险

1. OPUS 角色是块类型的简化映射；非常规 beam/quantity 组合会落到 `sample` 而不是拒绝，
   原始六位域仍保留在 `opus.blocks`。
2. OPUS 同类型多块的 status 配对在 `MNY`/`MXY` 无法区分时取第一份，不推测扫描序号。
3. `.srsx` 没有观察到独立签名，真实文件若签名不同则无法识别；置信度 unknown/L1。
4. `.srsx` 的 ORGN/WMAP 导航数组未解码（显式标记）。
5. Avantes legacy 单通道靠长度判定；恰好 2×点数 的异常载荷会被拒绝而不是解释。
6. AVS8 少通道文件若声明跨度短于真实载荷，会按声明少读并记录缺失通道，不会越界。
7. Avantes 的积分时间/温度等字段仍是 unknown；显式 `None` 避免被误当 0。
8. 三个格式均为合成样本（L1），未用真实仪器文件交叉验证。

## 后续

- 发布时统一 bump 版本并重算 `uv.lock`。
- 支持矩阵 regenerate 时把 `.srsx` 加入 `thermo-omnic` 扩展名，并更新 catalogue 里
  “`.srsx` pending” 的说明。
- 拿到真实 `.srsx` / `AVS82` / OPUS 多块文件后补 external manifest 并升置信度。
