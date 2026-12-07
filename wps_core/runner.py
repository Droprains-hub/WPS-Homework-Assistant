"""运行编排：等待稳定 → 扫描 → 复制校验 → 原始素材比对 → 打开抽检。

不直接 print；进展经 `emit(Event)` 上报，结果以 `RunResult` 返回。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from wps_core.config import (
    ANSWER_ROOT_SUFFIX,
    ORIGINAL_ROOT_SUFFIX,
    REFERENCE_ROOT_SUFFIX,
    package_dir,
)
from wps_core.copier import copy_and_verify
from wps_core.models import CopiedFile, Event, Question, RunConfig, RunResult
from wps_core.opencheck import run_open_checks
from wps_core.originals import snapshot_tree, verify_originals
from wps_core.scanner import (
    detect_category,
    reference_signature,
    scan_questions,
    wait_for_references,
)

Emit = Callable[[Event], None]


def _noop_emit(_: Event) -> None:
    pass


def _wait_and_scan(
    reference_root: Path,
    config: RunConfig,
    emit: Emit,
) -> list[Question] | None:
    """等待稳定并扫描；扫描期间若内容变化则重新等待（同一总时限）。"""
    deadline = time.monotonic() + config.timeout
    while True:
        signature = wait_for_references(
            reference_root, deadline, config.interval, config.stable_polls, emit
        )
        if signature is None:
            return None
        questions = scan_questions(reference_root)
        if reference_signature(reference_root) == signature:
            return questions
        emit(Event("warn", "[警告] 扫描期间参考内容仍在变化，重新等待稳定"))


def _run_preview(
    questions: list[Question],
    answer_root: Path,
    result: RunResult,
    emit: Emit,
) -> None:
    overwrite_count = new_count = 0
    for question in questions:
        if not question.files:
            result.missing_questions.append(question.number)
            emit(
                Event(
                    "warn",
                    f"[警告] 题目{question.number} 参考答案为空",
                    question=question.number,
                )
            )
            continue
        answer_dir = answer_root / f"作答文件_题目{question.number}"
        for source in question.files:
            relative_path = source.relative_to(question.reference_dir)
            target = answer_dir / relative_path
            action = "覆盖" if target.exists() else "新增"
            if target.exists():
                overwrite_count += 1
            else:
                new_count += 1
            emit(
                Event(
                    "preview",
                    f"[预览] 题目{question.number} {relative_path.as_posix()} "
                    f"| {action} | {source.stat().st_size} 字节\n       -> {target}",
                    question=question.number,
                    file=relative_path.as_posix(),
                )
            )
    emit(
        Event(
            "preview_summary",
            f"[预览汇总] 覆盖={overwrite_count} | 新增={new_count} | "
            f"缺参考题数={len(result.missing_questions)}",
            data={
                "overwrite": overwrite_count,
                "new": new_count,
                "missing": len(result.missing_questions),
            },
        )
    )


def _run_copy(
    questions: list[Question],
    answer_root: Path,
    config: RunConfig,
    result: RunResult,
    emit: Emit,
) -> list[CopiedFile]:
    copied_files: list[CopiedFile] = []
    for question in questions:
        answer_dir = answer_root / f"作答文件_题目{question.number}"
        answer_dir.mkdir(parents=True, exist_ok=True)

        if not question.files:
            result.missing_questions.append(question.number)
            emit(
                Event(
                    "warn",
                    f"[警告] 题目{question.number} 参考答案为空，已跳过 —— "
                    "请在考试端重新下载本练习后重跑",
                    question=question.number,
                )
            )
            continue

        for source in question.files:
            relative_path = source.relative_to(question.reference_dir)
            target = answer_dir / relative_path
            succeeded, mismatch_failure = copy_and_verify(
                source,
                target,
                question.number,
                relative_path,
                config.retries,
                emit,
            )
            if succeeded:
                result.copy_succeeded += 1
                copied_files.append(
                    CopiedFile(question.number, relative_path, target)
                )
            else:
                result.copy_failed += 1
                if mismatch_failure:
                    result.md5_mismatch += 1
    return copied_files


def run(config: RunConfig, emit: Emit | None = None) -> RunResult:
    emit = emit or _noop_emit
    reference_root = package_dir(config.root, config.package_id, REFERENCE_ROOT_SUFFIX)
    answer_root = package_dir(config.root, config.package_id, ANSWER_ROOT_SUFFIX)
    original_root = package_dir(config.root, config.package_id, ORIGINAL_ROOT_SUFFIX)
    result = RunResult(dry_run=config.dry_run)

    try:
        questions = _wait_and_scan(reference_root, config, emit)
        if questions is None:
            return result
        if not questions:
            result.error = "未发现题目目录"
            emit(Event("fail", "[失败] 未发现 参考答案_题目NN 目录"))
            return result

        result.question_count = len(questions)
        result.total_files = sum(len(question.files) for question in questions)
        result.category = detect_category(questions)
        emit(
            Event(
                "detect",
                f"[检测] 套次大类={result.category} | 题目 {result.question_count} 个 | "
                f"参考文件 {result.total_files} 个",
                data={
                    "category": result.category,
                    "question_count": result.question_count,
                    "total_files": result.total_files,
                },
            )
        )

        originals_before = None
        if config.check_originals and not config.dry_run:
            originals_before = snapshot_tree(original_root)
            if originals_before is None:
                emit(Event("warn", "[警告] 原始素材目录不存在，跳过快照比对"))

        if config.dry_run:
            _run_preview(questions, answer_root, result, emit)
            if result.missing_questions:
                emit(Event("fail", "[未完成] 存在缺参考题目，未修改任何文件"))
                return result
            emit(Event("done", "[预览完成] 未修改任何文件"))
            result.return_code = 0
            return result

        copied_files = _run_copy(questions, answer_root, config, result, emit)

        if config.check_originals:
            result.originals_changed = verify_originals(
                original_root, originals_before, emit
            )

        (
            result.open_total,
            result.open_passed,
            result.open_failed,
            result.open_skipped,
        ) = run_open_checks(copied_files, emit)

        missing = "、".join(f"题目{number}" for number in result.missing_questions)
        emit(
            Event(
                "copy_summary",
                f"[汇总] 复制成功={result.copy_succeeded} | "
                f"复制失败={result.copy_failed} | 缺参考题号={missing or '无'}",
                data={
                    "copy_succeeded": result.copy_succeeded,
                    "copy_failed": result.copy_failed,
                    "missing_questions": list(result.missing_questions),
                },
            )
        )
        emit(
            Event(
                "check_summary",
                f"[校验] MD5不一致={result.md5_mismatch} | "
                f"可打开抽检通过={result.open_passed}/{result.open_total} | "
                f"失败={result.open_failed} | 跳过={result.open_skipped}",
                data={
                    "md5_mismatch": result.md5_mismatch,
                    "open_total": result.open_total,
                    "open_passed": result.open_passed,
                    "open_failed": result.open_failed,
                    "open_skipped": result.open_skipped,
                },
            )
        )

        skip_blocked = result.open_skipped and not config.allow_skip_open_check
        if skip_blocked:
            emit(
                Event(
                    "fail",
                    "[未完成] 打开校验因缺少依赖被跳过；"
                    "请安装依赖重跑，或显式允许跳过（--allow-skip-open-check）",
                )
            )
        if result.has_failures or skip_blocked:
            emit(Event("fail", "[未完成] 请先处理上述问题并重跑，再提交本套"))
            return result

        emit(Event("done", "[完成] 请立刻在考试端提交本套；提交完成后再切换下一套"))
        result.return_code = 0
        return result
    except OSError as exc:
        result.error = str(exc)
        emit(Event("fail", f"[失败] 文件系统操作失败：{exc}"))
        return result
