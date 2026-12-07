#!/usr/bin/env python3
"""一键构建 EXE：python build.py

要求先安装构建依赖：python -m pip install -r requirements-build.txt
产物输出到 dist/WPS作业助手.exe。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent


def main() -> int:
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        str(PROJECT / "WPS作业助手.spec"),
    ]
    print("执行:", " ".join(command))
    completed = subprocess.run(command, cwd=PROJECT, check=False)
    if completed.returncode == 0:
        print(f"构建完成：{PROJECT / 'dist' / 'WPS作业助手.exe'}")
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
