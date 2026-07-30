#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dialogue_check.py 回归。"""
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

import dialogue_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestDialogueCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-dialogue-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = dialogue_check.check_delivery(d)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertFalse(result["metrics"]["zero_dialogue_sections"], result)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_no_dialogue_section_fails(self):
        paragraph = "我站在客厅里，把礼簿和转账截图放到桌上，所有人都沉默。" * 45
        result = dialogue_check.analyze("###1.\n" + paragraph + "\n")
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("缺少对白" in a for a in result["actions"]))

    def test_broken_quote_fails(self):
        text = "###1.\n「你还装什么？\n我把聊天记录拍在桌上。\n"
        result = dialogue_check.analyze(text)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("引号" in a for a in result["actions"]))


if __name__ == "__main__":
    unittest.main()
