#!/bin/bash
DIR="$(cd "$(dirname "$0")/english-studio" && pwd)"
mkdir -p "$DIR/data"
up() { curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1; }
if up; then open "http://localhost:8321"; exit 0; fi
echo "📖 English Studio 启动中…"
( PORT=8321 nohup python3 "$DIR/serve.py" > "$DIR/data/server.log" 2>&1 & )
for i in $(seq 1 80); do up && break; sleep 0.15; done
if up; then
  open "http://localhost:8321"
  echo "✅ 已启动：http://localhost:8321（本窗口可以关闭）"
  exit 0
else
  echo "❌ 启动失败："; tail -20 "$DIR/data/server.log"; read -p "按回车关闭..."
  exit 1
fi
