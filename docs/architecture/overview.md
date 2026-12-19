# Architecture overview

## The tree

```
spectra-io/
├─ packages/
│  ├─ core/                   spectra-io          模型/注册表/嗅探/API
│  ├─ cli/                    spectra-io-cli      命令行
│  └─ formats/                厂商 → 格式
│     ├─ standards/jcamp-dx/  spectra-io-jcamp-dx
│     ├─ bruker/opus/         spectra-io-bruker-opus
│     ├─ thermo/grams/        spectra-io-thermo-grams
│     ├─ thermo/omnic/        spectra-io-thermo-omnic
│     └─ renishaw/wdf/        spectra-io-renishaw-wdf
├─ packages/bundles/thermo/    spectra-io-thermo   厂商合集（无代码）
├─ tools/
│  ├─ fixtures-gen/           合成样本生成器
│  ├─ new-plugin.py           新插件脚手架（脚本）
│  ├─ support-matrix/         支持矩阵生成器
│  ├─ integration/            catalogue 合并工具
│  ├─ oracles/                隔离 venv 里的对拍 probe（可选）
│  └─ release/                发布树洁净检查
├─ tests/
│  ├─ conformance/            跨插件一致性
│  ├─ fixtures/               合成样本
│  ├─ corpus/                 公开语料与外部清单
│  └─ oracle/                 对拍用例（默认 skip）
├─ docs/
└─ .github/workflows/         CI
```

## 为什么源码按厂商分组，包按格式拆

这两件事不矛盾：**目录树是给人看的，包边界是给 pip 看的。**

- 找代码的人按厂商找（"我要接 Bruker"），所以源码树按厂商分层；
- 装包的人按需要装（"我只要 .spc"），所以一个格式一个发行包；
- 厂商合集包（`packages/bundles/`）补上"我要装 Thermo 全套"这个需求。

GRAMS（.spc/.spn）和 OMNIC（.spa/.spg/.srs）是两代完全不同的软件、两类用户，
捆在一个包里会让改一个 bug 变成重发整个包，所以它们是两个独立包。

## 依赖方向

```
  spectra-io-cli  →  spectra-io-<plugin>  →  spectra-io  →  numpy
```

- core 不 import 任何插件；
- 插件之间不互相 import；两个格式共用的代码必须上移到 core；
- 「默认只依赖 numpy」由 `tests/conformance/test_plugin_contract.py` 的依赖断言守住，
  前两条靠 review 把关。

## 命名空间

每个插件是独立发行包，因此各占一个顶层命名空间（`spectra_io_bruker_opus`），
**不能**用 `spectra_io.formats.bruker` 这样的共享命名空间——那等于所有插件
合成一个包，独立性就没了。插件通过 entry points（组名 `spectra_io.formats`）被
核心发现。

## 唯一真源

每个插件的 `constants.py` 是该格式结构的唯一真源：reader、writer、fixture
generator、文档表格都从它派生。文档与代码因此不会各说各话。

插件的注册同样只有一个真源：`packages/formats/<vendor>/<format>` 这个包本身。
workspace 通配符负责安装，entry point 负责发现，`fixtures_gen` 按包名约定查找
样本生成器，支持矩阵扫描包生成。根 `pyproject.toml` 不再维护逐格式的 source /
pythonpath 清单。

检测也分成两层：`probe.py` 只判断容器（如 OLE2），`sniff.py` 再用格式魔数、
内容探测器和扩展名判定具体插件。容器魔数不会被当成厂商格式魔数。

## 相关文档

- [data-model.md](data-model.md)
- [plugin-model.md](plugin-model.md)
- [../contributing/adding-a-format.md](../contributing/adding-a-format.md)