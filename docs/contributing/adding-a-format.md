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

支持的格式矩阵 `docs/formats/README.md` 是生成物：

```bash
python tools/support-matrix/generate.py
```

不要手改；CI 会检查它是否过期。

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
