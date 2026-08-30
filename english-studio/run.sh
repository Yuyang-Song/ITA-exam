#!/bin/bash
# English Studio 启动脚本
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "首次运行：创建虚拟环境并安装依赖…"
  python3 -m venv .venv
  ./.venv/bin/pip install -q -r requirements.txt
fi

PORT="${PORT:-8321}"
IP=$(ipconfig getifaddr en0 2>/dev/null || echo "localhost")
echo ""
echo "  📖 English Studio 已启动"
echo "  本机访问:   http://localhost:$PORT"
echo "  局域网访问: http://$IP:$PORT"
echo ""
exec ./.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
