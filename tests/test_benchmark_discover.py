#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""benchmark_discover.py 主动对标发现测试。"""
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

import benchmark_discover  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "benchmark_discover.py"


class TestBenchmarkDiscover(unittest.TestCase):
    def test_discover_returns_primary_and_roles(self):
        result = benchmark_discover.discover(ROOT, ["婚恋", "证据"], top=5)
        self.assertEqual(result["verdict"], "PASS", result)
        self.assertTrue(result["selected_names"])
        self.assertEqual(result["primary_benchmark"]["name"], result["selected_names"][0])
        self.assertTrue(result["benchmark_roles"])
        self.assertIn("retrieve_result", result)
        self.assertIn("A 主对标", result["benchmark_roles"][0]["role"])

    def test_cli_json(self):
        out = subprocess.run(
            [PY, str(SCRIPT), "--skill-root", str(ROOT), "--tags", "婚恋,证据", "--top", "5", "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS")
        self.assertTrue(data["selected_names"])


if __name__ == "__main__":
    unittest.main()
