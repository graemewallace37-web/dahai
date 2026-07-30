#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""profile_resolver.py 回归测试。"""
from __future__ import annotations

import json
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

import profile_resolver  # noqa: E402


class TestProfileResolver(unittest.TestCase):
    def test_load_profiles_has_default_and_social(self):
        data = profile_resolver.load_profiles(ROOT)
        self.assertEqual(data["default_profile"], "generic_short")
        self.assertIn("generic_short", data["profiles"])
        self.assertIn("social_evidence_miniapp", data["profiles"])
        self.assertIn("process_guard", data["known_checks"])

    def test_blank_defaults_to_generic_short(self):
        ctx = profile_resolver.resolve_audit_context(skill_root=ROOT)
        self.assertEqual(ctx["profile_id"], "generic_short")
        self.assertEqual(ctx["genre_id"], "generic_short")
        self.assertEqual(ctx["platform_id"], "generic")
        self.assertLess(ctx["confidence"], 0.5)

    def test_explicit_profile_wins(self):
        ctx = profile_resolver.resolve_audit_context(
            skill_root=ROOT,
            audit_profile="generic_short",
            genre="婚恋背叛",
            platform="小程序短篇",
        )
        self.assertEqual(ctx["profile_id"], "generic_short")
        self.assertEqual(ctx["source"], "explicit_profile")
        self.assertEqual(ctx["confidence"], 1.0)

    def test_marriage_miniapp_detects_social_evidence(self):
        ctx = profile_resolver.resolve_audit_context(
            skill_root=ROOT,
            genre="婚恋背叛 证据流 清算",
            platform="小程序短篇",
        )
        self.assertEqual(ctx["profile_id"], "social_evidence_miniapp")
        self.assertEqual(ctx["genre_id"], "social_evidence")
        self.assertEqual(ctx["platform_id"], "miniapp")

    def test_generic_does_not_hard_social_specific_checks(self):
        ctx = profile_resolver.resolve_audit_context(skill_root=ROOT, audit_profile="generic_short")
        for key in ("paywall_check", "evidence_ladder_check", "reversal_integrity_check", "emotion_curve_check"):
            self.assertNotEqual(ctx["hardness"][key], "hard", key)
            self.assertIn(key, ctx["advisory_keys"])

    def test_social_profile_keeps_old_hard_chain(self):
        ctx = profile_resolver.resolve_audit_context(skill_root=ROOT, audit_profile="social_evidence_miniapp")
        for key in (
            "opening_check",
            "paywall_check",
            "evidence_ladder_check",
            "reversal_integrity_check",
            "emotion_curve_check",
            "platform_score",
        ):
            self.assertEqual(ctx["hardness"][key], "hard", key)

    def test_non_social_tags_do_not_fall_back_to_social(self):
        ctx = profile_resolver.resolve_audit_context(
            skill_root=ROOT,
            tags=["民俗", "怪谈", "禁忌"],
            platform="generic",
        )
        self.assertEqual(ctx["profile_id"], "suspense_folk")
        self.assertNotEqual(ctx["profile_id"], "social_evidence_miniapp")

    def test_zhihu_marriage_relation_does_not_force_social_gate(self):
        ctx = profile_resolver.resolve_audit_context(
            skill_root=ROOT,
            setting_text="""# 设定
## 基本信息
- 类型：婚恋
- 目标平台：知乎
""",
        )
        self.assertEqual(ctx["platform_id"], "zhihu")
        self.assertEqual(ctx["profile_id"], "generic_short")
        self.assertNotEqual(ctx["hardness"]["emotion_curve_check"], "hard")

    def test_explicit_social_evidence_genre_keeps_social_gate_on_non_miniapp(self):
        ctx = profile_resolver.resolve_audit_context(
            skill_root=ROOT,
            genre="世情证据流 清算",
            platform="知乎",
        )
        self.assertEqual(ctx["profile_id"], "social_evidence_miniapp")
        self.assertEqual(ctx["source"], "explicit_genre")

    def test_delivery_fields_are_read(self):
        d = Path(tempfile.mkdtemp(prefix="sfw-profile-"))
        try:
            (d / "设定.md").write_text("""# 设定
## 基本信息
- 类型：双男主关系流
- 目标平台：知乎
- 审核画像：auto
""", encoding="utf-8")
            (d / "标签.txt").write_text("1. **双男主**（关系）\n2. **纯爱**（关系）\n", encoding="utf-8")
            ctx = profile_resolver.resolve_audit_context(delivery=d, skill_root=ROOT)
            self.assertEqual(ctx["profile_id"], "danmei_relation")
            self.assertEqual(ctx["platform_id"], "zhihu")
            self.assertIn("双男主", ctx["tags"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_local_source_payload_is_not_interpreted_as_profile(self):
        d = Path(tempfile.mkdtemp(prefix="sfw-profile-local-"))
        name = "本地_民俗怪谈_a1b2c3_副本"
        try:
            payload = {
                "source_mode": "local",
                "selected_names": [name],
                "selected": [{"name": name, "source_type": "local", "abs_path": "/tmp/local.md"}],
            }
            (d / "设定.md").write_text(f"""# 设定
## 基本信息
- 类型：民俗怪谈
- 目标平台：generic
- 审核画像：auto
## 资料库引用
### A 主对标
1. `local://{name}/` — 本地路径：`/tmp/local.md` — 用处：禁忌规则
""", encoding="utf-8")
            (d / "过程检查点.md").write_text("```json\n" + json.dumps(payload, ensure_ascii=False) + "\n```\n", encoding="utf-8")
            ctx = profile_resolver.resolve_audit_context(delivery=d, skill_root=ROOT)
            self.assertEqual(ctx["profile_id"], "suspense_folk")
            self.assertIn("process_guard", ctx["hard_keys"])
            self.assertNotIn("paywall_check", ctx["hard_keys"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
