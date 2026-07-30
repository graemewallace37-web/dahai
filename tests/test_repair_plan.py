#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repair_plan.py 改稿闭环测试。"""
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

import repair_plan  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "repair_plan.py"


class TestRepairPlan(unittest.TestCase):
    def test_classifies_actions_to_files_and_priority(self):
        result = {
            "overall": "FAIL",
            "deliverable": False,
            "actions": [
                "[opening_check] 开头未达 strict_opening（前100字密度/前三句留人不足）",
                "[paywall_check] 第 2 节末未形成付费卡点：节尾缺问句/新证据/手机消息",
                "[evidence_ladder_check] 前 1-2 节未出现可见证据",
                "[emotion_curve_check] 小节大纲.md 情绪字段几乎全重复",
                "[delivery] 标签.txt 标签数量为 7，应为 8 个",
            ],
            "steps": {},
        }
        plan = repair_plan.make_repair_plan(result)
        self.assertEqual(plan["verdict"], "NEED_REPAIR")
        self.assertGreaterEqual(plan["priority"]["P0"], 3)
        self.assertIn("正文.md", plan["by_file"])
        self.assertIn("小节大纲.md", plan["by_file"])
        self.assertIn("标签.txt", plan["by_file"])
        fixes = "\n".join(item["fix"] for item in plan["repair_items"])
        self.assertIn("付费点", fixes)
        self.assertIn("证据阶梯", fixes)

    def test_platform_score_blockers_are_included(self):
        result = {
            "overall": "FAIL",
            "steps": {
                "platform_score": {
                    "verdict": "FAIL",
                    "actions": ["strict_opening=false"],
                    "blockers": ["paywall_check=FAIL"],
                }
            },
        }
        plan = repair_plan.make_repair_plan(result)
        actions = [item["action"] for item in plan["repair_items"]]
        self.assertIn("strict_opening=false", actions)
        self.assertIn("paywall_check=FAIL", actions)

    def test_pass_report_returns_empty_plan(self):
        result = {"overall": "PASS", "deliverable": True, "actions": [], "steps": {}}
        plan = repair_plan.make_repair_plan(result)
        self.assertEqual(plan["verdict"], "PASS")
        self.assertEqual(plan["repair_items"], [])

    def test_deliverable_report_ignores_advisory_actions(self):
        result = {
            "overall": "PASS",
            "deliverable": True,
            "actions": [],
            "steps": {
                "review_check": {"verdict": "PASS", "actions": ["S4 软建议：反派互咬可加强"]},
                "platform_score": {"verdict": "PASS", "actions": ["平台软建议：节尾可更强"]},
            },
        }
        plan = repair_plan.make_repair_plan(result)
        self.assertEqual(plan["verdict"], "PASS")
        self.assertEqual(plan["repair_items"], [])

    def test_cli_reads_quality_report(self):
        d = Path(tempfile.mkdtemp(prefix="sfw-repair-plan-"))
        try:
            report = {
                "overall": "FAIL",
                "deliverable": False,
                "actions": ["[paywall_check] 第 2 节正文后半段未命中付费点关键词"],
                "steps": {},
            }
            (d / "质量终检报告.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--json"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "NEED_REPAIR")
            self.assertTrue(data["repair_items"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
