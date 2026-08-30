#!/bin/bash
cd "$(dirname "$0")"
PORT="${PORT:-8321}" exec python3 serve.py
