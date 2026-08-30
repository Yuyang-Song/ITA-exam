#!/usr/bin/env python3
"""English Studio entry point — run from anywhere: python3 /path/to/serve.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.server import main  # noqa: E402

if __name__ == "__main__":
    main()
