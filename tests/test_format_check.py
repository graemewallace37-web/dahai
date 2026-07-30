#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""format_check.py 回归。"""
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

import format_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestFormatCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-format-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = format_check.check_delivery(d)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertFalse(result["actions"], result)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_empty_line_fails(self):
        text = "###1.\n我把礼簿拍在桌上。\n\n她脸色白了。\n"
        result = format_check.analyze(text)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("空行" in a for a in result["actions"]))

    def test_markdown_leak_fails(self):
        text = "###1.\n**这里不是正文格式**\n我把聊天记录亮出来。\n"
        result = format_check.analyze(text)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("Markdown" in a for a in result["actions"]))


if __name__ == "__main__":
    unittest.main()
