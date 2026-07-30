#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""name_style_check.py 命名与自用口径护栏测试。"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import name_style_check  # noqa: E402


class TestNameStyleCheck(unittest.TestCase):
    def test_name_style_passes_project_root(self):
        result = name_style_check.check_names(ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["verdict"], "PASS")

    def test_cli_json_strict_passes(self):
        out = subprocess.run(
            [sys.executable, str(SCRIPTS / "name_style_check.py"), "--root", str(ROOT), "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS")
        self.assertTrue(data["ok"])

    def test_self_use_language_has_required_hints(self):
        blob = "\n".join(
            (ROOT / rel).read_text(encoding="utf-8")
            for rel in ("README.md", "SKILL.md", "TESTS.md")
        )
        for hint in name_style_check.SELF_USE_HINTS:
            self.assertIn(hint, blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
