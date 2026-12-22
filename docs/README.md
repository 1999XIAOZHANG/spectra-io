# Documentation

| Document | What it answers |
|---|---|
| [capabilities.md](capabilities.md) | **到底能解析哪些文件**，逐格式的覆盖范围与缺口 |
| [architecture/overview.md](architecture/overview.md) | 仓库怎么组织的，为什么这么分 |
| [architecture/data-model.md](architecture/data-model.md) | `Dataset` 是什么，插件必须返回什么 |
| [architecture/plugin-model.md](architecture/plugin-model.md) | 插件怎么注册、怎么被识别 |
| [architecture/lazy-loading.md](architecture/lazy-loading.md) | 大立方体/HDF5 的 memmap 与懒加载设计 |
| [formats/README.md](formats/README.md) | 支持矩阵：插件、扩展名、读写能力与发行包名 |
| [formats/catalogue.json](formats/catalogue.json) | 机器可读的格式目录与我们的实现状态 |
| [formats/](formats/) | 每种格式的字节级规格 |
| [provenance.md](provenance.md) | 实现、规格与测试样本的来源和许可边界 |
| [testing/sample-roadmap.md](testing/sample-roadmap.md) | 真实样本怎么收、怎么核许可、怎么升到 L2/L3 |
| [testing/sample-gap-matrix.md](testing/sample-gap-matrix.md) | 每个格式缺什么样本、可获取渠道与许可风险 |
| [contributing/adding-a-format.md](contributing/adding-a-format.md) | 怎么写一个新格式插件 |
| [contributing/independent-implementation.md](contributing/independent-implementation.md) | 独立实现原则：什么可参考、什么必须自己写 |
| [contributing/fixtures-policy.md](contributing/fixtures-policy.md) | 测试样本的合规政策 |
| [release/clean-release-checklist.md](release/clean-release-checklist.md) | 发版前的洁净门禁、打 tag 与建 GitHub Release 的步骤 |

## 格式规格文档索引

每篇对应一个插件，写清检测方式、字节布局、角色映射与已知缺口。新增格式时按
[contributing/adding-a-format.md](contributing/adding-a-format.md) 一起提交。

| 分组 | 规格文档 |
|---|---|
| `agilent` | [cary](formats/agilent/cary.md) · [chemstation](formats/agilent/chemstation.md) · [uvprobe](formats/agilent/uvprobe.md) · [varian-nmr](formats/agilent/varian-nmr.md) |
| `allotrope` | [adf](formats/allotrope/adf.md) · [asm](formats/allotrope/asm.md) |
| `asd` | [fieldspec](formats/asd/fieldspec.md) |
| `avantes` | [ascii](formats/avantes/ascii.md) · [binary](formats/avantes/binary.md) |
| `bruker` | [bes3t](formats/bruker/bes3t.md) · [brml](formats/bruker/brml.md) · [dpt](formats/bruker/dpt.md) · [opus](formats/bruker/opus.md) · [topspin](formats/bruker/topspin.md) · [xrd-raw](formats/bruker/xrd-raw.md) |
| `buchi` | [nircal](formats/buchi/nircal.md) |
| `camo` | [unscrambler](formats/camo/unscrambler.md) |
| `consumer-physics` | [scio](formats/consumer-physics/scio.md) |
| `digitalsurf` | [sur-pro](formats/digitalsurf/sur-pro.md) |
| `emsa` | [msa](formats/emsa/msa.md) |
| `envi` | [envi-cube](formats/envi/envi-cube.md) · [erdas-lan](formats/envi/erdas-lan.md) · [sli](formats/envi/sli.md) |
| `felix` | [f750](formats/felix/f750.md) |
| `fgi` | [hdf5-xml](formats/fgi/hdf5-xml.md) |
| `foss` | [nsas-da](formats/foss/nsas-da.md) · [winisi-text](formats/foss/winisi-text.md) · [winisi](formats/foss/winisi.md) |
| `hamamatsu` | [img](formats/hamamatsu/img.md) |
| `horiba` | [l6m](formats/horiba/l6m.md) · [labspec](formats/horiba/labspec.md) |
| `hupo-psi` | [mzml](formats/hupo-psi/mzml.md) |
| `jasco` | [jws](formats/jasco/jws.md) |
| `jeol` | [jdf](formats/jeol/jdf.md) |
| `mathworks` | [matlab](formats/mathworks/matlab.md) |
| `metrohm` | [vision](formats/metrohm/vision.md) |
| `ocean-optics` | [procspec](formats/ocean-optics/procspec.md) · [text](formats/ocean-optics/text.md) |
| `openspecy` | [rds](formats/openspecy/rds.md) |
| `perkinelmer` | [sp](formats/perkinelmer/sp.md) |
| `pp-systems` | [unispec](formats/pp-systems/unispec.md) |
| `princeton-instruments` | [trivista-tvf](formats/princeton-instruments/trivista-tvf.md) |
| `raman-open-database` | [rod](formats/raman-open-database/rod.md) |
| `renishaw` | [wdf](formats/renishaw/wdf.md) |
| `rigaku` | [rasx](formats/rigaku/rasx.md) |
| `shimadzu` | [native](formats/shimadzu/native.md) · [uvprobe](formats/shimadzu/uvprobe.md) |
| `siware` | [api](formats/siware/api.md) · [neospectra](formats/siware/neospectra.md) |
| `solar-light` | [mfr-sun-photometer](formats/solar-light/mfr-sun-photometer.md) · [microtops-sun-photometer](formats/solar-light/microtops-sun-photometer.md) |
| `specs` | [xml](formats/specs/xml.md) |
| `spectral-evolution` | [sed](formats/spectral-evolution/sed.md) |
| `standards` | [animl](formats/standards/animl.md) · [csv](formats/standards/csv.md) · [excel](formats/standards/excel.md) · [hdf5](formats/standards/hdf5.md) · [jcamp-dx](formats/standards/jcamp-dx.md) · [netcdf](formats/standards/netcdf.md) · [nexus](formats/standards/nexus.md) · [npy](formats/standards/npy.md) · [parquet](formats/standards/parquet.md) · [spectral-matrix](formats/standards/spectral-matrix.md) · [spectral-table](formats/standards/spectral-table.md) |
| `svc` | [ger-sig](formats/svc/ger-sig.md) |
| `thermo` | [grams](formats/thermo/grams.md) · [omnic](formats/thermo/omnic.md) |
| `usgs` | [aref](formats/usgs/aref.md) |
| `viavi` | [micronir-csv](formats/viavi/micronir-csv.md) · [micronir-sam](formats/viavi/micronir-sam.md) |
| `xps` | [vamas](formats/xps/vamas.md) |
| `xrd` | [ascii](formats/xrd/ascii.md) · [xrdml](formats/xrd/xrdml.md) |

## 三条贯穿全局的规则

1. **核心不认识任何厂商。** `packages/core/` 只认 `Dataset`、魔数、扩展名；
   厂商知识一律在插件包里，插件之间互不依赖。
2. **每条格式事实都要有出处。** 偏移量、类型码、端序都写进 `docs/formats/`，
   并在格式文档里注明来源。
3. **实现自己写。** 公开格式说明可以用来核对文件格式的客观事实，
   但代码必须是本仓库自己的；默认运行时依赖只允许 numpy，可选能力走插件 extras
   （例如 Excel 的 openpyxl）。公开语料按文件登记许可，**代码许可 ≠ 样本许可**。
