# Bruker TopSpin NMR（`.d/` 目录）

Format key: `bruker-topspin` · Plugin: `spectra-io-bruker-topspin` · Status: **experimental（合成样本，未用真实仪器文件验证）**

## 目录结构

TopSpin 一个测量就是一个目录，核心插件按目录探测（`supports_directories=True`，
`supports_files=False`，所以普通 `.d` 文件永远不会被认领）：

```
<name>.d/
├── acqus                采集参数（ASCII：##KEY= value）
├── fid                  一维原始 FID（int32，实/虚交错）
├── ser                  二维原始数据（本版只识别、不解析）
└── pdata/1/
    ├── procs            处理参数（SI、SW_p、SF、OFFSET、BYTORDP、NC_proc）
    ├── 1r               处理后实谱（int32，主信号）
    └── 1i               处理后虚谱（可选，不读）
```

## 探测

1. 目录必须有 `acqus`，且有 `fid` 或 `ser`（`directory_entries=("acqus", ("fid", "ser"))`）。
2. `acqus` 前 4 KB 必须以 `##` 开头（`directory_detector`），用来和同名目录的其它仪器区分。
3. 文件路径（`sample.d` 是普通文件）不会被本插件认领。

## Signal 语义（N1–N6）

| Signal | role | name | 轴 | 单位 |
|---|---|---|---|---|
| 处理后谱 `1r` | `sample` | `spectrum` | ppm | `ppm` |
| 原始 FID `fid` | `fid`（`ROLE_FID`） | `fid` | 时间 | `s` |

- 处理后谱是 **primary**；FID 是额外 Signal，不会覆盖主信号。
- 时域轴 `t_i = i / SW_h`，严格升序。
- 频域轴：`step = SW_p / (SI × SF)`，`ppm_i = OFFSET − i × step`；
  Bruker 从高 ppm 往低 ppm 存，我们统一翻成升序并记 `topspin.x.reversed=true`。
- `NC_proc` 是二进制缩放：存储值 × `2**NC_proc` 还原强度。
- 不使用 `unknown` role，也不靠 `axis.unit="s"` 反推语义。
- `dataset.select(role="fid")`、`dataset.fid`、`dataset.time_domain`、
  `dataset.to_table()["role"]` 都可用；`ROLE_FID`/`ROLE_TIME_DOMAIN` 由核心导出。

## 参数文件

- `acqus`/`procs` 都是 `##KEY= value` 或 `##$KEY= value`；不以 `##` 开头的行是上一个
  值的续行。
- 读取的 `acqus` 键：`TD`、`SW_h`、`SW`、`SFO1`、`BF1`、`O1`、`BYTORDA`、`AQ_mod`、
  `DSPFVS`、`DECIM`、`NUC1`、`PULPROG`、`SOLVENT`、`DATE`、`TIME`、`TITLE`。
- 读取的 `procs` 键：`SI`、`SW_p`、`SF`、`SFO1`、`OFFSET`、`BYTORDP`、`NC_proc`、
  `AXN`、`WDW`、`LB`、`PHC0`、`PHC1`。
- 字节序：`BYTORDA`/`BYTORDP` 0=小端、1=大端；缺省按 0。
- 所有原始键值都保留在 metadata 的 `acqus.*` / `procs.*` 下。

## 已知缺口

- 只读一维 `fid`；二维 `ser` 会明确抛 `FormatError`，不做猜测。
- 只读 `pdata/<n>/1r`，优先 `pdata/1`；不读 `1i`、不做相位/基线二次处理。
- 未验证 `OFFSET` 在特殊 `AQ_mod` 下的引用差异；公式按 TopSpin 处理手册的
  “OFFSET = 第一个数据点的 ppm” 实现。
- 没有真实仪器文件；`BYTORDA` 缺省、混合大小端与二维数据都需要真实样本回归。

## 合成样本

`tools/fixtures-gen/src/fixtures_gen/bruker_topspin.py` 生成完整 `.d/`：
`acqus`（TD/SW_h/SFO1）、交错 int32 `fid`、`pdata/1/{procs,1r}`。
