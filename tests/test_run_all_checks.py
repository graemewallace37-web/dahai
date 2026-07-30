#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_all_checks.py 回归。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import run_all_checks  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "run_all_checks.py"


class TestRunAllChecks(unittest.TestCase):
    def test_py_compile_step_passes(self):
        result = run_all_checks._run_step(
            "py_compile_run_all_checks",
            [PY, "-m", "py_compile", "scripts/run_all_checks.py"],
            ROOT,
        )
        self.assertEqual(result["status"], "PASS", result)

    def test_failed_json_step_collects_actions(self):
        with tempfile.TemporaryDirectory(prefix="sfw-run-all-") as td:
            script = Path(td) / "fail_json.py"
            script.write_text(
                "import json, sys\nprint(json.dumps({'ok': False, 'actions': ['坏了']}, ensure_ascii=False))\nsys.exit(1)\n",
                encoding="utf-8",
            )
            result = run_all_checks._run_step("fail_json", [PY, str(script)], ROOT, parse_json=True)
        self.assertEqual(result["status"], "FAIL", result)
        self.assertIn("坏了", result["actions"])

    def test_delivery_path_tracks_final_gate_output(self):
        with tempfile.TemporaryDirectory(prefix="sfw-run-all-delivery-") as td:
            input_delivery = Path(td) / "交付"
            final_delivery = Path(td) / "小说名"
            input_delivery.mkdir()

            def fake_step(name, cmd, cwd, timeout=120, parse_json=False):
                data = {"delivery": str(final_delivery), "overall": "PASS", "deliverable": True} if name == "final_gate" else {"ok": True}
                return {
                    "name": name,
                    "status": "PASS",
                    "command": cmd,
                    "returncode": 0,
                    "detail": "PASS",
                    "actions": [],
                    "json": data,
                    "stdout_tail": "",
                    "stderr_tail": "",
                }

            with mock.patch.object(run_all_checks, "_run_step", side_effect=fake_step):
                result = run_all_checks.run_all_checks(
                    root=ROOT,
                    delivery=input_delivery,
                    strict=True,
                    skip_tests=True,
                    skip_install=True,
                )
            self.assertEqual(result["input_delivery"], str(input_delivery.resolve()))
            self.assertEqual(result["delivery"], str(final_delivery))
            self.assertEqual(result["final_delivery"], str(final_delivery))

    def test_failed_final_gate_does_not_claim_final_delivery(self):
        with tempfile.TemporaryDirectory(prefix="sfw-run-all-delivery-fail-") as td:
            input_delivery = Path(td) / "交付"
            input_delivery.mkdir()

            def fake_step(name, cmd, cwd, timeout=120, parse_json=False):
                if name == "final_gate":
                    data = {"delivery": str(input_delivery), "overall": "FAIL", "deliverable": False}
                    return {
                        "name": name,
                        "status": "FAIL",
                        "command": cmd,
                        "returncode": 1,
                        "detail": "FAIL",
                        "actions": ["不可交付"],
                        "json": data,
                        "stdout_tail": "",
                        "stderr_tail": "",
                    }
                return {
                    "name": name,
                    "status": "PASS",
                    "command": cmd,
                    "returncode": 0,
                    "detail": "PASS",
                    "actions": [],
                    "json": {"ok": True},
                    "stdout_tail": "",
                    "stderr_tail": "",
                }

            with mock.patch.object(run_all_checks, "_run_step", side_effect=fake_step):
                result = run_all_checks.run_all_checks(
                    root=ROOT,
                    delivery=input_delivery,
                    strict=True,
                    skip_tests=True,
                    skip_install=True,
                )
            self.assertEqual(result["verdict"], "FAIL")
            self.assertEqual(result["input_delivery"], str(input_delivery.resolve()))
            self.assertEqual(result["delivery"], str(input_delivery.resolve()))
            self.assertIsNone(result["final_delivery"])

    def test_cli_json_skip_heavy_checks(self):
        out = subprocess.run(
            [PY, str(SCRIPT), "--root", str(ROOT), "--skip-tests", "--skip-install", "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=240,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS", data.get("actions"))
        names = {c["name"] for c in data["checks"]}
        self.assertIn("py_compile", names)
        self.assertIn("quality_contract", names)
        self.assertIn("health_check", names)
        self.assertIn("version_check", names)
        self.assertNotIn("unittest", names)
        self.assertNotIn("install_verify", names)


if __name__ == "__main__":
    unittest.main()
