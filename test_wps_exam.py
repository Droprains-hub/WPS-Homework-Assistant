from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import wps_exam
from wps_core import copier, opencheck, originals, scanner
from wps_core.models import Event, RunConfig
from wps_core.runner import run

PROJECT = Path(__file__).resolve().parent
SCRIPT = PROJECT / "wps_exam.py"
TK_AVAILABLE = importlib.util.find_spec("tkinter") is not None


class WpsExamTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory(
            prefix=".test-wps-exam-", dir=PROJECT
        )
        self.root = Path(self._temporary_directory.name)
        self.reference_root = self.root / "wps000000001_参考答案"
        self.answer_root = self.root / "wps000000001_作答文件"
        self.original_root = self.root / "wps000000001_原始素材"

    def tearDown(self) -> None:
        self._temporary_directory.cleanup()

    def make_question(self, number: str) -> Path:
        question = self.reference_root / f"参考答案_题目{number}"
        question.mkdir(parents=True, exist_ok=True)
        return question

    def make_valid_package(self, numbers: tuple[str, ...] = ("01",)) -> None:
        for number in numbers:
            question = self.make_question(number)
            (question / f"答案{number}.txt").write_bytes(f"answer-{number}".encode())

    def run_script(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        environment = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--root",
                str(self.root),
                "--interval",
                "0.05",
                *extra_args,
            ],
            cwd=PROJECT,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def run_in_process(
        self, config: RunConfig | None = None, **overrides
    ) -> tuple["wps_exam.RunResult", list[Event]]:
        events: list[Event] = []
        if config is None:
            config = RunConfig(
                root=self.root,
                timeout=5.0,
                interval=0.05,
                stable_polls=2,
                **overrides,
            )
        result = run(config, events.append)
        return result, events

    @staticmethod
    def snapshot(root: Path) -> dict[str, str]:
        return {
            path.relative_to(root).as_posix(): hashlib.md5(
                path.read_bytes()
            ).hexdigest()
            for path in root.rglob("*")
            if path.is_file()
        }

    def assert_success(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

    # ---------- 端到端（子进程，验证 CLI 兼容性） ----------

    def test_copy_missing_idempotence_and_original_snapshot(self) -> None:
        for number in ("01", "02", "03"):
            self.make_question(number)

        question_01 = self.reference_root / "参考答案_题目01"
        (question_01 / "答案.txt").write_bytes(b"new-01")
        (question_01 / "附件").mkdir()
        (question_01 / "附件" / "说明.txt").write_bytes(b"nested")
        (self.reference_root / "参考答案_题目02" / "答案.txt").write_bytes(
            b"new-02"
        )

        answer_01 = self.answer_root / "作答文件_题目01"
        answer_01.mkdir(parents=True)
        (answer_01 / "答案.txt").write_bytes(b"old")
        (answer_01 / "素材.png").write_bytes(b"keep")

        original_01 = self.original_root / "原始素材_题目01"
        original_01.mkdir(parents=True)
        (original_01 / "素材.png").write_bytes(b"original")
        original_before = self.snapshot(self.original_root)

        first = self.run_script("--check-originals", "--stable-polls", "2")
        self.assertEqual(first.returncode, 1, first.stdout + first.stderr)
        self.assertIn("题目03 参考答案为空", first.stdout)
        self.assertEqual((answer_01 / "答案.txt").read_bytes(), b"new-01")
        self.assertEqual(
            (answer_01 / "附件" / "说明.txt").read_bytes(), b"nested"
        )
        self.assertEqual((answer_01 / "素材.png").read_bytes(), b"keep")
        self.assertEqual(
            (self.answer_root / "作答文件_题目02" / "答案.txt").read_bytes(),
            b"new-02",
        )
        self.assertEqual(self.snapshot(self.original_root), original_before)

        (self.reference_root / "参考答案_题目03" / "答案.txt").write_bytes(
            b"new-03"
        )
        second = self.run_script("--check-originals", "--stable-polls", "2")
        self.assert_success(second)
        self.assertIn("MD5不一致=0", second.stdout)
        self.assertIn("原始素材未被修改", second.stdout)
        answer_snapshot = self.snapshot(self.answer_root)

        third = self.run_script("--check-originals", "--stable-polls", "2")
        self.assert_success(third)
        self.assertEqual(self.snapshot(self.answer_root), answer_snapshot)

    def test_timeout_does_not_write(self) -> None:
        self.reference_root.mkdir(parents=True)
        result = self.run_script("--timeout", "0.2", "--interval", "0.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("练习包尚未加载完成", result.stdout)
        self.assertFalse(self.answer_root.exists())

    def test_dry_run_previews_without_writing(self) -> None:
        question = self.make_question("01")
        (question / "已有.txt").write_bytes(b"reference")
        (question / "新增.pdf").write_bytes(b"pdf")
        answer = self.answer_root / "作答文件_题目01"
        answer.mkdir(parents=True)
        (answer / "已有.txt").write_bytes(b"old")

        result = self.run_script("--dry-run", "--stable-polls", "2")

        self.assert_success(result)
        self.assertIn("[预览汇总] 覆盖=1 | 新增=1", result.stdout)
        self.assertIn("未修改任何文件", result.stdout)
        self.assertEqual((answer / "已有.txt").read_bytes(), b"old")
        self.assertFalse((answer / "新增.pdf").exists())

    def test_invalid_docx_fails_open_check(self) -> None:
        question = self.make_question("01")
        (question / "损坏.docx").write_bytes(b"not-a-zip")
        result = self.run_script("--stable-polls", "2")
        self.assertEqual(result.returncode, 1)
        self.assertIn("可打开性校验失败", result.stdout)
        self.assertIn("MD5不一致=0", result.stdout)

    def test_custom_package_id(self) -> None:
        reference = self.root / "wps000000099_参考答案" / "参考答案_题目01"
        reference.mkdir(parents=True)
        (reference / "答案.txt").write_bytes(b"data")
        result = self.run_script(
            "--package-id", "wps000000099", "--stable-polls", "2"
        )
        self.assert_success(result)
        target = (
            self.root
            / "wps000000099_作答文件"
            / "作答文件_题目01"
            / "答案.txt"
        )
        self.assertEqual(target.read_bytes(), b"data")

    def test_log_file_records_run(self) -> None:
        self.make_valid_package()
        log_file = self.root / "audit.log"
        result = self.run_script(
            "--stable-polls", "2", "--log-file", str(log_file)
        )
        self.assert_success(result)
        content = log_file.read_text(encoding="utf-8")
        self.assertIn("[汇总] 复制成功=1", content)
        self.assertIn("运行开始", content)

    # ---------- 复制与校验（单元） ----------

    def test_md5_mismatch_is_retried(self) -> None:
        source = self.root / "source.txt"
        target = self.root / "target.txt"
        source.write_bytes(b"correct")
        real_md5 = copier.md5_file
        calls = {"count": 0}

        def flaky_md5(path: Path) -> str:
            calls["count"] += 1
            if calls["count"] == 1:
                return "0" * 32  # 模拟首次复核不一致
            return real_md5(path)

        with mock.patch.object(copier, "md5_file", side_effect=flaky_md5):
            succeeded, mismatch = copier.copy_and_verify(
                source, target, "01", Path("答案.txt"), retries=1
            )

        self.assertTrue(succeeded)
        self.assertFalse(mismatch)
        self.assertEqual(calls["count"], 2)
        self.assertEqual(target.read_bytes(), b"correct")

    def test_permission_error_is_retried(self) -> None:
        source = self.root / "source.txt"
        target = self.root / "target.txt"
        source.write_bytes(b"data")
        real_copy = copier.copy_with_digest
        calls = {"count": 0}

        def locked_then_ok(src: Path, dst: Path) -> str:
            calls["count"] += 1
            if calls["count"] == 1:
                raise PermissionError("file locked")
            return real_copy(src, dst)

        with mock.patch.object(
            copier, "copy_with_digest", side_effect=locked_then_ok
        ):
            succeeded, mismatch = copier.copy_and_verify(
                source, target, "01", Path("答案.txt"), retries=1
            )

        self.assertTrue(succeeded)
        self.assertFalse(mismatch)
        self.assertEqual(calls["count"], 2)

    def test_persistent_md5_mismatch_fails_after_retries(self) -> None:
        source = self.root / "source.txt"
        target = self.root / "target.txt"
        source.write_bytes(b"data")

        with mock.patch.object(copier, "md5_file", return_value="0" * 32):
            succeeded, mismatch = copier.copy_and_verify(
                source, target, "01", Path("答案.txt"), retries=2
            )

        self.assertFalse(succeeded)
        self.assertTrue(mismatch)
        self.assertFalse(target.exists())

    def test_interrupted_copy_preserves_existing_target(self) -> None:
        source = self.root / "source.txt"
        target = self.root / "target.txt"
        source.write_bytes(b"new")
        target.write_bytes(b"old")

        def interrupted_copy(src: Path, dst: Path) -> str:
            Path(dst).write_bytes(b"partial")
            raise OSError("simulated interruption")

        with mock.patch.object(
            copier, "copy_with_digest", side_effect=interrupted_copy
        ):
            succeeded, mismatch = copier.copy_and_verify(
                source, target, "01", Path("答案.txt"), retries=1
            )

        self.assertFalse(succeeded)
        self.assertFalse(mismatch)
        self.assertEqual(target.read_bytes(), b"old")
        leftover_temporary_files = [
            path.name for path in self.root.iterdir() if path.name.startswith(".wpscopy-")
        ]
        self.assertEqual(leftover_temporary_files, [])

    # ---------- 稳定性等待 ----------

    def test_wait_requires_consecutive_stable_polls(self) -> None:
        file_entry = ("f", "答案.txt", 10, 1)
        signatures = [
            (file_entry,),
            (file_entry,),
            (("f", "答案.txt", 11, 2),),  # 中途变化，稳定计数应重置
            (file_entry,),
            (file_entry,),
            (file_entry,),
        ]
        with mock.patch.object(
            scanner, "reference_signature", side_effect=signatures
        ), mock.patch.object(scanner.time, "sleep") as sleep:
            result = scanner.wait_for_references(
                Path("unused"),
                deadline=time.monotonic() + 10,
                interval=0.05,
                stable_polls=2,
            )

        self.assertEqual(result, (file_entry,))
        self.assertEqual(sleep.call_count, 5)

    def test_wait_timeout_returns_none(self) -> None:
        with mock.patch.object(scanner, "reference_signature", return_value=()):
            result = scanner.wait_for_references(
                Path("unused"),
                deadline=time.monotonic() + 0.05,
                interval=0.01,
            )
        self.assertIsNone(result)

    def test_signature_tracks_directory_changes(self) -> None:
        question = self.make_question("01")
        first = scanner.reference_signature(self.reference_root)
        time.sleep(0.02)
        (question / "新文件.txt").write_bytes(b"x")
        second = scanner.reference_signature(self.reference_root)
        self.assertNotEqual(first, second)

    # ---------- 原始素材比对 ----------

    def test_verify_originals_detects_change(self) -> None:
        self.original_root.mkdir(parents=True)
        (self.original_root / "素材.txt").write_bytes(b"before")
        before = originals.snapshot_tree(self.original_root)
        (self.original_root / "素材.txt").write_bytes(b"after")

        events: list[Event] = []
        changed = originals.verify_originals(self.original_root, before, events.append)

        self.assertTrue(changed)
        self.assertTrue(any("原始素材快照发生变化" in e.message for e in events))

    # ---------- 打开校验 ----------

    @unittest.skipUnless(importlib.util.find_spec("docx"), "缺少 python-docx")
    def test_valid_docx_passes_open_check(self) -> None:
        from docx import Document

        document = Document()
        document.add_paragraph("hi")
        path = self.root / "有效.docx"
        document.save(str(path))
        opencheck.check_openable(path, ".docx")

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "缺少 openpyxl")
    def test_valid_xlsx_passes_open_check(self) -> None:
        from openpyxl import Workbook

        path = self.root / "有效.xlsx"
        Workbook().save(str(path))
        opencheck.check_openable(path, ".xlsx")

    @unittest.skipUnless(importlib.util.find_spec("pptx"), "缺少 python-pptx")
    def test_valid_pptx_passes_open_check(self) -> None:
        from pptx import Presentation

        path = self.root / "有效.pptx"
        Presentation().save(str(path))
        opencheck.check_openable(path, ".pptx")

    # ---------- 结构化结果（GUI/CLI 解耦） ----------

    def test_run_returns_structured_result_and_events(self) -> None:
        self.make_valid_package(("01", "02"))
        result, events = self.run_in_process()

        self.assertEqual(result.return_code, 0)
        self.assertEqual(result.question_count, 2)
        self.assertEqual(result.total_files, 2)
        self.assertEqual(result.copy_succeeded, 2)
        kinds = [event.kind for event in events]
        self.assertIn("detect", kinds)
        self.assertIn("copy_summary", kinds)
        self.assertIn("check_summary", kinds)
        detect = next(e for e in events if e.kind == "detect")
        self.assertEqual(detect.data["total_files"], 2)

    def test_open_check_skipped_fails_unless_allowed(self) -> None:
        self.make_valid_package()
        (self.reference_root / "参考答案_题目01" / "文档.docx").write_bytes(b"x")

        with mock.patch.object(
            opencheck, "check_openable", side_effect=ImportError("no module")
        ):
            blocked, _ = self.run_in_process()
            allowed, _ = self.run_in_process(allow_skip_open_check=True)

        self.assertEqual(blocked.return_code, 1)
        self.assertGreater(blocked.open_skipped, 0)
        self.assertEqual(allowed.return_code, 0)

    # ---------- GUI（需 Tkinter） ----------

    @unittest.skipUnless(TK_AVAILABLE, "当前 Python 无 Tkinter")
    def test_gui_config_builder(self) -> None:
        from wps_exam_gui import build_config

        preview = build_config(self.root, dry_run=True, check_originals=False)
        execute = build_config(
            self.root,
            package_id="wps000000002",
            dry_run=False,
            check_originals=True,
            allow_skip_open_check=True,
        )

        self.assertEqual(preview.root, self.root)
        self.assertTrue(preview.dry_run)
        self.assertFalse(preview.check_originals)
        self.assertEqual(preview.package_id, "wps000000001")
        self.assertFalse(execute.dry_run)
        self.assertTrue(execute.check_originals)
        self.assertTrue(execute.allow_skip_open_check)
        self.assertEqual(execute.package_id, "wps000000002")

    @unittest.skipUnless(TK_AVAILABLE, "当前 Python 无 Tkinter")
    def test_gui_handles_structured_events(self) -> None:
        import tkinter as tk

        from wps_exam_gui import WpsExamApp

        gui_root = tk.Tk()
        gui_root.withdraw()
        app = WpsExamApp(gui_root)
        try:
            app._handle_event(Event("detect", "[检测] ...", data={"total_files": 5}))
            self.assertEqual(app.total_files, 5)
            app._handle_event(Event("write", "[写入] 题目01 a.txt OK"))
            app._handle_event(Event("preview", "[预览] 题目01 b.txt | 新增"))
            self.assertEqual(app.finished_files, 2)
            app._handle_event(
                Event(
                    "check_summary",
                    "[校验] MD5不一致=0 | 可打开抽检通过=2/2 | 失败=0 | 跳过=0",
                )
            )
            self.assertIn("MD5不一致=0", app.validation.get())
            self.assertIn("题目01 a.txt OK", app.log.get("1.0", "end"))
        finally:
            gui_root.destroy()

    @unittest.skipUnless(TK_AVAILABLE, "当前 Python 无 Tkinter")
    def test_gui_finish_warns_when_open_checks_skipped(self) -> None:
        import tkinter as tk

        from wps_exam_gui import WpsExamApp

        gui_root = tk.Tk()
        gui_root.withdraw()
        app = WpsExamApp(gui_root)
        try:
            with mock.patch("wps_exam_gui.GlassDialog.show_warning") as warning:
                result = wps_exam.RunResult(
                    return_code=1, copy_succeeded=3, open_total=3, open_skipped=3
                )
                app._finish(result)
            self.assertTrue(warning.called)
            self.assertIn("跳过", app.status.get())
        finally:
            gui_root.destroy()

    @unittest.skipUnless(TK_AVAILABLE, "当前 Python 无 Tkinter")
    def test_glass_dialog_is_visible_and_releases_grab(self) -> None:
        import tkinter as tk

        from wps_exam_gui import GlassDialog, WpsExamApp

        root = tk.Tk()
        root.geometry("+120+120")
        WpsExamApp(root)
        state: dict[str, bool] = {}

        def open_dialog() -> None:
            GlassDialog.ask(root, "测试弹窗", "用于验证输入抓取与关闭。", confirm=True)

        def inspect() -> None:
            grab = root.grab_current()
            state["grab"] = grab is not None
            state["visible"] = bool(grab and grab.winfo_viewable())
            if grab:
                grab._cancel()

        root.after(150, open_dialog)
        root.after(700, inspect)
        root.after(1400, root.quit)
        try:
            root.mainloop()
        finally:
            if root.winfo_exists():
                root.destroy()

        self.assertTrue(state.get("grab"), "弹窗未抓取输入，确认按钮会失效")
        self.assertTrue(state.get("visible"), "弹窗不可见却抓取了输入")

    @unittest.skipUnless(TK_AVAILABLE, "当前 Python 无 Tkinter")
    def test_gui_preview_end_to_end(self) -> None:
        import tkinter as tk

        from wps_exam_gui import WpsExamApp

        question = self.make_question("01")
        (question / "答案.txt").write_bytes(b"reference")
        gui_root = tk.Tk()
        gui_root.withdraw()
        app = WpsExamApp(gui_root)
        try:
            app.root_path.set(str(self.root))
            app.check_originals.set(False)
            app._start_task(dry_run=True)
            deadline = time.monotonic() + 15
            while app.running and time.monotonic() < deadline:
                gui_root.update()
                time.sleep(0.02)
            gui_root.update()
            self.assertFalse(app.running, "界面预览任务超时")
            self.assertIn("预览完成", app.status.get())
            self.assertIn("未修改任何文件", app.log.get("1.0", "end"))
            self.assertFalse(self.answer_root.exists())
        finally:
            gui_root.destroy()


if __name__ == "__main__":
    unittest.main()
