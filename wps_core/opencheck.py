"""Office 可打开性抽检：ZIP 结构 + 对应解析库打开。

性能修复要点：抽检由串行改为最多 4 线程并行，日志仍按题目顺序输出。
"""

from __future__ import annotations

import warnings
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from wps_core.config import DEPENDENCY_NAMES, OPEN_CHECK_MEMBERS
from wps_core.models import CopiedFile, Event

Emit = Callable[[Event], None]


def _noop_emit(_: Event) -> None:
    pass


def check_openable(path: Path, extension: str) -> None:
    """先检查 OOXML ZIP 结构，再调用对应解析库打开。"""
    required_member = OPEN_CHECK_MEMBERS[extension]
    with zipfile.ZipFile(path) as archive:
        if required_member not in archive.namelist():
            raise ValueError(f"ZIP 中缺少 {required_member}")

    if extension == ".docx":
        from docx import Document

        Document(str(path))
    elif extension == ".xlsx":
        from openpyxl import load_workbook

        with warnings.catch_warnings():
            # 含切片器、迷你图的工作簿可能产生 UserWarning，不算失败。
            warnings.simplefilter("ignore", UserWarning)
            workbook = load_workbook(path, read_only=True, data_only=False)
        workbook.close()
    elif extension == ".pptx":
        from pptx import Presentation

        Presentation(str(path))


def run_open_checks(
    copied_files: list[CopiedFile],
    emit: Emit | None = None,
    max_workers: int = 4,
) -> tuple[int, int, int, int]:
    """返回（抽检总数，通过，失败，跳过）。"""
    emit = emit or _noop_emit
    items = [
        item
        for item in copied_files
        if item.target_path.suffix.lower() in OPEN_CHECK_MEMBERS
    ]
    if not items:
        return 0, 0, 0, 0

    def probe(item: CopiedFile) -> Exception | None:
        try:
            check_openable(item.target_path, item.target_path.suffix.lower())
        except Exception as exc:  # 汇总到主线程按序处理
            return exc
        return None

    workers = min(max_workers, len(items))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes = list(pool.map(probe, items))

    total = len(items)
    passed = failed = skipped = 0
    warned_extensions: set[str] = set()
    for item, outcome in zip(items, outcomes):
        name = item.relative_path.as_posix()
        extension = item.target_path.suffix.lower()
        if outcome is None:
            passed += 1
        elif isinstance(outcome, ImportError):
            skipped += 1
            if extension not in warned_extensions:
                warned_extensions.add(extension)
                emit(
                    Event(
                        "warn",
                        f"[警告] 未安装 {DEPENDENCY_NAMES[extension]}"
                        f"（{outcome}），{extension} 可打开性抽检跳过；"
                        "请先执行 python -m pip install -r requirements.txt",
                    )
                )
        else:
            failed += 1
            emit(
                Event(
                    "fail",
                    f"[失败] 题目{item.question_number} {name} "
                    f"可打开性校验失败：{outcome}",
                    question=item.question_number,
                    file=name,
                )
            )
    return total, passed, failed, skipped
