#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""beat_density_check.py 回归。"""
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

import beat_density_check  # noqa: E402
from test_final_gate import _write_golden  # noqa: E402
from test_process_guard import _real_chaiku_and_excerpt  # noqa: E402


class TestBeatDensityCheck(unittest.TestCase):
    def _golden(self) -> Path:
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp(prefix="sfw-beat-"))
        _write_golden(d, name, ex)
        return d

    def test_golden_passes(self):
        d = self._golden()
        try:
            result = beat_density_check.check_delivery(d)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertGreaterEqual(result["metrics"]["avg_beat_score"], 3, result)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_low_density_fails(self):
        weak = "我坐在屋里想了很久，窗外很安静，时间慢慢过去，谁也没有说话。" * 60
        text = "###1.\n" + weak + "\n###2.\n" + weak + "\n"
        result = beat_density_check.analyze(text)
        self.assertEqual(result["verdict"], "FAIL", result)
        self.assertTrue(any("beat" in a or "前 800 字" in a for a in result["actions"]))


if __name__ == "__main__":
    unittest.main()
