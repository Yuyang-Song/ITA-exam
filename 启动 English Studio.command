#!/bin/bash
cd "$(dirname "$0")/english-studio" || exit 1
if ! curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1; then
  ( PORT=8321 nohup python3 -m app.server > "$HOME/Library/Logs/english-studio.log" 2>&1 & )
  for i in $(seq 1 40); do curl -s --max-time 1 http://localhost:8321/api/status >/dev/null 2>&1 && break; sleep 0.25; done
fi
open "http://localhost:8321"
