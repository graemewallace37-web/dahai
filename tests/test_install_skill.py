#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install_skill.py — Grok 主 · 六端安装目标与全量复制契约。"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import install_skill  # noqa: E402


class TestTargets(unittest.TestCase):
    def test_six_runtimes_present(self):
        for key in ("grok", "opencode", "claude", "qoderwork", "workbuddy", "codex"):
            self.assertIn(key, install_skill.TARGETS)
            self.assertEqual(install_skill.TARGETS[key].name, "super-fanqie-writer")

    def test_grok_is_primary_path(self):
        p = install_skill.TARGETS["grok"]
        self.assertIn(".grok", p.parts)
        self.assertEqual(install_skill.PRIMARY_RUNTIMES[0], "grok")

    def test_resolve_grok_default_aliases(self):
        for name in ("grok", "grok-build", "grokbuild"):
            paths = install_skill.resolve_targets(name)
            self.assertEqual(len(paths), 1)
            self.assertIn(".grok", paths[0].parts)

    def test_resolve_claude_alias(self):
        paths = install_skill.resolve_targets("claude-code")
        self.assertEqual(len(paths), 1)
        self.assertIn(".claude", paths[0].parts)

    def test_resolve_all_includes_six(self):
        paths = install_skill.resolve_targets("all")
        joined = " ".join(str(p) for p in paths)
        for marker in (
            ".grok",
            "opencode",
            ".claude",
            ".qoderwork",
            ".workbuddy",
            ".codex",
        ):
            self.assertIn(marker, joined, msg=f"all missing {marker}")

    def test_unknown_target_exits(self):
        with self.assertRaises(SystemExit):
            install_skill.resolve_targets("not-a-runtime")


class TestFrontmatter(unittest.TestCase):
    def test_skill_name_slug(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        m = re.search(r"^---\n(.*?)\n---", text, re.S)
        self.assertIsNotNone(m)
        fm = m.group(1)
        name_m = re.search(r"^name:\s*[\"']?([^\n\"']+)[\"']?", fm, re.M)
        self.assertIsNotNone(name_m)
        name = name_m.group(1).strip()
        self.assertEqual(name, "super-fanqie-writer")
        self.assertLessEqual(len(name), 64)
        self.assertRegex(name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

    def test_primary_grok_and_six_runtimes_in_skill(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("description_zh:", text)
        self.assertIn("v2.10", text)
        low = text.lower()
        for token in (
            "grok",
            "opencode",
            "claude",
            "qoderwork",
            "workbuddy",
            "codex",
        ):
            self.assertIn(token, low)

    def test_meta_primary_runtime(self):
        import json

        meta = json.loads((ROOT / "_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["primary_runtime"], "grok-build")
        self.assertEqual(meta["version"], "v2.10")
        for r in (
            "grok-build",
            "opencode",
            "claude-code",
            "qoderwork",
            "workbuddy",
            "codex",
        ):
            self.assertIn(r, meta["runtimes"])


class TestFullCopyNoDownsize(unittest.TestCase):
    def test_copy_skill_full_tree(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg.startswith("OK"), msg)
            self.assertTrue((dst / "SKILL.md").is_file())
            self.assertTrue((dst / "scripts" / "final_gate.py").is_file())
            self.assertTrue((dst / "scripts" / "chaiku_retrieve.py").is_file())
            self.assertTrue((dst / "scripts" / "market_recommend.py").is_file())
            self.assertTrue((dst / "scripts" / "version_check.py").is_file())
            self.assertTrue((dst / "scripts" / "install_verify.py").is_file())
            self.assertTrue((dst / "references" / "runtime-compat.md").is_file())
            self.assertTrue((dst / "references" / "chaiku").is_dir())
            self.assertFalse((dst / "tests").exists())
            self.assertFalse((dst / "TESTS.md").exists())
            entries = list((dst / "references" / "chaiku").iterdir())
            self.assertGreater(len(entries), 10)
            msg2 = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg2.startswith("SKIP"), msg2)
            msg3 = install_skill.copy_skill(dst, force=True)
            self.assertTrue(msg3.startswith("OK"), msg3)

    def test_copy_skill_include_tests_for_developer_mode(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-tests-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False, include_tests=True)
            self.assertTrue(msg.startswith("OK"), msg)
            self.assertTrue((dst / "tests").is_dir())
            self.assertTrue((dst / "TESTS.md").is_file())


if __name__ == "__main__":
    unittest.main()
