#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reversal_chain_check.py 回归。"""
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

import reversal_chain_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestReversalChainCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-reversal-chain-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = reversal_chain_check.check_delivery(d)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertTrue(result["metrics"]["late_reveal"], result)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_core_reversal_fails(self):
        setting = "# 设定\n## 基本信息\n- 标题：测\n"
        body = "###1.\n我把礼簿拍在桌上。\n###2.\n我签字离开。\n"
        result = reversal_chain_check.check_reversal_chain(setting, "", body, "")
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("核心反转" in a for a in result["actions"]))


if __name__ == "__main__":
    unittest.main()
