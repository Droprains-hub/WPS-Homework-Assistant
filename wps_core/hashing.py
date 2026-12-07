"""哈希与流式复制。

性能修复要点：`copy_with_digest` 在单次读取源文件的同时完成写入与哈希，
将原先“复制 + 源哈希 + 临时哈希 + 目标哈希”四次全量 I/O 降为
“读源写临时（含哈希）+ 读临时复核”两次。
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

_CHUNK_SIZE = 1 << 20


def md5_file(path: Path) -> str:
    """分块计算文件 MD5，避免一次性读入大文件。"""
    digest = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_with_digest(source: Path, target: Path) -> str:
    """流式复制并返回源内容的 MD5。

    元数据（时间戳等）尽力保留；元数据失败不影响内容校验，故容忍。
    """
    digest = hashlib.md5()
    with source.open("rb") as src, target.open("wb") as dst:
        while True:
            chunk = src.read(_CHUNK_SIZE)
            if not chunk:
                break
            dst.write(chunk)
            digest.update(chunk)
    try:
        shutil.copystat(source, target)
    except OSError:
        pass
    return digest.hexdigest()
