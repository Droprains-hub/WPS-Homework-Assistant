"""双击入口：委托给 wps_exam_gui.main（内部已处理无 Tkinter 的友好提示）。

同时返回正确的退出码，避免失败被静默吞掉。
"""

import sys

from wps_exam_gui import main

if __name__ == "__main__":
    sys.exit(main())
