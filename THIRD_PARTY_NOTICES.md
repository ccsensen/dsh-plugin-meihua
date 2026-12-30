# 组件与资料来源

- 梅花计算引擎保留 [上游项目](https://github.com/hhszzzz/taibu) 的 [MIT 许可](runtime/engine/LICENSE) 和 [来源、版本及调整记录](runtime/engine/provenance.json)。
- 农历展示数据使用 lunar-javascript 生成，随附 [lunar-javascript 许可](runtime/engine/LICENSE.lunar-javascript)。
- 外部资料包的节气表沿用原资料中的来源元数据，计算读取 B_de440s 列。时区数据保存在 `calendar/timezones.zip`。独立安装的 sxtwl、tzdata 和 Node.js 依赖适用各自的许可。
- 《梅花易数》节选来自维基文库公开转录本。各卷的原链接、修订号及来源说明见 外部资料包 `literature/corpus.json`。相关贡献者见各原页面修订历史。转录文字的授权说明见原页面和 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。白话释义为单独资料。
- 以上记录仅说明组件来源。公开分发前请核对公司代码、白话释义、历法数据和古籍转录内容的分发授权，并确定本项目自身的许可。
