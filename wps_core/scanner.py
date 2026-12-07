"""参考答案扫描与解包稳定性等待。

稳定性修复要点：
1. 签名同时包含文件（大小 + mtime）与目录（mtime），
   客户端解包时目录 mtime 随新增文件变化，可识别“仍在写入”。
2. 必须连续 `stable_polls` 次签名一致才视为稳定（默认 3 次，
   覆盖至少 2 个轮询间隔），任何变化都会重置计数。
3. `run()` 在扫描后再次比对签名，不一致则重新等待。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from wps_core.config import CATEGORY_NAMES, QUESTION_PATTERN
from wps_core.models import Event, Question

Emit = Callable[[Event], None]

# 签名条目：("f", 相对路径, 大小, mtime_ns) 或 ("d", 相对路径, mtime_ns)
Signature = tuple[tuple, ...]


def _noop_emit(_: Event) -> None:
    pass


def reference_signature(reference_root: Path) -> Signature:
    """用文件清单、大小、修改时间及目录修改时间识别是否仍在解包。"""
    if not reference_root.is_dir():
        return ()
    entries: list[tuple] = []
    for path in reference_root.rglob("*"):
        try:
            stat = path.stat()
        except FileNotFoundError:
            # 客户端重建目录时文件可能瞬间消失，下轮重新扫描。
            continue
        relative = path.relative_to(reference_root).as_posix()
        if path.is_file():
            entries.append(("f", relative, stat.st_size, stat.st_mtime_ns))
        else:
            entries.append(("d", relative, stat.st_mtime_ns))
    return tuple(sorted(entries))


def wait_for_references(
    reference_root: Path,
    deadline: float,
    interval: float,
    stable_polls: int = 3,
    emit: Emit | None = None,
) -> Signature | None:
    """等待文件出现且连续 stable_polls 次扫描签名一致。

    返回稳定签名；超过 deadline（time.monotonic 基准）返回 None。
    """
    emit = emit or _noop_emit
    emit(Event("wait", "[等待] 参考答案加载中..."))
    previous: Signature | None = None
    stable_count = 0
    while True:
        try:
            signature = reference_signature(reference_root)
        except FileNotFoundError:
            signature = ()
        if signature and signature == previous:
            stable_count += 1
            if stable_count >= stable_polls:
                emit(Event("stable", "[等待] 参考文件已稳定，开始扫描"))
                return signature
        else:
            previous = signature if signature else None
            stable_count = 0

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            emit(Event("timeout", "[超时] 练习包尚未加载完成"))
            return None
        time.sleep(min(interval, remaining))


def scan_questions(reference_root: Path) -> list[Question]:
    questions: list[Question] = []
    for path in reference_root.iterdir():
        match = QUESTION_PATTERN.fullmatch(path.name)
        if not path.is_dir() or match is None:
            continue
        number = match.group("number")
        questions.append(Question(number, path, list_files(path)))
    questions.sort(key=lambda question: int(question.number))
    return questions


def list_files(directory: Path) -> tuple[Path, ...]:
    """递归列出文件；相对路径排序保证日志和复制顺序稳定。"""
    return tuple(
        sorted(
            (path for path in directory.rglob("*") if path.is_file()),
            key=lambda path: path.relative_to(directory).as_posix().lower(),
        )
    )


def detect_category(questions: list[Question]) -> str:
    question_01 = next(
        (question for question in questions if question.number == "01"), None
    )
    if question_01 is None or not question_01.files:
        return "未知"
    return CATEGORY_NAMES.get(question_01.files[0].suffix.lower(), "未知")
