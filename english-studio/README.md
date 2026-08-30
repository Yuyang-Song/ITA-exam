# 📖 English Studio

个人英语学习工作台：漂亮的阅读界面 + 划词发音/翻译/生词本 + AI 整理与讲解。
AI 调用走你本机已登录的 **Claude Code**（或 Codex）CLI，用的是订阅额度，不需要 API key。

## 快速开始

```bash
cd english-studio
chmod +x run.sh
./run.sh
```

无需安装任何依赖 —— 纯 Python 标准库实现，macOS 自带的 python3 直接跑：

- 本机访问 **http://localhost:8321**
- 同一 Wi-Fi 下其他设备（iPad/手机）访问 `http://<你Mac的IP>:8321`（启动时会打印）

首次启动会自动导入种子内容：ITA 备考指南、TA 表达库、Task3 的 26 篇图表模板答案。

## AI 依赖

- 默认走 `claude` 命令（Claude Code CLI）。确认 `claude --version` 能跑、且已登录你的 Max 订阅即可。
- 左下角可切换 Claude Code / Codex / Mock（测试用）。
- 模型默认 `sonnet`，想换可以：`curl -X POST localhost:8321/api/settings -H 'Content-Type: application/json' -d '{"claude_model":"opus"}'`

## 功能

| 功能 | 入口 |
|---|---|
| 阅读笔记（Markdown 渲染，衬线排版） | 左侧笔记树 |
| 划词 → 🔊发音 / 译翻译 / ＋生词 / ✨问AI | 在正文里框选文字 |
| 生词本 + AI 记忆卡片（释义/音标/例句/词根/辨析） | 左侧「🔤 生词本」 |
| 导入：粘贴文本 / 网页 URL / .md .txt .pdf，AI 自动整理 | 左侧「⬇️ 导入资料」 |
| AI 助教（就当前笔记提问，历史保存在笔记里） | 右上「✨ AI 助教」 |
| 编辑笔记（Markdown 源码） | 右上「✏️ 编辑」 |

发音和翻译走 Google 翻译的免费接口（服务端代理，无需梯子外的配置）；发音失败时自动退回浏览器本地 TTS。

## 数据

所有数据存在 `data/studio.db`（SQLite），备份这个文件即可。种子资料在 `seed/`，删除笔记不影响原文件。

## 后续路线（已留好接口）

- 图片 OCR 导入（`app/ingest.py` 预留）；PDF 导入需可选组件 pypdf
- 生词间隔重复复习（vocab 表已有 status 字段）
- 语法专项课程 & ITA 模拟考官对练
