#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install_verify.py 安装后验收测试。"""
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

import install_skill  # noqa: E402
import install_verify  # noqa: E402


class TestInstallVerify(unittest.TestCase):
    def test_dev_source_passes_with_allow_tests(self):
        result = install_verify.verify_install(ROOT, allow_tests=True, target="dev")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["verdict"], "PASS")

    def test_new_guard_scripts_are_key_files_and_smoke(self):
        self.assertIn("references/audit_profiles.json", install_verify.KEY_FILES)
        for rel in (
            "scripts/benchmark_discover.py",
            "scripts/profile_resolver.py",
            "scripts/prose_rhythm_check.py",
            "scripts/compression_check.py",
            "scripts/format_check.py",
            "scripts/dialogue_check.py",
            "scripts/beat_density_check.py",
            "scripts/chaiku_contract_check.py",
            "scripts/plot_node_check.py",
            "scripts/reversal_chain_check.py",
            "scripts/villain_karma_check.py",
            "scripts/style_anchor_check.py",
            "scripts/expectation_check.py",
            "scripts/platform_fit_check.py",
            "scripts/intro_blurb_check.py",
            "scripts/reversal_integrity_check.py",
            "scripts/quality_contract.py",
            "scripts/name_style_check.py",
            "scripts/run_all_checks.py",
        ):
            self.assertIn(rel, install_verify.KEY_FILES)
            self.assertIn(rel, install_verify.SMOKE_SCRIPTS)

    def test_copy_skill_passes_without_tests(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-verify-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg.startswith("OK"), msg)
            result = install_verify.verify_install(dst, allow_tests=False, target="test")
            self.assertTrue(result["ok"], result)
            self.assertFalse((dst / "tests").exists())
            self.assertFalse((dst / "TESTS.md").exists())
            # smoke 后不应残留运行时缓存
            self.assertFalse(any(p.name == "__pycache__" for p in dst.rglob("__pycache__")))

    def test_scrub_runtime_artifacts_removes_pycache(self):
        with tempfile.TemporaryDirectory(prefix="sfw-scrub-") as td:
            root = Path(td)
            cache = root / "scripts" / "__pycache__"
            cache.mkdir(parents=True)
            (cache / "foo.cpython-312.pyc").write_bytes(b"x")
            (root / ".DS_Store").write_bytes(b"y")
            n = install_verify.scrub_runtime_artifacts(root)
            self.assertGreaterEqual(n, 1)
            self.assertFalse(cache.exists())
            self.assertFalse((root / ".DS_Store").exists())

    def test_missing_chaiku_fails(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-missing-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg.startswith("OK"), msg)
            shutil.rmtree(dst / "references" / "chaiku")
            result = install_verify.verify_install(dst, allow_tests=False, target="test")
            self.assertFalse(result["ok"], result)
            self.assertTrue(any("chaiku" in a for a in result["actions"]))

    def test_missing_key_script_fails(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-script-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg.startswith("OK"), msg)
            (dst / "scripts" / "final_gate.py").unlink()
            result = install_verify.verify_install(dst, allow_tests=False, target="test")
            self.assertFalse(result["ok"], result)
            self.assertTrue(any("final_gate.py" in a for a in result["actions"]))

    def test_missing_audit_profiles_fails(self):
        with tempfile.TemporaryDirectory(prefix="sfw-install-profile-") as td:
            dst = Path(td) / "super-fanqie-writer"
            msg = install_skill.copy_skill(dst, force=False)
            self.assertTrue(msg.startswith("OK"), msg)
            (dst / "references" / "audit_profiles.json").unlink()
            result = install_verify.verify_install(dst, allow_tests=False, target="test")
            self.assertFalse(result["ok"], result)
            self.assertTrue(any("audit_profiles.json" in a for a in result["actions"]))

    def test_cli_json_strict_allow_tests(self):
        out = subprocess.run(
            [sys.executable, str(SCRIPTS / "install_verify.py"), "--skill-root", str(ROOT), "--allow-tests", "--json", "--strict"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
