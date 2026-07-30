#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""quality_contract.py 契约锁测试。"""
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

import final_gate  # noqa: E402
import quality_contract  # noqa: E402


class TestQualityContract(unittest.TestCase):
    def test_contract_matches_final_gate_and_delivery_files(self):
        result = quality_contract.check_contract(ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(tuple(result["strict_hard_keys"]), tuple(final_gate.ULTRA_QUALITY_KEYS))
        self.assertEqual(
            tuple(result["required_delivery_files"]),
            ("设定.md", "小节大纲.md", "正文.md", "标签.txt", "过程检查点.md"),
        )
        self.assertEqual(
            tuple(result["quality_report_files"]),
            ("质量终检报告.json", "质量终检报告.md"),
        )

    def test_cli_json_strict_passes(self):
        out = subprocess.run(
            [sys.executable, str(SCRIPTS / "quality_contract.py"), "--root", str(ROOT), "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS")
        self.assertTrue(data["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
