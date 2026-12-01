# Task 3 课堂图表标准示范答案

本目录独立保留 Canvas 课堂资料的顺序和重复条目。共 **103 道图表答案**：55 道编号练习，加上 48 道来自主题讲义的图表。答案为新编或由已有示范适配的非官方练习资料，不是唯一正确答案，也不代表评分承诺。

## 先打开这些文件

- [完整逐题索引](INDEX.md)：按 graph 编号或 topic 编号进入每题 Markdown、Word。
- [55 题主册 PDF](combined/Task3-Class-graphs.zh.pdf)：对应 Canvas 的 Graphs, graphs, graphs!，保留第 42 和 54 题等重复条目。
- [48 题主题补充册 PDF](combined/Task3-Class-topics.zh.pdf)：包含 AI、消费、年龄、住房、宠物、婚姻、教育等主题；同一图重复出现时也保留独立答案。
- [专业表达升级卡](Advanced-T3-Language.zh.md)：适合口语的学术表达、简单句升级、整段示范和易误用词。
- [基础表达库](../Task3-Graph-Language/T3-expression-bank.zh.md)：完整的比较、趋势、读数、衔接和答问句型。

- [趋势与对比句型速查](../Task3-Graph-Language/T3-Trends-and-Comparisons-Quick-Practice.zh.md)：可直接练的上升、下降、稳定、波动和对比整句，附组合示范。

## 每题结构

1. 原图及课堂来源。
2. 图表事实卡：主题、范围、图例、单位、关键数据。
3. 六步英文示范：介绍 → 结构 → 术语 → 证据 → 规律及解释 → 总结。
4. 中文理解要点。
5. 发音与数字提示。
6. 数据边界与核验。
7. 本题学术表达与自然替换。

新增示范以约 190–240 词的紧凑完整版本为主，已有题目适配稿较长；实际生成范围见 `manifest.json`。根据个人语速及课堂时长要求练习，不为凑词数复述每个数值。

## 文件结构

- `originals/`：全部 73 份课堂原件，按来源 ID 分目录保存，文件字节保持一致。
- `assets/`：103 个题目对应的原始图表图片，按条目保留重复。
- `individual/`：103 份 Markdown 和 103 份 Word。
- `combined/`：主册与补充册的 Markdown、PDF。
- `Task3-Class-graphs.master.md`、`Task3-Class-topics.master.md`：生成后的整册答案快照。
- `answer_content.py`：76 个新写或同图独立条目的审核内容，是新增答案的维护源。
- `build_class_answers.py`：结合上述内容及现有 26 题主稿生成全部资料。已有题目保留为独立完整答案，不用链接替代。
- `manifest.json`：逐题原件、图片、英文词数和旧题来源映射。
- `supporting/`：3 张非统计图辅助材料及其说明。

主题讲义的 51 张媒体中，48 张是独立统计图；其余 3 张分别是国家/国旗对照表、口语对话卡和封面。它们全部保留，但不编造数据图答案。`topic-03` 是无图的总结指导讲义，其原件同样保留。

## 已处理的原图问题

- `graph-05`：美国、英国的国旗与文字标签错位。示范说明矛盾，用中间两组的位置描述，不擅自改写国家归属。
- `topic-02-06`：出生月份图的 daily 表述与五万级数值存在单位疑点。保留可读出的排名和标签，不编造单位解释。
- `topic-16-06`：实际图是英国毕业生对学位价值的评价，不能套用另一讲义中美国样例的数字或结论。
- 2023、2025 感恩节图，以及两个年份的衣物过量购买图，分别保留各自数字与调查范围。
- 图表中的预测、主观评价、分母差异、多选、近似读数等，在各题边界中说明。

以上是对所给图表的读图核验，不是对所有底层调查开展独立外部审计。历史图按其原始时间范围解释，不当作最新事实。

## 如何使用高级表达

先用简单句说明数据，再加入一个适合本图的表达，例如 `broadly comparable`、`a pronounced disparity`、`in absolute terms` 或 `an education-related usage gradient`。每个表达都配中文释义和本题完整例句。

避免用 `statistically significant` 代替“看起来差很多”，也不要把 `associated with` 升级为 `caused by`。口语的专业感来自准确比较、清楚结构和合适的证据强度。

## 重新生成

在仓库环境中使用包含 Pillow、python-docx、reportlab 的 Python，运行：

```bash
python3 Tasks/Task3-Graph-Standard-Answers-Class/build_class_answers.py
```

脚本复用相邻标准答案目录中的渲染器及仓库的 `build_pdfs.py`。编辑新增答案请修改 `answer_content.py`；编辑复用题请修改原 26 题主稿。两个 `master.md` 是生成快照，直接改动会被下次构建覆盖。

排版检查报告见 [QA-REPORT.md](QA-REPORT.md)。
