# Task 3 Graph 标准示范答案

本文件夹为 `../Task3-Graph/` 中 26 张练习图配套的非官方学习资料。每道题都依据本地 `Task3 Graph.docx` 与 `T3 Description of a Graph handout.docx` 的六步结构编写：

1. 介绍标题、主题和用途；
2. 说明图表布局、坐标轴或分组；
3. 解释图例、单位或必要术语；
4. 选择少量具体数据作为证据；
5. 概括总体趋势，并把事实与谨慎推断分开；
6. 总结最值得记住的信息。

## 文件结构

- [Canvas 新下载图表覆盖清单](Canvas-Graph-Coverage.md)：55 份课程图表中，26 份原图与现有题目一致；其余 29 份待逐图审核并补写答案。新下载原件位于 `../Statista-Canvas/`。
- [T3 图表口语表达库](../Task3-Graph-Language/T3-expression-bank.zh.md)：比较、趋势、数字、解释及答问句型。
- `individual/`：26 道题各自的 Markdown 与 DOCX；
- `assets/`：从原题 DOCX 无损提取的 26 张图；
- `combined/Task3-Graph-26-Model-Answers.zh.md`：全部答案合订 Markdown；
- `combined/Task3-Graph-26-Model-Answers.zh.pdf`：带目录和书签的最终合订 PDF；
- `Task3-Graph-26-Model-Answers.master.md`：唯一需要人工维护的答案主稿；
- `build_task3_answers.py`：从主稿重新生成上述文件。

## 正确使用方式

这些内容是高质量示范，不是唯一正确答案，也不建议逐字死背。练习时先用中文确认自己看懂图，再用六步结构讲英语；自然语速目标是 2–3 分钟。图中没有给出的原因不要说成事实，可用 `may`、`might`、`could` 或 `one possible explanation is` 表达谨慎推断。

建议按以下顺序练习：

1. 看图 30 秒，只说标题、图型、单位和总趋势；
2. 再选两到四个数据支持总趋势；
3. 对照标准答案补充连接词和准确表达；
4. 合上答案重新讲，不追求逐字一致；
5. 录音检查关键词重音、停顿、数字和单位。

## 重新生成

使用用户默认的 `yuyang_llm` 环境：

```bash
source /volume/posttrain/users/yuyang/.bashrc
conda activate yuyang_llm
python build_task3_answers.py
```

依赖：`python-docx`、`Pillow`、`ReportLab`。脚本不会修改 `../Task3-Graph/` 中的原始 DOCX。
