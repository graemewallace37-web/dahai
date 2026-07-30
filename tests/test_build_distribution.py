#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_distribution.py 测试 —— 白名单 / manifest / ZIP / SHA-256 / 可复现 / 覆盖。

测试覆盖：
1. 白名单不包含 build_distribution.py 自身
2. 白名单不包含 .DS_Store / __pycache__
3. 生成的 manifest version 是 2.10
4. 生成的 manifest files 数量与白名单一致
5. ZIP 顶层是 super-fanqie-writer/
6. SHA-256 文件存在且格式正确
7. 双次构建哈希一致
8. --force 覆盖 / 不带 --force 拒绝覆盖
9. 自用多端完整性验收包含 Grok 主 README + 六端说明文档
10. 自用多端完整性验收包包含 health_check/install_verify/version_check 与新增质量脚本，并纳入 CLI smoke
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import build_distribution


class TestWhitelist(unittest.TestCase):
    """白名单正确性测试。"""

    def test_excludes_build_distribution_itself(self):
        """白名单不包含 scripts/build_distribution.py 自身。"""
        entries = build_distribution.build_whitelist()
        sources = [s for s, _ in entries]
        self.assertNotIn('scripts/build_distribution.py', sources)

    def test_excludes_ds_store_and_pycache(self):
        """白名单不包含 .DS_Store / __pycache__ 相关文件。"""
        entries = build_distribution.build_whitelist()
        sources = [s for s, _ in entries]
        for src in sources:
            self.assertNotIn('.DS_Store', src)
            self.assertNotIn('__pycache__', src)
            self.assertFalse(src.endswith('.pyc'))


class TestManifest(unittest.TestCase):
    """manifest 生成正确性测试。"""

    def test_version_is_2_10(self):
        """生成的 manifest version 是 2.10；runtime 为 grok-build。"""
        manifest = build_distribution.generate_manifest()
        self.assertEqual(manifest['version'], '2.10')
        self.assertEqual(manifest.get('runtime'), 'grok-build')
        self.assertIn('GrokBuild', build_distribution.OUTPUT_BASENAME)

    def test_whitelist_includes_multi_runtime_docs(self):
        """自用多端完整性验收包白名单含 Grok 主 README + 六端说明（全量兼容、不减配）。"""
        entries = build_distribution.build_whitelist()
        targets = {t for _, t in entries}
        # 默认 README 来自 README.grok.md
        self.assertIn('README.md', targets)
        self.assertIn('permissions-example.json', targets)
        for name in (
            'README.opencode.md',
            'README.claude.md',
            'README.codex.md',
            'README.qoderwork.md',
            'README.workbuddy.md',
            'permissions-example.qoderwork.json',
            'permissions-example.workbuddy.json',
        ):
            self.assertIn(name, targets, msg=name)
        self.assertIn('references/audit_profiles.json', targets)
        for script in build_distribution.SMOKE_SCRIPTS:
            self.assertIn(script, targets, msg=script)
        for script in (
            'scripts/benchmark_discover.py',
            'scripts/profile_resolver.py',
            'scripts/prose_rhythm_check.py',
            'scripts/compression_check.py',
            'scripts/format_check.py',
            'scripts/dialogue_check.py',
            'scripts/beat_density_check.py',
            'scripts/chaiku_contract_check.py',
            'scripts/plot_node_check.py',
            'scripts/reversal_chain_check.py',
            'scripts/villain_karma_check.py',
            'scripts/style_anchor_check.py',
            'scripts/expectation_check.py',
            'scripts/platform_fit_check.py',
            'scripts/intro_blurb_check.py',
            'scripts/paywall_check.py',
            'scripts/evidence_ladder_check.py',
            'scripts/reversal_integrity_check.py',
            'scripts/emotion_curve_check.py',
            'scripts/platform_score.py',
            'scripts/repair_plan.py',
            'scripts/quality_contract.py',
            'scripts/name_style_check.py',
            'scripts/version_check.py',
            'scripts/install_verify.py',
            'scripts/run_all_checks.py',
        ):
            self.assertIn(script, targets, msg=script)
        # 源映射正确
        sources = {s for s, _ in entries}
        self.assertIn('distribution/README.grok.md', sources)
        self.assertIn('distribution/permissions-example.grok.json', sources)
        self.assertIn('distribution/README.opencode.md', sources)
        self.assertIn('distribution/README.claude.md', sources)
        self.assertIn('distribution/README.codex.md', sources)

    def test_manifest_path_is_package_manifest(self):
        """正式 manifest 为 package-manifest.json，非历史 workbuddy-manifest。"""
        self.assertTrue(
            str(build_distribution.MANIFEST_PATH).endswith(
                'package-manifest.json'
            )
        )
        self.assertEqual(
            build_distribution.MANIFEST_PATH.name, 'package-manifest.json'
        )
        path = build_distribution.write_manifest()
        self.assertEqual(path.name, 'package-manifest.json')
        self.assertTrue(path.is_file())
        # 写入后不应再保留已废弃文件名（防双源漂移）
        legacy = build_distribution.LEGACY_MANIFEST_PATH
        self.assertFalse(
            legacy.is_file(),
            msg='legacy workbuddy-manifest.json should be removed',
        )

    def test_excludes_tests_dir(self):
        """自用多端完整性验收包白名单不包含 tests/。"""
        entries = build_distribution.build_whitelist()
        for src, _ in entries:
            self.assertFalse(src.startswith('tests/'), src)
            self.assertNotEqual(src, 'TESTS.md')

    def test_files_count_matches_whitelist(self):
        """生成的 manifest files 数量与白名单一致。"""
        entries = build_distribution.build_whitelist()
        manifest = build_distribution.generate_manifest()
        self.assertEqual(len(manifest['files']), len(entries))
        # 逐条核对 source/target
        for (source, target), entry in zip(entries, manifest['files']):
            self.assertEqual(entry['source'], source)
            self.assertEqual(entry['target'], target)

    def test_checked_in_manifest_matches_generated(self):
        """checked-in package-manifest.json 与生成结果一致。"""
        with open(build_distribution.MANIFEST_PATH, encoding='utf-8') as f:
            checked = json.load(f)
        self.assertEqual(checked, build_distribution.generate_manifest())

    def test_manifest_paths_are_safe_relative_files(self):
        """manifest source/target 不得绝对路径、上跳或杂质。"""
        manifest = build_distribution.generate_manifest()
        seen = set()
        for item in manifest['files']:
            for key in ('source', 'target'):
                value = item[key]
                self.assertFalse(os.path.isabs(value), value)
                self.assertNotIn('..', value.split('/'), value)
                self.assertNotIn('.DS_Store', value)
                self.assertNotIn('__pycache__', value)
            self.assertNotIn(item['target'], seen)
            seen.add(item['target'])


class TestBuild(unittest.TestCase):
    """构建流程测试（subprocess 调用）。"""

    @classmethod
    def setUpClass(cls):
        """跑一次完整构建，后续测试复用产物。"""
        cls.out_dir = tempfile.mkdtemp(prefix='novel-writer-dist-test-')
        result = subprocess.run(
            [sys.executable,
             os.path.join(SCRIPTS, 'build_distribution.py'),
             '--out', cls.out_dir, '--json'],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=ROOT,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"构建失败（setUpClass）：\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )
        cls.build_result = json.loads(result.stdout)
        cls.zip_name = f"{build_distribution.OUTPUT_BASENAME}.zip"
        cls.sha_name = f"{cls.zip_name}.sha256"
        cls.zip_path = os.path.join(cls.out_dir, cls.zip_name)
        cls.sha_path = os.path.join(cls.out_dir, cls.sha_name)

    @classmethod
    def tearDownClass(cls):
        """清理临时目录。"""
        shutil.rmtree(cls.out_dir, ignore_errors=True)

    def test_zip_top_level(self):
        """ZIP 顶层是 super-fanqie-writer/。"""
        self.assertTrue(os.path.exists(self.zip_path))
        with zipfile.ZipFile(self.zip_path, 'r') as zf:
            names = zf.namelist()
        # 所有条目都在 PACKAGE_NAME/ 下
        top_dirs = set(
            n.split('/')[0] for n in names if n and '/' in n
        )
        self.assertEqual(top_dirs, {build_distribution.PACKAGE_NAME})

    def test_sha256_file_exists_and_valid(self):
        """SHA-256 文件存在且格式正确。"""
        self.assertTrue(os.path.exists(self.sha_path))
        with open(self.sha_path, encoding='utf-8') as f:
            content = f.read().strip()
        # 格式：<64位hex哈希>  <文件名>
        parts = content.split()
        self.assertEqual(len(parts), 2)
        self.assertEqual(len(parts[0]), 64)  # SHA-256 hex 长度
        self.assertEqual(parts[1], self.zip_name)
        # 哈希值与 build_result 一致
        self.assertEqual(parts[0], self.build_result['sha256'])

    def test_reproducible_build(self):
        """双次构建哈希一致（build_result.reproducible_build=True）。"""
        self.assertTrue(self.build_result.get('reproducible_build', False))

    def test_force_overwrites_and_refuse_without_force(self):
        """--force 覆盖 / 不带 --force 拒绝覆盖。"""
        # ZIP 已存在（setUpClass 创建），不带 --force 应失败
        result = subprocess.run(
            [sys.executable,
             os.path.join(SCRIPTS, 'build_distribution.py'),
             '--out', self.out_dir, '--json'],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=ROOT,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('拒绝覆盖', result.stderr)

        # 带 --force 应成功
        result = subprocess.run(
            [sys.executable,
             os.path.join(SCRIPTS, 'build_distribution.py'),
             '--out', self.out_dir, '--force', '--json'],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0)
        force_result = json.loads(result.stdout)
        self.assertTrue(force_result['ok'])


if __name__ == '__main__':
    unittest.main()
