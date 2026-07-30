#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import progress_cli

PY = sys.executable
CLI = os.path.join(SCRIPTS, "progress_cli.py")


class TestEvaluateFinalState(unittest.TestCase):
    def test_evaluate_missing_chapters(self):
        state = {"planned_chapters": 3, "completed_chapters": [1], "retrieve_names": ["妻子的第二个手机_副本"], "phase": "writing"}
        r = progress_cli.evaluate_final_state(state, {})
        self.assertFalse(r["ready_for_gate"])
        self.assertEqual(r["missing_chapters"], [2, 3])
        self.assertEqual(r["progress"], "1/3")

    def test_evaluate_requires_retrieve_or_selection(self):
        state = {"planned_chapters": 2, "completed_chapters": [1, 2], "retrieve_names": [], "phase": "gate"}
        r = progress_cli.evaluate_final_state(state, {})
        self.assertFalse(r["ready_for_gate"])
        self.assertFalse(r["has_retrieve"])
        self.assertFalse(r["has_selection"])

    def test_evaluate_complete_ready(self):
        state = {"planned_chapters": 2, "completed_chapters": [1, 2], "retrieve_names": ["妻子的第二个手机_副本"], "phase": "gate"}
        r = progress_cli.evaluate_final_state(state, {})
        self.assertTrue(r["ready_for_gate"])
        self.assertEqual(r["phase"], "done")

    def test_evaluate_selection_overrides_without_mutating(self):
        state = {"planned_chapters": 10, "completed_chapters": [1, 2], "retrieve_names": ["妻子的第二个手机_副本"], "phase": "writing"}
        r = progress_cli.evaluate_final_state(state, {"chapters": 2, "target_chars": 2000})
        self.assertTrue(r["ready_for_gate"])
        self.assertEqual(r["planned_chapters"], 2)
        self.assertEqual(state["planned_chapters"], 10)


class TestProgressCli(unittest.TestCase):
    def test_init_from_selection_json(self):
        """无 --chapters 时从 用户选题.json 同步。"""
        d = Path(tempfile.mkdtemp())
        try:
            (d / "用户选题.json").write_text(
                json.dumps({"chapters": 14, "target_chars": 14000, "tags": ["重生", "复仇"]},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            r = subprocess.run(
                [PY, CLI, "init", "--delivery", str(d)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            st = json.loads(r.stdout)
            self.assertEqual(st["planned_chapters"], 14)
            self.assertEqual(st["target_chars"], 14000)
            self.assertIn("重生", st["tags"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_init_default_not_12(self):
        """无选题且无 --chapters → 默认 10 而非 12。"""
        d = Path(tempfile.mkdtemp())
        try:
            r = subprocess.run(
                [PY, CLI, "init", "--delivery", str(d)],
                capture_output=True, text=True, timeout=30,
            )
            st = json.loads(r.stdout)
            self.assertEqual(st["planned_chapters"], 10)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_lifecycle(self):
        d = Path(tempfile.mkdtemp())
        try:
            r = subprocess.run(
                [PY, CLI, "init", "--delivery", str(d), "--chapters", "10", "--tags", "婚恋,证据"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            st = json.loads(r.stdout)
            self.assertEqual(st["planned_chapters"], 10)
            self.assertEqual(st["phase"], "init")

            r = subprocess.run(
                [PY, CLI, "set-retrieve", "--delivery", str(d),
                 "--names", "妻子的第二个手机_副本"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0)
            st = json.loads(r.stdout)
            self.assertIn("妻子的第二个手机_副本", st["retrieve_names"])

            r = subprocess.run(
                [PY, CLI, "claim-chapter", "--delivery", str(d), "--chapter", "1"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0)
            self.assertEqual(json.loads(r.stdout)["current_chapter"], 1)

            r = subprocess.run(
                [PY, CLI, "complete-chapter", "--delivery", str(d),
                 "--chapter", "1", "--chars", "900"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0)
            st = json.loads(r.stdout)
            self.assertIn(1, st["completed_chapters"])

            r = subprocess.run(
                [PY, CLI, "status", "--delivery", str(d), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0)
            st = json.loads(r.stdout)
            self.assertTrue(st["exists"])
            self.assertEqual(st["progress"], "1/10")

            # 未写满 → final 不 ready
            r = subprocess.run(
                [PY, CLI, "final-state", "--delivery", str(d), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            st = json.loads(r.stdout)
            self.assertFalse(st["ready_for_gate"])
            self.assertTrue(st["missing_chapters"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_final_ready_requires_retrieve_or_selection(self):
        """章写满但无检索且无用户选题 → ready_for_gate=false；有检索才 true。"""
        d = Path(tempfile.mkdtemp())
        try:
            r = subprocess.run(
                [PY, CLI, "init", "--delivery", str(d), "--chapters", "10"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            for i in range(1, 11):
                r = subprocess.run(
                    [PY, CLI, "complete-chapter", "--delivery", str(d),
                     "--chapter", str(i), "--chars", "900"],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(
                [PY, CLI, "final-state", "--delivery", str(d), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            st = json.loads(r.stdout)
            self.assertEqual(st["missing_chapters"], [])
            self.assertFalse(
                st["ready_for_gate"],
                "无 retrieve_names / 用户选题 时不得 ready_for_gate",
            )

            r = subprocess.run(
                [PY, CLI, "set-retrieve", "--delivery", str(d),
                 "--names", "妻子的第二个手机_副本"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r.returncode, 0)
            r = subprocess.run(
                [PY, CLI, "final-state", "--delivery", str(d), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            st = json.loads(r.stdout)
            self.assertTrue(st["ready_for_gate"])
            self.assertTrue(st.get("has_retrieve"))
            self.assertEqual(st["phase"], "done")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_all_cmds_accept_json_flag(self):
        """agent 常统一传 --json；各子命令不得 unrecognized arguments。"""
        d = Path(tempfile.mkdtemp())
        try:
            for args in (
                ["init", "--delivery", str(d), "--chapters", "10", "--json"],
                ["set-phase", "--delivery", str(d), "--phase", "writing", "--json"],
                ["set-retrieve", "--delivery", str(d),
                 "--names", "妻子的第二个手机_副本", "--json"],
                ["claim-chapter", "--delivery", str(d), "--chapter", "1", "--json"],
                ["complete-chapter", "--delivery", str(d),
                 "--chapter", "1", "--chars", "900", "--json"],
                ["status", "--delivery", str(d), "--json"],
                ["final-state", "--delivery", str(d), "--json"],
            ):
                with self.subTest(cmd=args[0]):
                    r = subprocess.run(
                        [PY, CLI] + args,
                        capture_output=True, text=True, timeout=30,
                    )
                    self.assertEqual(
                        r.returncode, 0,
                        f"{args[0]} --json fail: {r.stderr + r.stdout}",
                    )
                    json.loads(r.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
