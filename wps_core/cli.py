"""命令行接口：参数解析、事件格式化输出、可选审计日志。"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Sequence, TextIO

from wps_core.config import DEFAULT_PACKAGE_ID, VERSION, default_root
from wps_core.models import Event, RunConfig
from wps_core.runner import run


def positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("必须大于 0")
    return parsed


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("必须大于 0")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="将 WPS 参考答案全量覆盖到作答目录，并逐文件校验 MD5。"
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"WPS作业助手 {VERSION}",
        help="显示版本号并退出",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_root(),
        help=f"练习包根目录（默认：{default_root()}）",
    )
    parser.add_argument(
        "--package-id",
        default=DEFAULT_PACKAGE_ID,
        help=f"练习包编号（默认：{DEFAULT_PACKAGE_ID}）",
    )
    parser.add_argument(
        "--timeout",
        type=positive_float,
        default=120.0,
        help="等待参考答案加载的超时秒数（默认：120）",
    )
    parser.add_argument(
        "--interval",
        type=positive_float,
        default=2.0,
        help="轮询间隔秒数（默认：2）",
    )
    parser.add_argument(
        "--stable-polls",
        type=positive_int,
        default=3,
        help="判定解包稳定所需的连续一致扫描次数（默认：3）",
    )
    parser.add_argument(
        "--retries",
        type=int,
        choices=(0, 1, 2),
        default=2,
        help="复制或 MD5 校验失败后的重试次数（默认：2）",
    )
    parser.add_argument(
        "--check-originals",
        action="store_true",
        help="运行前后比对原始素材目录的 MD5 快照",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只预览将覆盖和新增的文件，不修改任何内容",
    )
    parser.add_argument(
        "--allow-skip-open-check",
        action="store_true",
        help="允许在缺少解析依赖、打开校验被跳过时仍视为完成（不推荐）",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        metavar="PATH",
        help="将运行日志追加写入指定文件（审计留痕）",
    )
    return parser


def config_from_args(args: argparse.Namespace) -> RunConfig:
    return RunConfig(
        root=args.root,
        package_id=args.package_id,
        timeout=args.timeout,
        interval=args.interval,
        stable_polls=args.stable_polls,
        retries=args.retries,
        check_originals=args.check_originals,
        dry_run=args.dry_run,
        allow_skip_open_check=args.allow_skip_open_check,
        log_file=args.log_file,
    )


class ConsoleLogger:
    """把事件格式化到控制台，并可选追加到审计日志文件。"""

    def __init__(self, log_file: Path | None = None) -> None:
        self._stream: TextIO | None = None
        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            self._stream = log_file.open("a", encoding="utf-8")
            self._write_raw(
                f"===== {datetime.now().isoformat(timespec='seconds')} 运行开始 ====="
            )

    def __call__(self, event: Event) -> None:
        line = event.message
        print(line)
        if self._stream is not None:
            timestamp = datetime.now().isoformat(timespec="seconds")
            indented = line.replace("\n", f"\n{timestamp} ")
            self._write_raw(f"{timestamp} {indented}")

    def _write_raw(self, text: str) -> None:
        assert self._stream is not None
        self._stream.write(text + "\n")
        self._stream.flush()

    def close(self) -> None:
        if self._stream is not None:
            self._stream.close()
            self._stream = None


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = config_from_args(args)
    logger = ConsoleLogger(config.log_file)
    try:
        if config.log_file is not None:
            logger(
                Event(
                    "info",
                    f"[日志] 运行日志追加写入：{config.log_file}",
                )
            )
        result = run(config, logger)
        return result.return_code
    except KeyboardInterrupt:
        logger(Event("info", "\n[取消] 用户中断执行"))
        return 130
    except Exception as exc:  # 顶层兜底：任何未预期异常转为友好错误
        logger(Event("fail", f"[失败] 未预期的错误：{exc.__class__.__name__}: {exc}"))
        return 1
    finally:
        logger.close()


if __name__ == "__main__":
    sys.exit(main())
