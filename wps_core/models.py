"""核心数据结构与事件模型。

`run()` 不再直接 print，而是产生 `Event` 流并返回 `RunResult`，
GUI 与 CLI 分别消费，避免通过日志文本正则耦合。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from wps_core.config import DEFAULT_PACKAGE_ID


@dataclass(frozen=True)
class Question:
    number: str
    reference_dir: Path
    files: tuple[Path, ...]


@dataclass(frozen=True)
class CopiedFile:
    question_number: str
    relative_path: Path
    target_path: Path


@dataclass(frozen=True)
class Event:
    """一次运行进展。kind 供程序分支，message 供直接展示，data 携带计数。"""

    kind: str
    message: str
    question: str | None = None
    file: str | None = None
    data: dict = field(default_factory=dict)


@dataclass(frozen=True)
class RunConfig:
    root: Path
    package_id: str = DEFAULT_PACKAGE_ID
    timeout: float = 120.0
    interval: float = 2.0
    stable_polls: int = 3
    retries: int = 2
    check_originals: bool = False
    dry_run: bool = False
    allow_skip_open_check: bool = False
    log_file: Path | None = None


@dataclass
class RunResult:
    """一次运行的结构化结果；`return_code` 与 CLI 退出码一致。"""

    return_code: int = 1
    dry_run: bool = False
    category: str = "未知"
    question_count: int = 0
    total_files: int = 0
    copy_succeeded: int = 0
    copy_failed: int = 0
    md5_mismatch: int = 0
    missing_questions: list[str] = field(default_factory=list)
    open_total: int = 0
    open_passed: int = 0
    open_failed: int = 0
    open_skipped: int = 0
    originals_changed: bool = False
    error: str | None = None

    @property
    def has_failures(self) -> bool:
        return bool(
            self.copy_failed
            or self.md5_mismatch
            or self.missing_questions
            or self.open_failed
            or self.originals_changed
            or self.error
        )
