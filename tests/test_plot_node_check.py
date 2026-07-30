#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plot_node_check.py 回归。"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import plot_node_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestPlotNodeCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-plot-node-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = plot_node_check.check_delivery(d)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertEqual(result["metrics"]["outline_sections"], result["metrics"]["body_sections"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_outline_field_fails(self):
        d = self._golden()
        try:
            outline = (d / "小节大纲.md").read_text(encoding="utf-8")
            outline = outline.replace("情绪：震惊与羞辱。", "")
            (d / "小节大纲.md").write_text(outline, encoding="utf-8")
            result = plot_node_check.check_delivery(d)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertTrue(any("缺少机器可读字段" in a for a in result["actions"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
