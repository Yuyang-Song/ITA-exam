# Canvas Statista 资料库

已保存课程模块中 73 个相关条目的原文件：61 份 DOCX、12 份 PNG，共约 45.3 MB。包括 `Graphs, graphs, graphs!` 的全部 55 份练习，以及 18 份 Statista、信息图和总结指导资料。

- [INDEX.md](INDEX.md)：按课程顺序查找原文件、提取文字和 Canvas 来源。
- [manifest.json](manifest.json)：供 agent 使用的结构化清单，含图片路径、源链接、文件大小与 SHA-256。
- `originals/topics/`：主题讲义和总结指导原件。
- `originals/graphs/`：55 份图表练习原件。
- `extracted/`：61 份 Word 的正文文本和内嵌媒体。连同原始 PNG，共有 106 个可查阅图片/媒体条目；不代表 106 张去重后的统计图。

## Agent 使用方法

1. 先读 `INDEX.md`，按主题选资料，再读该条目的 `text.txt`。
2. 图表数字通常嵌在图片里，文本提取不包含这些数字。使用 `manifest.json` 的 `images` 路径打开原图，核对标题、年份、单位、样本、分组和来源后再总结。这里未进行 OCR，也未生成标准答案。
3. 编写 summary、表达或 example 时，优先参考 `extracted/topic-03/text.txt` 中的课堂总结指导；需要完整排版时打开对应 DOCX。
4. 选择两到四个关键数值支持总体趋势；分清百分比与百分点，不把相关性解释为因果。推测用 may、might、could 等措辞，并与图中事实分开。
5. 给出示例时标明对应的 `topic-XX` 或 `graph-XX` 和年份，区分教师原文与 agent 新写的练习答案。

文件名保留下载结果，包括原编号、拼写及下载时生成的 `(1)` 后缀。课程显示编号可能不同，以索引中的 `graph-01` 至 `graph-55` 为准。主题讲义和图表练习可能重复使用同一张图，原件均保留。

收集日期：2026-11-30（America/Chicago）。来源：[Canvas 课程模块](https://utexas.instructure.com/courses/1450260/modules)。仅下载并整理本地资料，未上传或发布。

`import_materials.py` 记录了本次下载文件与模块来源的对应关系，可在这些文件仍位于 Downloads 时重新生成索引和提取内容。原件通过 ZIP/PNG 完整性检查，复制前后 SHA-256 一致。
