#!/bin/bash
DIR="$(cd "$(dirname "$0")/english-studio" && pwd)"
mkdir -p "$DIR/data"
if ! curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1; then
  ( PORT=8321 nohup python3 "$DIR/serve.py" > "$DIR/data/server.log" 2>&1 & )
  for i in $(seq 1 60); do curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1 && break; sleep 0.25; done
fi
if curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1; then
  open "http://localhost:8321"
else
  echo "启动失败，错误信息："; tail -20 "$DIR/data/server.log"; read -p "按回车关闭..."
fi
