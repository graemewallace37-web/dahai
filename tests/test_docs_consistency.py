#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文档/manifest/交付标准一致性回归。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"


class TestDocsConsistency(unittest.TestCase):
    def test_no_legacy_four_piece_delivery_phrase(self):
        suffixes = {".md", ".txt", ".py", ".json"}
        forbidden = ("4" + " 件套", "4" + "件套")
        offenders = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in suffixes:
                continue
            if any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if any(phrase in text for phrase in forbidden):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])

    def test_skill_markdown_separator_clean(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("新开对话。---", text)
        self.assertIn("禁止原样执行尖括号占位符", text)

    def test_readme_authoritative_paths_exist(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        import re

        m = re.search(r"权威文件：([^。]+)。", text)
        self.assertIsNotNone(m)
        refs = re.findall(r"`([^`]+)`", m.group(1))
        self.assertGreaterEqual(len(refs), 5)
        missing = [ref for ref in refs if not (ROOT / ref).is_file()]
        self.assertEqual(missing, [])

    def test_delivery_template_matches_required_files(self):
        sys.path.insert(0, str(SCRIPTS))
        import delivery_check  # noqa: E402

        expected = ["设定.md", "小节大纲.md", "正文.md", "标签.txt", "过程检查点.md"]
        self.assertEqual(delivery_check.REQUIRED_FILES, expected)
        actual = sorted(p.name for p in (ROOT / "assets" / "delivery_template").iterdir() if p.is_file())
        self.assertEqual(actual, sorted(expected))

    def test_delivery_template_contains_story_contract(self):
        setting = (ROOT / "assets" / "delivery_template" / "设定.md").read_text(encoding="utf-8")
        outline = (ROOT / "assets" / "delivery_template" / "小节大纲.md").read_text(encoding="utf-8")
        checkpoint = (ROOT / "assets" / "delivery_template" / "过程检查点.md").read_text(encoding="utf-8")
        self.assertIn("## 核心反转", setting)
        self.assertIn("## 关键物件", setting)
        self.assertIn("目标平台", setting)
        self.assertIn("付费点建议", outline)
        self.assertIn("分节连续性记录", checkpoint)
        self.assertIn("伏笔追踪表", checkpoint)
        for marker in ("功能：", "内容：", "情绪：", "钩子："):
            self.assertIn(marker, outline)

    def test_final_gate_strict_keys_match_quality_chain(self):
        sys.path.insert(0, str(SCRIPTS))
        import final_gate  # noqa: E402

        import quality_contract  # noqa: E402

        expected = quality_contract.STRICT_HARD_KEYS
        self.assertEqual(tuple(final_gate.ULTRA_QUALITY_KEYS), expected)

    def test_readme_lists_all_strict_quality_keys(self):
        sys.path.insert(0, str(SCRIPTS))
        import quality_contract  # noqa: E402

        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for key in quality_contract.STRICT_HARD_KEYS:
            self.assertIn(key, text)

    def test_docs_list_all_strict_quality_keys(self):
        sys.path.insert(0, str(SCRIPTS))
        import quality_contract  # noqa: E402

        docs = [
            (ROOT / "README.md").read_text(encoding="utf-8"),
            (ROOT / "SKILL.md").read_text(encoding="utf-8"),
            (ROOT / "TESTS.md").read_text(encoding="utf-8"),
        ]
        for key in quality_contract.STRICT_HARD_KEYS:
            for text in docs:
                self.assertIn(key, text)

    def test_docs_use_self_use_packaging_language(self):
        blob = "\n".join(
            (ROOT / rel).read_text(encoding="utf-8")
            for rel in ("README.md", "SKILL.md", "TESTS.md")
        )
        for phrase in ("本地安装验收", "自用多端同步", "完整性防漂移"):
            self.assertIn(phrase, blob)

    def test_default_positioning_is_all_purpose(self):
        docs = {
            rel: (ROOT / rel).read_text(encoding="utf-8")
            for rel in (
                "README.md",
                "SKILL.md",
                "_meta.json",
                "distribution/README.grok.md",
                "distribution/README.workbuddy.md",
                "distribution/AGENTS.snippet.md",
            )
        }
        blob = "\n".join(docs.values())
        self.assertIn("全能短篇", blob)
        self.assertIn("generic_short", blob)
        self.assertIn("social_evidence_miniapp", blob)
        forbidden = (
            "点众 / 番茄风格世情",
            "点众 / 番茄世情",
            "世情短篇 skill",
            "世情短篇写作引擎",
        )
        for phrase in forbidden:
            offenders = [rel for rel, text in docs.items() if phrase in text]
            self.assertEqual(offenders, [], phrase)

    def test_default_templates_do_not_force_social_evidence(self):
        templates = {
            rel: (ROOT / rel).read_text(encoding="utf-8")
            for rel in (
                "assets/delivery_template/设定.md",
                "assets/delivery_template/小节大纲.md",
                "assets/delivery_template/正文.md",
                "assets/delivery_template/过程检查点.md",
                "assets/delivery_template/标签.txt",
                "assets/outline_template.md",
                "assets/character_template.md",
            )
        }
        forbidden = (
            "婚姻背叛 / 证据流反杀 / 世情打脸",
            "目标平台：小程序短篇",
            "每章 ≥3 句对白、断钩、证据媒介",
            "前 100 字冲突+证据物件",
        )
        for phrase in forbidden:
            offenders = [rel for rel, text in templates.items() if phrase in text]
            self.assertEqual(offenders, [], phrase)
        setting = templates["assets/delivery_template/设定.md"]
        self.assertIn("类型：<当次题材/频向", setting)
        self.assertIn("审核画像：auto", setting)
        self.assertIn("证据、线索、能力、规则、禁忌、信物", setting)

    def test_writing_requirements_do_not_promote_history_sample_to_global_default(self):
        text = (ROOT / "references" / "writing_requirements.md").read_text(encoding="utf-8")
        sample = (ROOT / "references" / "写作要求参考样本.md").read_text(encoding="utf-8")
        forbidden = (
            "权威模版",
            "冲突时以**模版条款**为准",
            "默认六件套全开",
            "写任何一篇前必读本文件 + 模版全文",
        )
        for phrase in forbidden:
            self.assertNotIn(phrase, text)
        self.assertIn("当前权威", text)
        self.assertIn("audit_profiles.json", text)
        self.assertIn("不是全局默认", text)
        self.assertIn("历史题材配方样本", sample)
        self.assertIn("不是全能短篇的全局默认规则", sample)

    def test_docs_command_examples_use_current_tags(self):
        docs = {
            rel: (ROOT / rel).read_text(encoding="utf-8")
            for rel in (
                "distribution/README.grok.md",
                "distribution/README.workbuddy.md",
                "distribution/README.opencode.md",
                "distribution/README.codex.md",
                "distribution/README.claude.md",
                "distribution/README.qoderwork.md",
                "distribution/AGENTS.snippet.md",
                "references/runtime-compat.md",
                "references/chaiku_retrieval.md",
            )
        }
        for rel, text in docs.items():
            self.assertIsNone(re.search(r"--tags\s+婚恋(?:,证据)?", text), rel)

    def test_distribution_docs_explain_named_delivery_directory(self):
        docs = {
            rel: (ROOT / rel).read_text(encoding="utf-8")
            for rel in (
                "distribution/README.grok.md",
                "distribution/README.workbuddy.md",
                "distribution/README.opencode.md",
                "distribution/README.codex.md",
                "distribution/README.claude.md",
                "distribution/README.qoderwork.md",
                "distribution/AGENTS.snippet.md",
            )
        }
        for rel, text in docs.items():
            self.assertIn("书名目录", text, rel)
            self.assertIn("final_gate --strict", text, rel)
            self.assertIn("JSON", text, rel)
            self.assertIn("delivery", text, rel)
            self.assertRegex(text, r"不覆盖、不合并、不(?:自动)?加序号", rel)

    def test_current_changelog_mentions_all_purpose_profile(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        marker = "### v2.10 热修（2026-07-27）— 全能短篇定位与题材自适应审核"
        self.assertIn(marker, text)
        current = text.split("### v2.10 热修（2026-07-26）", 1)[0]
        for phrase in ("全能短篇", "题材自适应审核", "generic_short", "social_evidence_miniapp"):
            self.assertIn(phrase, current)

    def test_health_check_strict_passes(self):
        # 套件前序用例可能产生 __pycache__；验收前 scrub，避免 clean_tree 误杀
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        import install_verify  # noqa: E402

        install_verify.scrub_runtime_artifacts(ROOT)
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        out = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "health_check.py"), "--strict", "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads(out.stdout)
        self.assertTrue(data["ok"], data)


if __name__ == "__main__":
    unittest.main()
