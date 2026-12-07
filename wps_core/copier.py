"""复制与 MD5 校验。

异常路径修复要点：
- 临时文件清理独立 try/except，清理失败不会覆盖已成功的返回状态。
- 保留“同目录临时文件 + os.replace 原子替换”，中断时已有作答不受损。
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Callable

from wps_core.hashing import copy_with_digest, md5_file
from wps_core.models import Event

Emit = Callable[[Event], None]


def _noop_emit(_: Event) -> None:
    pass


def copy_and_verify(
    source: Path,
    target: Path,
    question_number: str,
    relative_path: Path,
    retries: int,
    emit: Emit | None = None,
) -> tuple[bool, bool]:
    """返回（是否成功，最终失败是否由 MD5 不一致导致）。"""
    emit = emit or _noop_emit
    name = relative_path.as_posix()
    last_reason = "写入失败"
    mismatch_failure = False

    for attempt in range(retries + 1):
        temporary = target.with_name(f".wpscopy-{uuid.uuid4().hex}.tmp")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = copy_with_digest(source, temporary)
            # 复核临时文件，防止落盘过程静默损坏。
            if digest == md5_file(temporary):
                os.replace(temporary, target)
                emit(
                    Event(
                        "write",
                        f"[写入] 题目{question_number} {name} OK",
                        question=question_number,
                        file=name,
                    )
                )
                return True, False
            last_reason = "MD5不一致"
            mismatch_failure = True
        except PermissionError:
            last_reason = "文件被占用或访问被拒绝"
            mismatch_failure = False
        except OSError as exc:
            last_reason = f"写入失败：{exc}"
            mismatch_failure = False
        finally:
            try:
                # 仅清理本次创建的临时文件，不触碰其他作答或素材。
                temporary.unlink(missing_ok=True)
            except OSError:
                # 清理失败（如杀软占用）不影响本次结果。
                pass

        if attempt < retries:
            emit(
                Event(
                    "retry",
                    f"[重试] 题目{question_number} {name} {last_reason}，"
                    f"正在重试({attempt + 1}/{retries})...",
                    question=question_number,
                    file=name,
                )
            )

    emit(
        Event(
            "fail",
            f"[失败] 题目{question_number} {name} {last_reason} —— "
            "请关闭 WPS 中打开的该文件后重试",
            question=question_number,
            file=name,
        )
    )
    return False, mismatch_failure
