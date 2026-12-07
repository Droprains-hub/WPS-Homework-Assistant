"""全局配置与常量。包编号可通过 CLI/GUI 覆盖，不再硬编码用户路径。"""

from __future__ import annotations

import re
from pathlib import Path

VERSION = "1.0.0"
DEFAULT_PACKAGE_ID = "wps000000001"

REFERENCE_ROOT_SUFFIX = "参考答案"
ANSWER_ROOT_SUFFIX = "作答文件"
ORIGINAL_ROOT_SUFFIX = "原始素材"

QUESTION_PATTERN = re.compile(r"^参考答案_题目(?P<number>\d{2})$")

OPEN_CHECK_MEMBERS = {
    ".docx": "word/document.xml",
    ".xlsx": "xl/workbook.xml",
    ".pptx": "ppt/presentation.xml",
}
CATEGORY_NAMES = {
    ".docx": "Word",
    ".xlsx": "Excel",
    ".pptx": "PPT",
}
DEPENDENCY_NAMES = {
    ".docx": "python-docx",
    ".xlsx": "openpyxl",
    ".pptx": "python-pptx",
}


def default_root() -> Path:
    """默认练习包根目录：当前用户的 Documents/wpsexam。"""
    return Path.home() / "Documents" / "wpsexam"


def package_dir(root: Path, package_id: str, suffix: str) -> Path:
    return root / f"{package_id}_{suffix}"
