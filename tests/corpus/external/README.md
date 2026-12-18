# External corpus manifest

这里**不放样本文件**，只放 `manifest.json`。每条记录说明样本从哪里来、许可是什么、
期望的 sha256 和署名要求；需要时由开发者自行获取到仓库外。

```json
{
  "path": "vendor/sample.spc",
  "source": "https://example.org/sample.spc",
  "license": "CC-BY-4.0",
  "sha256": "<64 位小写十六进制>",
  "attribution": "Example University",
  "url": "https://example.org/sample.spc",
  "retrieved": "2026-12-18",
  "notes": "可选说明"
}
```

GPL/AGPL/EPL 仓库里的样本、来源不明的厂商文件，只能登记在这里，不能提交载荷。
