#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""version_check.py 回归测试。"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import version_check  # noqa: E402


class TestVersionCheck(unittest.TestCase):
    def test_current_tree_passes(self):
        result = version_check.check_version(ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["version"], json.loads((ROOT / "_meta.json").read_text(encoding="utf-8"))["version"])

    def test_detects_manifest_mismatch(self):
        with tempfile.TemporaryDirectory(prefix="sfw-version-") as td:
            dst = Path(td) / "super-fanqie-writer"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc", ".DS_Store"))
            manifest = dst / "distribution" / "package-manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["version"] = "0.0"
            manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            result = version_check.check_version(dst)
            self.assertFalse(result["ok"], result)
            self.assertTrue(any("manifest version" in a for a in result["actions"]))

    def test_detects_stale_current_version_phrase(self):
        with tempfile.TemporaryDirectory(prefix="sfw-version-stale-") as td:
            dst = Path(td) / "super-fanqie-writer"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc", ".DS_Store"))
            ref = dst / "references" / "chaiku_meta_schema.md"
            ref.write_text(ref.read_text(encoding="utf-8") + "\n当前 skill 版本号 v0.1\n", encoding="utf-8")
            result = version_check.check_version(dst)
            self.assertFalse(result["ok"], result)
            self.assertTrue(any("过期当前版本" in a for a in result["actions"]))

    def test_cli_json_strict(self):
        out = subprocess.run(
            [sys.executable, str(SCRIPTS / "version_check.py"), "--root", str(ROOT), "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
