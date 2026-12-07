#!/usr/bin/env python3
"""WPS 作业通用完成脚本（CLI 薄封装）。

实现已迁移到 `wps_core` 包；本文件仅保留命令行入口与兼容再导出。

默认执行：
    python wps_exam.py

隔离测试或处理其他根目录 / 其他包编号：
    python wps_exam.py --root "D:\\path\\to\\wpsexam" --package-id wps000000002

只读预览，不修改文件：
    python wps_exam.py --dry-run

可选：运行前后比对原始素材哈希快照、追加审计日志：
    python wps_exam.py --check-originals --log-file run.log
"""

from __future__ import annotations

import sys

from wps_core.cli import build_parser, main
from wps_core.config import (
    ANSWER_ROOT_SUFFIX,
    DEFAULT_PACKAGE_ID,
    VERSION as __version__,
    ORIGINAL_ROOT_SUFFIX,
    REFERENCE_ROOT_SUFFIX,
    default_root,
)
from wps_core.copier import copy_and_verify
from wps_core.hashing import md5_file
from wps_core.models import Event, RunConfig, RunResult
from wps_core.opencheck import check_openable, run_open_checks
from wps_core.originals import snapshot_tree, verify_originals
from wps_core.runner import run
from wps_core.scanner import (
    detect_category,
    list_files,
    reference_signature,
    scan_questions,
    wait_for_references,
)

# 兼容旧引用：DEFAULT_ROOT 含义同旧版默认值（当前用户 Documents/wpsexam）。
DEFAULT_ROOT = default_root()
PACKAGE_ID = DEFAULT_PACKAGE_ID
REFERENCE_ROOT_NAME = f"{DEFAULT_PACKAGE_ID}_{REFERENCE_ROOT_SUFFIX}"
ANSWER_ROOT_NAME = f"{DEFAULT_PACKAGE_ID}_{ANSWER_ROOT_SUFFIX}"
ORIGINAL_ROOT_NAME = f"{DEFAULT_PACKAGE_ID}_{ORIGINAL_ROOT_SUFFIX}"

__all__ = [
    "__version__",
    "ANSWER_ROOT_NAME",
    "DEFAULT_ROOT",
    "Event",
    "ORIGINAL_ROOT_NAME",
    "PACKAGE_ID",
    "REFERENCE_ROOT_NAME",
    "RunConfig",
    "RunResult",
    "build_parser",
    "check_openable",
    "copy_and_verify",
    "default_root",
    "detect_category",
    "list_files",
    "main",
    "md5_file",
    "reference_signature",
    "run",
    "run_open_checks",
    "scan_questions",
    "snapshot_tree",
    "verify_originals",
    "wait_for_references",
]

if __name__ == "__main__":
    sys.exit(main())
