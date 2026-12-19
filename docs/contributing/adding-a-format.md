# 加一个格式

这是最主要的贡献方式。简单格式半天，麻烦格式几周。

## 1. 生成骨架

```bash
python tools/new-plugin.py --vendor acme --format acm
```

会生成：

```
packages/formats/acme/acm/pyproject.toml
packages/formats/acme/acm/src/spectra_io_acme_acm/{__init__,constants,reader}.py
packages/formats/acme/acm/tests/test_reader.py
tools/fixtures-gen/src/fixtures_gen/acme_acm.py
docs/formats/acme/acm.md
```

不需要修改根 `pyproject.toml`。workspace 的 `packages/formats/*/*` 通配符会自动
安装新包，核心通过 entry point 自动发现它。

## 2. 写读取器

```python
def read_acm(path: Path | str) -> Dataset:
    reader = ByteReader.from_path(path, format_name="acme_acm")
    ...
    return Dataset(x=Axis(x, unit="cm-1"), y=y, metadata=metadata)
```

要求：

- x 轴升序、y 转 float64、NaN 保留；
- 不认识的厂商字段全部进 metadata；
- 文件损坏时抛 `FormatError` 并带上偏移量；
- 不打印、不写文件、不联网。

结构常量写在 `constants.py`，这是唯一真源。

## 3. 描述检测方式

在 `__init__.py` 里给 `FormatPlugin` 填检测字段：

- 格式自有签名 -> `magic`，例如 `(b"WDF1",)`；
- 共享扩展名、需要看内容 -> `detector`；
- 生活在 OLE2/ZIP 等容器里 -> `container="ole2"`，**不要**把容器魔数写进
  `magic`；
- 只用扩展名兜底 -> `priority=PRIORITY_EXTENSION_ONLY`。

同时从 `spectra_io` 导入合适的 `PRIORITY_*` 常量。所有插件都必须显式声明
priority，否则注册契约测试会失败。

厂商插件**不要**声明 `fallback=True`：它只属于没有厂商签名的通用读取器（目前
只有 `csv`），作用是“所有厂商 detector 都没命中时由通用读取器接手”。注册契约
测试会拒绝带 magic / container 或使用厂商级 priority 的 fallback。

### 目录型格式（NMR、色谱等）

如果一次测量是一个目录而不是单个文件：

```python
plugin = FormatPlugin(
    ...,
    reader=read_dataset_dir,  # 仍然接收 Path，只是路径是目录
    supports_directories=True,
    supports_files=False,  # 目录专用，避免 .d/.raw 抢普通文件
    directory_entries=("acqus", ("fid", "ser")),
)
```

- 先声明 `directory_entries`（字符串=必须存在，元组=至少一个存在）；
  嵌套布局用 `directory_detector=facts -> bool`。
- `supports_files=False` 是纯目录格式的默认建议；它让同一个扩展名在文件路径上
  不参与判定。
- 目录插件同样要在 `tests/conformance` 里补合成目录样本、误判反例和
  `AmbiguousFormatError` 用例。

## 4. 写合成样本

```bash
python -m fixtures_gen acme-acm --out tests/fixtures/acme/acm/basic.acm
```

生成器必须确定性：固定种子、固定字段顺序、固定浮点格式，不带时间戳。
`fixtures_gen` 会按 `acme_acm.py` 的命名自动发现 `generate_acme_acm`，不需要
再改任何注册表。

## 5. 写文档

在 `docs/formats/<vendor>/<format>.md` 里写清容器结构、你依赖的字段及其
置信度，并在 [../provenance.md](../provenance.md) 登记出处。

### 来源问题（写文档前先回答）

- 规格来源的 URL、commit（或 tag）、查阅日期、许可是什么？
- 哪些是文件事实（字节 / 类型 / 含义），哪些只是参考实现的内部细节？后者不写进规格。
- 规格里有没有源码片段、逐行伪代码、对方的函数名/变量名/注释原文？有就删掉重写。
- 如果读过 GPL/AGPL 源码，是否只产出了事实，没有把代码、命名或结构带进实现？
- `manifest.json`、`docs/provenance.md`、`NOTICE` 是否登记了来源、置信度和宽松许可署名？

五条中有一条答不上来，先补规格，不要开始写 reader。完整规则见
[independent-implementation.md](independent-implementation.md)。

支持的格式矩阵 `docs/formats/README.md` 是生成物：

```bash
python tools/support-matrix/generate.py
```

不要手改；CI 会检查它是否过期。

没有真实样本、只靠公开结构事实写的插件必须声明 `experimental=True`，矩阵的
`Evidence` 列会自动标成 `synthetic samples (experimental)`。没有这个标记就不
会在矩阵里出现「合成样本」提示，等于对外宣称和已验证格式同级。

## 6. 测试

- 合成样本能读出预期数值；
- 轴单调、dtype 正确；
- 损坏文件抛 `FormatError`；
- 读写往返（如果有 writer）。

注册契约会自动覆盖新包：entry point、样本生成器、显式 priority、文档矩阵
缺一处都会让 pytest 失败。

## 7. 提 PR

CI 会跑 ruff、pytest、脚手架自检和支持矩阵一致性检查。一个 PR 只做一个格式，
review 最容易。
