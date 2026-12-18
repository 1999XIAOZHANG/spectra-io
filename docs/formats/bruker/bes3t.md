# Bruker BES3T / ESP（EPR）

Format key: `bruker-bes3t` · Plugin: `spectra-io-bruker-bes3t` · Status: **experimental（合成样本，未用真实仪器文件验证）**

## 文件家族

EPR 数据总是成对出现，读任何一侧都需要另一侧：

| 文件 | 角色 | 内容 |
|---|---|---|
| `.dsc` | 描述符（ASCII） | BES3T 的 `#DESC` / `#SPL` 层，维度、字节序、数据类型、坐标 |
| `.dta` | 数据（无头） | 裸数组，类型由 `.dsc` 的 `IRFMT` 决定 |
| `.par` | 参数（ASCII） | legacy ESP/WinEPR 的 `KEY value` 行 |
| `.spc` | 数据（无头） | WinEPR 为 float32 小端；老 ESP/ECS 为 int32 大端 |

`.spc` 与 GRAMS/Galactic、Shimadzu UVProbe 冲突，`.dsc` 与热分析（TA DSC）冲突。
因此插件**不声明** `.dsc`/`.spc` 扩展名：`.dsc` 只能靠 `#DESC` + `IKKF` 内容探测，
`.spc` 永远通过 `.par` 进入，裸 `.spc` 不会被本插件认领。

## BES3T 结构

```
#DESC 1.0        ← 层头；#SPL / #DSL / #MHL 同理
*DESC            ← * 开头为注释
BSEQ  LIT        ← BIG / LIT
IKKF  REAL       ← REAL / CPLX
IRFMT F          ← C/S/I/F/D → int8/int16/int32/float32/float64
IIFMT F
XTYP  IDX        ← IDX（线性）/ IGD（非线性，需要伴生文件）/ NTUP（不支持）
XPTS  256
XMIN  330.0
XWID  20.0
XUNI  mT
```

- 层头 `#NAME version`；键值行是 `KEY<TAB>value`，行尾 `\` 表示续行；`.DVC` 是
  `#DSL` 层的设备块。
- 数据元素数 = `XPTS × YPTS × ZPTS`；`IKKF=CPLX` 时 `.DTA` 中是实/虚交错，
  元素数翻倍，我们读取实部作为主信号并在 metadata 记 `bes3t.complex=true`。
- 线性轴 `linspace(XMIN, XMIN+XWID, XPTS)`；`IGD` 需要 `.XGF` 等伴生坐标文件，
  本版不读；`NTUP` 直接拒绝。
- `BSEQ`、`IKKF`、`IRFMT`、`XPTS` 缺一即 `FormatError`，不做默认假设。

## ESP / WinEPR 结构

- `.par` 是 `KEY value` 行，`*` 注释，CR/LF/CRLF 均可。
- `DOS` 行存在 → WinEPR/Simfonia，`.spc` 为 **float32 小端**；
  否则 → ESP/ECS，`.spc` 为 **int32 大端**（`BSEQ=LIT` 时按小端）。
- `ANZ` 总点数；`XPTS`/`XPLS`/`SSX` 与 `YSPEC`/`YPLS`/`SSY` 给二维尺寸；
  `RES`/`REY` 是覆盖值。
- `JSS` 位域：bit 5（16）= 复数，bit 13（4096）= 二维。
- 坐标优先级：ENDOR `GST + GSI·i` → EMX `XXLB/XXWI` → `XMIN/XWID`。

## 坐标与单位

- 磁场统一换算到 `mT`（`G`×0.1、`T`×1000），时间统一到 `s`；
  原始单位保留在 `bes3t.x.unit_original` / `esp.x.unit_original`。
- 轴统一升序；EPR 场扫描通常本来就升序。
- EPR 信号 role 为 `sample`，不是 NMR 的 `fid`：`.DSC/.DTA` 存的是场域谱，
  时域瞬态才用 `fid`/`time_domain`。

## 已知缺口

- 只支持一维/二维；三维用 `("x", "series")` 展平并记 `bes3t.series.flattened_z`。
- BES3T 非线性轴（`IGD`）与 `NTUP` 未实现。
- 复数的虚部只记录“存在”，未作为第二条 Signal 暴露。
- ESP 的 `phasefile`/`datdir` 处理后谱未读；本插件只读原始谱。
- 没有真实仪器文件；扩展名冲突、字节序与 WinEPR/ESP 判定都需要真实样本回归。

## 合成样本

`tools/fixtures-gen/src/fixtures_gen/bruker_bes3t.py` 生成确定性 `.dsc/.dta` 与
`.par/.spc` 对；覆盖 REAL/CPLX、BIG/LIT、WinEPR float32 与 legacy int32。
