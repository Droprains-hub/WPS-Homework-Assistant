"""WPS 作业助手桌面界面（浅色液态玻璃）。

视觉：暖白渐变底、柔雾色块缓慢浮动、半透明白色面板与轻阴影。
没有霓虹流光、没有紫色 AI 模板感；动画只服务于质感，不抢注意力。

与核心层通过 wps_core 的结构化 Event / RunResult 通信，不解析日志文本。
"""

from __future__ import annotations

import importlib.util
import math
import queue
import sys
import threading
import textwrap
import time
from datetime import datetime
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog
    from PIL import Image, ImageDraw, ImageFilter, ImageTk

    _TK_ERROR: Exception | None = None
except ImportError as exc:
    tk = None  # type: ignore[assignment]
    filedialog = None  # type: ignore[assignment]
    Image = ImageDraw = ImageFilter = ImageTk = None  # type: ignore[assignment]
    _TK_ERROR = exc

from wps_core.cli import main as cli_main
from wps_core.config import (
    ANSWER_ROOT_SUFFIX,
    DEFAULT_PACKAGE_ID,
    VERSION,
    default_root,
    package_dir,
)
from wps_core.models import Event, RunConfig, RunResult
from wps_core.runner import run

# ---------- 视觉语言 ----------
W, H = 1080, 760
BG_TOP = (250, 251, 253)
BG_BOTTOM = (233, 239, 246)
PANEL_FILL = (255, 255, 255, 202)
PANEL_SOLID = "#FAFCFE"
BORDER = (255, 255, 255, 235)
HAIRLINE = (176, 192, 212, 85)
TEXT = "#1E2A3A"
MUTED = "#4E6078"
DIM = "#71839B"
TEAL = "#0E8F80"
TEAL_SOFT = "#67C7B5"
CORAL = "#E46A4C"
SKY = "#7EA7D8"
ENTRY_BG = "#FFFFFF"
ENTRY_LINE = "#D6E0EC"
LOG_BG = "#F5F8FC"
LOG_FG = "#3C4C63"

FONT_TITLE = ("Segoe UI Semibold", 22, "bold")
FONT_SUB = ("Microsoft YaHei UI", 10)
FONT_LABEL = ("Microsoft YaHei UI", 9)
FONT_BODY = ("Microsoft YaHei UI", 10)
FONT_BUTTON = ("Microsoft YaHei UI", 10, "bold")
FONT_MONO = ("Cascadia Mono", 9)


# ---------- 基础绘制 ----------

def _photo(image: "Image.Image") -> "ImageTk.PhotoImage":
    return ImageTk.PhotoImage(image)


def make_background() -> "ImageTk.PhotoImage":
    strip = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / max(H - 1, 1)
        strip.putpixel(
            (0, y),
            tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3)),
        )
    base = strip.resize((W, H)).convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)
    draw.ellipse((-80, -120, 420, 320), fill=(126, 216, 199, 26))
    draw.ellipse((700, 420, 1180, 860), fill=(255, 186, 142, 24))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    return _photo(Image.alpha_composite(base, glow))


def blob_image(size: int, rgb: tuple[int, int, int], alpha: int) -> "ImageTk.PhotoImage":
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = size // 7
    draw.ellipse((pad, pad, size - pad, size - pad), fill=rgb + (alpha,))
    return _photo(img.filter(ImageFilter.GaussianBlur(size // 7)))


def panel_shadow_image(width: int, height: int, radius: int = 22) -> "ImageTk.PhotoImage":
    img = Image.new("RGBA", (width + 24, height + 24), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (12, 16, width + 12, height + 16),
        radius=radius,
        fill=(38, 58, 84, 30),
    )
    return _photo(img.filter(ImageFilter.GaussianBlur(12)))


def panel_image(width: int, height: int, radius: int = 22) -> "ImageTk.PhotoImage":
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (1, 1, width - 2, height - 2),
        radius=radius,
        fill=PANEL_FILL,
        outline=BORDER,
        width=1,
    )
    draw.rounded_rectangle(
        (2, 2, width - 3, height - 3),
        radius=radius - 1,
        outline=HAIRLINE,
        width=1,
    )
    draw.line((radius, 2, width - radius, 2), fill=(255, 255, 255, 245), width=1)
    return _photo(img)


def button_image(width: int, height: int, variant: str, hover: bool, disabled: bool) -> "ImageTk.PhotoImage":
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = 12

    if disabled:
        draw.rounded_rectangle(
            (1, 1, width - 2, height - 2), radius=radius,
            fill=(226, 232, 240, 210), outline=(206, 216, 229, 180), width=1,
        )
        return _photo(img)

    if variant == "primary":
        shift = 12 if hover else 0
        c1 = (14 + shift, 143 + shift // 2, 128 + shift // 2, 255)
        c2 = (17 + shift, 112 + shift // 2, 132 + shift // 2, 255)
        for x in range(1, width - 1):
            t = x / max(width - 3, 1)
            color = tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(4))
            draw.line((x, 1, x, height - 2), fill=color)
        draw.rounded_rectangle(
            (1, 1, width - 2, height - 2), radius=radius, outline=(255, 255, 255, 70), width=1
        )
        draw.line((radius, 2, width - radius, 2), fill=(255, 255, 255, 92), width=1)
    else:
        fill = (255, 255, 255, 205 if not hover else 245)
        line = (14, 143, 128, 110 if not hover else 185)
        draw.rounded_rectangle(
            (1, 1, width - 2, height - 2), radius=radius, fill=fill, outline=line, width=1
        )
        draw.line((radius, 2, width - radius, 2), fill=(255, 255, 255, 230), width=1)
    return _photo(img)


def toggle_image(checked: bool, disabled: bool) -> "ImageTk.PhotoImage":
    width, height = 36, 20
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if disabled:
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=10, fill=(222, 229, 238, 220))
        knob = (188, 198, 211, 255)
    elif checked:
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=10, fill=(14, 143, 128, 235))
        knob = (255, 255, 255, 255)
    else:
        draw.rounded_rectangle(
            (0, 0, width - 1, height - 1), radius=10,
            fill=(232, 238, 245, 255), outline=(198, 211, 226, 200), width=1,
        )
        knob = (255, 255, 255, 255)
    x = 18 if checked else 2
    draw.ellipse((x, 2, x + 16, 18), fill=knob)
    return _photo(img)


def pill_image(width: int, height: int) -> "ImageTk.PhotoImage":
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1), radius=height // 2,
        fill=(255, 255, 255, 190), outline=(14, 143, 128, 70), width=1,
    )
    return _photo(img)


# ---------- 自定义控件 ----------

class CanvasTextVar:
    """把字符串变量直接写到 Canvas 文本项上，保持 .get()/.set() 接口。"""

    def __init__(self, canvas: "tk.Canvas", item: int, value: str = "") -> None:
        self.canvas = canvas
        self.item = item
        self.value = value
        canvas.itemconfigure(item, text=value)

    def get(self) -> str:
        return self.value

    def set(self, value: object) -> None:
        self.value = str(value)
        self.canvas.itemconfigure(self.item, text=self.value)


class GlassButton(tk.Label):
    def __init__(
        self,
        master: "tk.Misc",
        text: str,
        command: "Callable[[], None]",
        variant: str = "ghost",
        width: int = 150,
        height: int = 44,
    ) -> None:
        self._command = command
        self._state = "normal"
        self._normal = button_image(width, height, variant, False, False)
        self._hover = button_image(width, height, variant, True, False)
        self._disabled = button_image(width, height, variant, False, True)
        fg = "#FFFFFF" if variant == "primary" else TEAL
        super().__init__(
            master, text=text, image=self._normal, compound="center",
            bg=PANEL_SOLID, fg=fg, font=FONT_BUTTON, bd=0,
            highlightthickness=0, cursor="hand2",
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event: object) -> None:
        if self._state == "normal":
            tk.Label.configure(self, image=self._hover)

    def _on_leave(self, _event: object) -> None:
        if self._state == "normal":
            tk.Label.configure(self, image=self._normal)

    def _on_click(self, _event: object) -> None:
        if self._state == "normal":
            self._command()

    def configure(self, **kwargs: object) -> None:  # type: ignore[override]
        state = kwargs.pop("state", None)
        if state is not None:
            self._state = str(state)
            tk.Label.configure(
                self, image=self._disabled if self._state == "disabled" else self._normal
            )
        if kwargs:
            tk.Label.configure(self, **kwargs)


class Toggle(tk.Label):
    def __init__(
        self, master: "tk.Misc", text: str, variable: "tk.BooleanVar", width: int = 250
    ) -> None:
        self._variable = variable
        self._state = "normal"
        self._on = toggle_image(True, False)
        self._off = toggle_image(False, False)
        self._on_disabled = toggle_image(True, True)
        self._off_disabled = toggle_image(False, True)
        super().__init__(
            master, text=text, image=self._off, compound="left", padx=8,
            bg=PANEL_SOLID, fg=MUTED, font=FONT_BODY, bd=0,
            highlightthickness=0, cursor="hand2",
        )
        self.bind("<Button-1>", self._on_click)
        self._sync()

    def _sync(self) -> None:
        checked = bool(self._variable.get())
        if self._state == "disabled":
            image = self._on_disabled if checked else self._off_disabled
        else:
            image = self._on if checked else self._off
        tk.Label.configure(self, image=image, fg=TEXT if checked else MUTED)

    def _on_click(self, _event: object) -> None:
        if self._state == "normal":
            self._variable.set(not self._variable.get())
            self._sync()

    def configure(self, **kwargs: object) -> None:  # type: ignore[override]
        state = kwargs.pop("state", None)
        if state is not None:
            self._state = str(state)
            self._sync()
        if kwargs:
            tk.Label.configure(self, **kwargs)


class FlowProgress(tk.Canvas):
    """带缓慢高光的进度条；保留 maximum / value 的 configure/cget 接口。"""

    def __init__(self, master: "tk.Misc", width: int = 972, height: int = 14) -> None:
        super().__init__(
            master, width=width, height=height, bg=PANEL_SOLID,
            highlightthickness=0, bd=0,
        )
        self._width, self._height = width, height
        self._maximum = 1
        self._value = 0
        self._tick_count = 0
        self._alive = True
        self._bg = panel_image(width, height, radius=height // 2)
        self._fill_cache: dict[int, "ImageTk.PhotoImage"] = {}
        self.after(90, self._tick)

    def _fill_image(self, width: int) -> "ImageTk.PhotoImage":
        width = max(6, min(self._width, width))
        if width not in self._fill_cache:
            img = Image.new("RGBA", (width, self._height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            for x in range(width):
                t = x / max(width - 1, 1)
                color = (
                    int(14 * (1 - t) + 17 * t),
                    int(143 * (1 - t) + 112 * t),
                    int(128 * (1 - t) + 132 * t),
                    255,
                )
                draw.line((x, 0, x, self._height - 1), fill=color)
            self._fill_cache[width] = _photo(img)
        return self._fill_cache[width]

    def _redraw(self) -> None:
        self.delete("all")
        self.create_image(0, 0, image=self._bg, anchor="nw")
        ratio = max(0.0, min(1.0, self._value / max(self._maximum, 1)))
        if ratio > 0:
            fill_width = int(self._width * ratio)
            self.create_image(0, 0, image=self._fill_image(fill_width), anchor="nw")
            sheen_x = (self._tick_count * 7) % (fill_width + 60) - 30
            x1 = max(2, int(sheen_x))
            x2 = min(fill_width - 2, int(sheen_x) + 26)
            if x2 > x1:
                self.create_rectangle(
                    x1, 2, x2, self._height - 2, fill="#D9F5EE", outline=""
                )

    def _tick(self) -> None:
        if not self._alive:
            return
        self._tick_count += 1
        self._redraw()
        self.after(90, self._tick)

    def configure(self, **kwargs: object) -> None:  # type: ignore[override]
        maximum = kwargs.pop("maximum", None)
        value = kwargs.pop("value", None)
        if maximum is not None:
            self._maximum = max(1, int(maximum))
        if value is not None:
            self._value = max(0, int(value))
        if maximum is not None or value is not None:
            self._redraw()
        if kwargs:
            tk.Canvas.configure(self, **kwargs)

    def cget(self, key: str) -> object:  # type: ignore[override]
        if key == "maximum":
            return self._maximum
        if key == "value":
            return self._value
        return tk.Canvas.cget(self, key)

    def stop(self) -> None:
        self._alive = False


class GlassDialog(tk.Toplevel):
    """自有浅色玻璃弹窗，替代原生 Tcl 对话框。"""

    def __init__(
        self,
        parent: "tk.Tk",
        title: str,
        message: str,
        confirm: bool = False,
        kind: str = "info",
    ) -> None:
        super().__init__(parent)
        self.result = False
        self.transient(parent)
        self.overrideredirect(True)
        self.attributes("-alpha", 0.98)
        self.configure(bg="#EEF3F9")
        width, height = 540, 268
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

        canvas = tk.Canvas(
            self, width=width, height=height, bg="#EEF3F9", highlightthickness=0
        )
        canvas.pack(fill="both", expand=True)
        canvas.create_image(
            0, 0, image=panel_shadow_image(width - 24, height - 24), anchor="nw"
        )
        self._panel = panel_image(width - 24, height - 24, radius=20)
        canvas.create_image(12, 12, image=self._panel, anchor="nw")

        accent = CORAL if kind == "error" else TEAL
        canvas.create_rectangle(36, 42, 40, 78, fill=accent, outline="")
        canvas.create_text(
            58, 44, anchor="nw", text=title,
            font=("Microsoft YaHei UI", 14, "bold"), fill=TEXT,
        )
        wrapped = "\n".join(textwrap.wrap(message, width=38))[:400]
        canvas.create_text(
            58, 82, anchor="nw", text=wrapped,
            font=FONT_BODY, fill=MUTED, width=430,
        )

        if confirm:
            cancel = GlassButton(self, "取消", self._cancel, "ghost", width=110, height=40)
            ok = GlassButton(self, "确定", self._confirm, "primary", width=110, height=40)
            canvas.create_window(width - 280, height - 62, anchor="nw", window=cancel)
            canvas.create_window(width - 158, height - 62, anchor="nw", window=ok)
        else:
            ok = GlassButton(self, "知道了", self._confirm, "primary", width=120, height=40)
            canvas.create_window(width - 148, height - 62, anchor="nw", window=ok)
        self.bind("<Escape>", lambda _e: self._cancel())

        # 所有控件构造完成后再抓取输入，避免构造失败时留下不可见模态窗口。
        self.update_idletasks()
        try:
            self.wait_visibility()
            self.lift()
            self.grab_set()
        except tk.TclError:
            self.destroy()
            raise

    def _confirm(self) -> None:
        self.result = True
        self.destroy()

    def _cancel(self) -> None:
        self.result = False
        self.destroy()

    @classmethod
    def ask(
        cls, parent: "tk.Tk", title: str, message: str, confirm: bool = False, kind: str = "info"
    ) -> bool:
        dialog = cls(parent, title, message, confirm=confirm, kind=kind)
        parent.wait_window(dialog)
        return dialog.result

    @classmethod
    def show_info(cls, parent: "tk.Tk", title: str, message: str) -> None:
        cls.ask(parent, title, message)

    @classmethod
    def show_warning(cls, parent: "tk.Tk", title: str, message: str) -> None:
        cls.ask(parent, title, message, kind="warning")

    @classmethod
    def show_error(cls, parent: "tk.Tk", title: str, message: str) -> None:
        cls.ask(parent, title, message, kind="error")


# ---------- 配置与工具 ----------

def build_config(
    root: Path,
    package_id: str = DEFAULT_PACKAGE_ID,
    dry_run: bool = False,
    check_originals: bool = True,
    allow_skip_open_check: bool = False,
    log_file: Path | None = None,
) -> RunConfig:
    return RunConfig(
        root=Path(root),
        package_id=package_id or DEFAULT_PACKAGE_ID,
        dry_run=dry_run,
        check_originals=check_originals,
        allow_skip_open_check=allow_skip_open_check,
        log_file=log_file,
    )


def default_log_file() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return Path.home() / "Documents" / "wpsa_logs" / f"wpsa-{stamp}.log"


def dependency_summary() -> str:
    modules = {"docx": "python-docx", "openpyxl": "openpyxl", "pptx": "python-pptx"}
    missing = [
        package
        for module, package in modules.items()
        if importlib.util.find_spec(module) is None
    ]
    return "打开校验：完整" if not missing else "打开校验：缺少 " + "、".join(missing)


def strip_tag(line: str) -> str:
    return line.split("] ", 1)[1] if "] " in line else line


class FileLogger:
    def __init__(self, log_file: Path) -> None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        self._stream = log_file.open("a", encoding="utf-8")

    def write(self, event: Event) -> None:
        timestamp = datetime.now().isoformat(timespec="seconds")
        indented = event.message.replace("\n", f"\n{timestamp} ")
        self._stream.write(f"{timestamp} {indented}\n")
        self._stream.flush()

    def close(self) -> None:
        self._stream.close()


# ---------- 主界面 ----------

class WpsExamApp:
    def __init__(self, root: "tk.Tk") -> None:
        self.root = root
        self.root.title("WPS 作业助手")
        self.root.geometry(f"{W}x{H}")
        self.root.resizable(False, False)
        self.root.configure(bg="#F4F7FB")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.running = False
        self.dry_run = False
        self.total_files = 0
        self.finished_files = 0
        self.file_logger: FileLogger | None = None
        self._visual_alive = True
        self._images: list[object] = []

        self.root_path = tk.StringVar(value=str(default_root()))
        self.package_id = tk.StringVar(value=DEFAULT_PACKAGE_ID)
        self.check_originals = tk.BooleanVar(value=True)
        self.allow_skip = tk.BooleanVar(value=False)

        self._build_ui()
        self.root.after(80, self._process_events)

    def _keep(self, image: object) -> object:
        self._images.append(image)
        return image

    def _build_ui(self) -> None:
        canvas = tk.Canvas(
            self.root, width=W, height=H, bg="#F4F7FB", highlightthickness=0, bd=0
        )
        canvas.pack(fill="both", expand=True)
        self.canvas = canvas

        canvas.create_image(0, 0, image=self._keep(make_background()), anchor="nw")

        # 液态雾块：极慢浮动，透过毛玻璃面板形成轻微明暗变化。
        self._blob_images = [
            self._keep(blob_image(320, (103, 204, 188), 58)),
            self._keep(blob_image(360, (255, 184, 143), 42)),
            self._keep(blob_image(300, (128, 169, 221), 46)),
        ]
        self._blobs = [
            canvas.create_image(20, -40, image=self._blob_images[0], anchor="nw"),
            canvas.create_image(650, 110, image=self._blob_images[1], anchor="nw"),
            canvas.create_image(120, 500, image=self._blob_images[2], anchor="nw"),
        ]
        self._animate_blobs()

        # 顶部
        canvas.create_text(
            48, 32, anchor="nw", text="WPS 作业助手", font=FONT_TITLE, fill=TEXT
        )
        canvas.create_text(
            252, 49, anchor="nw", text=f"v{VERSION}", font=FONT_LABEL, fill=TEAL
        )
        canvas.create_text(
            49, 70, anchor="nw",
            text="把参考答案准确放进作答目录，然后立刻提交。",
            font=FONT_SUB, fill=MUTED,
        )
        canvas.create_image(
            856, 30, image=self._keep(pill_image(176, 34)), anchor="nw"
        )
        summary = dependency_summary()
        self.dependency_text = CanvasTextVar(
            canvas,
            canvas.create_text(944, 47, text=summary, font=FONT_LABEL, fill=TEAL),
            summary,
        )

        # 路径面板
        canvas.create_image(
            18, 92, image=self._keep(panel_shadow_image(1024, 176)), anchor="nw"
        )
        canvas.create_image(
            28, 104, image=self._keep(panel_image(1024, 176)), anchor="nw"
        )
        canvas.create_text(52, 124, anchor="nw", text="练习包路径", font=FONT_LABEL, fill=MUTED)
        canvas.create_text(866, 124, anchor="nw", text="包编号", font=FONT_LABEL, fill=MUTED)

        self.path_entry = tk.Entry(
            canvas, textvariable=self.root_path, width=78,
            bg=ENTRY_BG, fg=TEXT, insertbackground=TEAL,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=ENTRY_LINE, highlightcolor=TEAL,
            font=FONT_BODY,
        )
        canvas.create_window(52, 148, anchor="nw", window=self.path_entry)

        self.browse_button = GlassButton(
            canvas, "浏览…", self._browse, "ghost", width=88, height=30
        )
        canvas.create_window(762, 147, anchor="nw", window=self.browse_button)

        self.package_entry = tk.Entry(
            canvas, textvariable=self.package_id, width=18,
            bg=ENTRY_BG, fg=TEXT, insertbackground=TEAL,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=ENTRY_LINE, highlightcolor=TEAL,
            font=FONT_BODY,
        )
        canvas.create_window(866, 148, anchor="nw", window=self.package_entry)

        self.originals_checkbox = Toggle(
            canvas, "校验原始素材快照", self.check_originals, width=210
        )
        canvas.create_window(52, 202, anchor="nw", window=self.originals_checkbox)
        self.skip_checkbox = Toggle(
            canvas, "允许跳过打开校验（不推荐）", self.allow_skip, width=280
        )
        canvas.create_window(300, 202, anchor="nw", window=self.skip_checkbox)

        # 操作区
        self.execute_button = GlassButton(
            canvas, "开始执行", lambda: self._start_task(dry_run=False),
            "primary", width=190, height=46,
        )
        canvas.create_window(52, 300, anchor="nw", window=self.execute_button)
        self.preview_button = GlassButton(
            canvas, "只读预览", lambda: self._start_task(dry_run=True),
            "ghost", width=150, height=46,
        )
        canvas.create_window(254, 300, anchor="nw", window=self.preview_button)
        self.open_button = GlassButton(
            canvas, "打开作答目录", self._open_answer_directory,
            "ghost", width=140, height=42,
        )
        canvas.create_window(800, 302, anchor="nw", window=self.open_button)
        self.clear_button = GlassButton(
            canvas, "清空日志", self._clear_log, "ghost", width=102, height=42
        )
        canvas.create_window(950, 302, anchor="nw", window=self.clear_button)

        # 状态面板
        canvas.create_image(
            18, 354, image=self._keep(panel_shadow_image(1024, 112)), anchor="nw"
        )
        canvas.create_image(
            28, 366, image=self._keep(panel_image(1024, 112)), anchor="nw"
        )
        self.status = CanvasTextVar(
            canvas,
            canvas.create_text(
                52, 384, anchor="nw", text="准备就绪",
                font=("Microsoft YaHei UI", 12, "bold"), fill=TEXT,
            ),
            "准备就绪",
        )
        self.progress = FlowProgress(canvas, width=972, height=14)
        canvas.create_window(54, 418, anchor="nw", window=self.progress)
        canvas.create_text(52, 447, anchor="nw", text="结果", font=FONT_LABEL, fill=DIM)
        self.summary = CanvasTextVar(
            canvas,
            canvas.create_text(96, 447, anchor="nw", text="—", font=FONT_BODY, fill=MUTED),
            "—",
        )
        canvas.create_text(560, 447, anchor="nw", text="校验", font=FONT_LABEL, fill=DIM)
        self.validation = CanvasTextVar(
            canvas,
            canvas.create_text(604, 447, anchor="nw", text="—", font=FONT_BODY, fill=MUTED),
            "—",
        )

        # 日志面板
        canvas.create_image(
            18, 484, image=self._keep(panel_shadow_image(1024, 236)), anchor="nw"
        )
        canvas.create_image(
            28, 496, image=self._keep(panel_image(1024, 236)), anchor="nw"
        )
        canvas.create_text(52, 514, anchor="nw", text="运行日志", font=FONT_LABEL, fill=MUTED)
        canvas.create_text(
            1018, 514, anchor="ne", text="带时间戳的审计副本自动保存",
            font=FONT_LABEL, fill=DIM,
        )
        self.log = tk.Text(
            canvas, width=112, height=9, wrap="none",
            bg=LOG_BG, fg=LOG_FG, insertbackground=TEAL,
            relief="flat", bd=0, highlightthickness=0,
            padx=10, pady=8, font=FONT_MONO,
        )
        canvas.create_window(52, 540, anchor="nw", window=self.log)
        self.log_scroll = tk.Scrollbar(
            canvas, command=self.log.yview, bg="#E4EBF4",
            troughcolor="#F4F7FB", activebackground="#CBD8E8", width=10,
        )
        self.log.configure(yscrollcommand=self.log_scroll.set)
        canvas.create_window(1014, 540, anchor="nw", window=self.log_scroll, height=174)

    def _animate_blobs(self) -> None:
        if not self._visual_alive:
            return
        t = time.monotonic()
        motion = [
            (20, -40, 26, 18, 0.10, 0.0),
            (650, 110, 34, 22, 0.075, 1.8),
            (120, 500, 28, 16, 0.085, 3.1),
        ]
        for index, (bx, by, ax, ay, speed, phase) in enumerate(motion):
            x = bx + ax * math.sin(t * speed + phase)
            y = by + ay * math.cos(t * speed * 0.8 + phase)
            self.canvas.coords(self._blobs[index], x, y)
        self.root.after(50, self._animate_blobs)

    # ---------- 交互 ----------

    def _browse(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.root_path.get())
        if selected:
            self.root_path.set(selected)

    def _open_answer_directory(self) -> None:
        answer_root = package_dir(
            Path(self.root_path.get().strip()),
            self.package_id.get().strip() or DEFAULT_PACKAGE_ID,
            ANSWER_ROOT_SUFFIX,
        )
        if not answer_root.is_dir():
            GlassDialog.show_warning(self.root, "目录不存在", f"未找到：\n{answer_root}")
            return
        import os

        if os.name == "nt":
            os.startfile(answer_root)  # type: ignore[attr-defined]

    def _clear_log(self) -> None:
        if self.running:
            return
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.summary.set("—")
        self.validation.set("—")
        self.status.set("准备就绪")
        self.total_files = 0
        self.finished_files = 0
        self.progress.configure(maximum=1, value=0)

    def _start_task(self, dry_run: bool) -> None:
        if self.running:
            return
        root_text = self.root_path.get().strip()
        if not root_text:
            GlassDialog.show_warning(self.root, "缺少路径", "请选择练习包路径。")
            return
        root = Path(root_text)
        if not root.is_dir():
            GlassDialog.show_warning(self.root, "目录不存在", f"未找到：\n{root}")
            return
        if not dry_run:
            confirmed = GlassDialog.ask(
                self.root,
                "确认覆盖",
                "将覆盖参考中列出的同名作答文件，不创建备份；\n"
                "其他素材保留，原始素材不修改。\n\n"
                "请确认已关闭相关作答文档，完成后立即提交本套。",
                confirm=True,
                kind="warning",
            )
            if not confirmed:
                return

        log_file = default_log_file()
        try:
            self.file_logger = FileLogger(log_file)
        except OSError as exc:
            GlassDialog.show_warning(self.root, "日志不可用", f"无法写入审计日志：{exc}")
            self.file_logger = None

        config = build_config(
            root=root,
            package_id=self.package_id.get().strip(),
            dry_run=dry_run,
            check_originals=self.check_originals.get(),
            allow_skip_open_check=self.allow_skip.get(),
            log_file=log_file if self.file_logger else None,
        )

        self.running = True
        self.dry_run = dry_run
        self.total_files = 0
        self.finished_files = 0
        self.progress.configure(maximum=1, value=0)
        self.summary.set("—")
        self.validation.set("—")
        self.status.set("正在只读预览…" if dry_run else "正在等待并执行…")
        self._set_controls(False)
        self._append_log("开始只读预览" if dry_run else "开始执行")
        if self.file_logger:
            self._append_log(f"[日志] 运行日志追加写入：{log_file}")

        threading.Thread(target=self._worker, args=(config,), daemon=True).start()

    def _worker(self, config: RunConfig) -> None:
        try:
            result = run(config, self._emit_event)
            self.events.put(("result", result))
        except Exception as exc:
            self._emit_event(Event("fail", f"[失败] 界面任务异常：{exc}"))
            self.events.put(("result", RunResult(error=str(exc))))

    def _emit_event(self, event: Event) -> None:
        if self.file_logger is not None:
            try:
                self.file_logger.write(event)
            except OSError:
                pass
        self.events.put(("event", event))

    def _process_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "event":
                    self._handle_event(payload)  # type: ignore[arg-type]
                elif kind == "result":
                    self._finish(payload)  # type: ignore[arg-type]
        except queue.Empty:
            pass
        self.root.after(80, self._process_events)

    def _handle_event(self, event: Event) -> None:
        self._append_log(event.message)
        if event.kind == "detect":
            self.total_files = int(event.data.get("total_files", 0))
            self.progress.configure(maximum=max(self.total_files, 1), value=0)
            self.status.set(f"已检测 {self.total_files} 个参考文件")
        elif event.kind in ("preview", "write"):
            self.finished_files += 1
            self.progress.configure(value=self.finished_files)
            self.status.set(
                f"已处理 {self.finished_files}/{self.total_files or '?'} 个文件"
            )
        elif event.kind in ("preview_summary", "copy_summary"):
            self.summary.set(strip_tag(event.message))
        elif event.kind == "check_summary":
            self.validation.set(strip_tag(event.message))
        elif event.kind == "retry":
            self.status.set("正在重试校验失败的文件…")

    def _finish(self, result: RunResult) -> None:
        self.running = False
        self._set_controls(True)
        if self.file_logger is not None:
            self.file_logger.close()
            self.file_logger = None

        if result.return_code == 0:
            if result.dry_run:
                self.status.set("预览完成，未修改文件")
            else:
                self.status.set("执行成功，请立即提交本套")
                self.progress.configure(value=self.progress.cget("maximum"))
                GlassDialog.show_info(
                    self.root, "执行完成", "写入与校验已完成。\n请立即提交本套。"
                )
            return

        only_skipped = (
            result.open_skipped
            and not result.copy_failed
            and not result.md5_mismatch
            and not result.missing_questions
            and not result.open_failed
            and not result.originals_changed
        )
        if only_skipped:
            self.status.set(
                f"未完成：{result.open_skipped} 项打开校验因缺少依赖被跳过"
            )
            GlassDialog.show_warning(
                self.root,
                "执行未完成",
                "写入与 MD5 校验已完成，但打开校验被跳过。\n"
                "请安装依赖后重跑；或勾选“允许跳过打开校验”。",
            )
        else:
            self.status.set("未完成，请查看日志")
            GlassDialog.show_error(
                self.root, "执行未完成", "请查看日志中的失败项并处理。"
            )

    def _set_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for widget in (
            self.preview_button,
            self.execute_button,
            self.clear_button,
            self.open_button,
            self.browse_button,
            self.path_entry,
            self.package_entry,
            self.originals_checkbox,
            self.skip_checkbox,
        ):
            widget.configure(state=state)

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _on_close(self) -> None:
        if self.running:
            GlassDialog.show_warning(
                self.root, "任务正在运行", "为避免复制中断，请等待当前任务完成。"
            )
            return
        self._visual_alive = False
        self.progress.stop()
        self.root.destroy()


def tkinter_error_message() -> str:
    return (
        "当前 Python 环境无法启动桌面界面（缺少 Tkinter 或 Pillow）。\n\n"
        f"解释器：{sys.executable}\n"
        "请使用：\n"
        r"C:\Users\Administrator\AppData\Local\Python\bin\python.exe"
        "\n或运行打包好的 dist/WPS作业助手.exe。"
    )


def main() -> int:
    if sys.argv[1:]:
        return cli_main(sys.argv[1:])
    if tk is None:
        message = tkinter_error_message()
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, message, "WPS 作业助手", 0x10)
        else:
            print(message, file=sys.stderr)
        return 1
    try:
        root = tk.Tk()
        WpsExamApp(root)
        root.mainloop()
        return 0
    except Exception as exc:
        import traceback

        detail = traceback.format_exc()
        log_path = Path.home() / "Documents" / "wpsa_logs" / "gui-error.log"
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(detail, encoding="utf-8")
        except OSError:
            pass
        message = f"界面启动失败：{exc}\n\n详情：{log_path}"
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, message, "WPS 作业助手", 0x10)
        else:
            print(message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
