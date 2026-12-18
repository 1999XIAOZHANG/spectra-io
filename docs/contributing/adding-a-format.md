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

## 3. 写合成样本

```bash
python -m fixtures_gen acme-acm --out tests/fixtures/acme/acm/basic.acm
```

生成器必须确定性：固定种子、固定字段顺序、固定浮点格式，不带时间戳。

## 4. 写文档

在 `docs/formats/<vendor>/<format>.md` 里写清容器结构、你依赖的字段及其
置信度，并在 [../provenance.md](../provenance.md) 登记出处。

## 5. 测试

- 合成样本能读出预期数值；
- 轴单调、dtype 正确；
- 损坏文件抛 `FormatError`；
- 读写往返（如果有 writer）。

## 6. 提 PR

CI 会跑 ruff、pytest、脚手架自检和支持矩阵一致性检查。一个 PR 只做一个格式，
review 最容易。