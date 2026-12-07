"""WPS 作业助手核心包：扫描、复制校验、打开抽检与运行编排。

CLI 入口见 `wps_core.cli`，桌面界面见项目根目录的 `wps_exam_gui.py`。
"""

from wps_core.config import (
    ANSWER_ROOT_SUFFIX,
    DEFAULT_PACKAGE_ID,
    VERSION as __version__,
    ORIGINAL_ROOT_SUFFIX,
    REFERENCE_ROOT_SUFFIX,
    default_root,
)
from wps_core.models import CopiedFile, Event, Question, RunConfig, RunResult
from wps_core.runner import run

__all__ = [
    "__version__",
    "ANSWER_ROOT_SUFFIX",
    "DEFAULT_PACKAGE_ID",
    "ORIGINAL_ROOT_SUFFIX",
    "REFERENCE_ROOT_SUFFIX",
    "CopiedFile",
    "Event",
    "Question",
    "RunConfig",
    "RunResult",
    "default_root",
    "run",
]
