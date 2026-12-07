"""原始素材快照与比对。"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from wps_core.hashing import md5_file
from wps_core.models import Event
from wps_core.scanner import list_files

Emit = Callable[[Event], None]


def _noop_emit(_: Event) -> None:
    pass


def snapshot_tree(root: Path) -> dict[str, str] | None:
    if not root.is_dir():
        return None
    return {
        path.relative_to(root).as_posix(): md5_file(path)
        for path in list_files(root)
    }


def verify_originals(
    original_root: Path,
    before: dict[str, str] | None,
    emit: Emit | None = None,
) -> bool:
    """返回原始素材是否发生变化；未启用或无法快照时返回 False。"""
    emit = emit or _noop_emit
    if before is None:
        return False
    after = snapshot_tree(original_root)
    if after is None:
        emit(Event("fail", "[失败] 原始素材目录在运行后不可读取"))
        return True

    changed = sorted(
        path
        for path in set(before) | set(after)
        if before.get(path) != after.get(path)
    )
    if changed:
        emit(Event("fail", f"[失败] 原始素材快照发生变化（{len(changed)} 个文件）"))
        for path in changed[:5]:
            emit(Event("info", f"       {path}"))
        return True

    emit(Event("originals", "[校验] 原始素材未被修改"))
    return False
