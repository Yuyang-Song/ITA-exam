#!/bin/bash
# English Studio — 零依赖启动（macOS 自带 python3 即可，无需安装任何东西）
cd "$(dirname "$0")"
PORT="${PORT:-8321}"
IP=$(ipconfig getifaddr en0 2>/dev/null || echo "localhost")
echo ""
echo "  📖 English Studio"
echo "  本机访问:   http://localhost:$PORT"
echo "  局域网访问: http://$IP:$PORT"
echo ""
exec python3 -m app.server
