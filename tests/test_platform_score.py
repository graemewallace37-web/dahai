#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""platform_score.py 平台可投评分卡测试。"""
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

import platform_score  # noqa: E402

PY = sys.executable
SCRIPT = SCRIPTS / "platform_score.py"

SETTING = """# 设定
## 基本信息
- 标题：婚礼当天新娘跑了，我当众翻礼簿
- 类型：婚恋背叛
- 目标平台：小程序短篇
## 一句话梗概
男主发现逃婚合谋，当众用证据清算。
## 主要人物
林晓、苏曼
## 核心反转
- 表层反转：逃婚是合谋。
## 关键物件
- 礼簿：公开清算礼金。
- 聊天记录：证明逃婚合谋。
## 资料库引用
### A 主对标
1. `chaiku/妻子的第二个手机_副本/` — 用处：证据阶梯
"""
OUTLINE = """# 小节大纲
## 整体结构
- 规划节数：5 节
- 付费点建议：第 2 节末卡"名单公开"。
###1. 开局
功能：导语 + 爆点。
内容：礼簿和聊天记录亮相。
情绪：震惊与羞辱。
钩子：证据。
###2. 升级
功能：递进。
内容：转账名单公开。
情绪：冷怒和愤怒。
钩子：名单公开。
###3. 中段
功能：升级。
内容：监控。
情绪：反击。
钩子：监控。
###4. 高潮
功能：反杀。
内容：当众公开。
情绪：爽感和解气。
钩子：协议。
###5. 收尾
功能：清算。
内容：签字离开。
情绪：释放和余韵。
钩子：不回头。
"""
BODY = """###1. 开局
「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下，司仪话筒当场砸出尖响！
婆婆的嘲笑还没落下，我已经把第一份名单夹进红包袋。
可手机忽然震动，第二份转账截图弹了出来！
###2. 升级
我把转账截图递给司仪，名单上的每一笔钱都有去向。她们谁收了钱，谁替苏曼转移礼金，全在名单里。
婆婆伸手来抢，我按住礼簿，当众把名单公开！
###3. 中段
酒店监控调出来后，苏曼把现金塞进包里的画面清清楚楚。
她还想狡辩，我亮出聊天记录，公开揭穿她们转移礼金的局。
门外忽然传来脚步声！
###4. 高潮
婚礼大屏公开滚动播放证据，全场亲戚都看见她们互相甩锅。
伴娘跪下求我别报警，苏曼反咬婆婆拿了钱，现场一片哗然。
律师的电话突然打进来！
###5. 收尾
我把退婚协议和报警回执放在桌上，让他们签字赔偿，清算到最后一笔。
我换锁离开，不回头，心里终于释放下来。
"""
BODY_WEAK_OPENING = BODY.replace("「新娘跑了？」我当众翻开礼簿，聊天记录和转账截图一起拍在婚礼大屏下，司仪话筒当场砸出尖响！", "清晨的阳光落在窗帘上，我坐在房间里想起很多年前的往事。")
OUTLINE_NO_PAYWALL = OUTLINE.replace('- 付费点建议：第 2 节末卡"名单公开"。\n', '')
BODY_NO_EVIDENCE = BODY.replace("礼簿，聊天记录和转账截图", "桌子，纸杯和外套").replace("转账截图", "材料").replace("名单", "东西").replace("监控", "画面").replace("聊天记录", "纸页").replace("证据", "材料")


def _delivery(outline=OUTLINE, body=BODY, setting=SETTING) -> Path:
    d = Path(tempfile.mkdtemp(prefix="sfw-platform-score-"))
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "小节大纲.md").write_text(outline, encoding="utf-8")
    (d / "正文.md").write_text(body, encoding="utf-8")
    # platform_score 只读评分；delivery_check 会因缺标签/检查点扣平台契约之外的项，但不依赖这里。
    return d


class TestPlatformScore(unittest.TestCase):
    def test_golden_like_delivery_scores_pass(self):
        d = _delivery()
        try:
            result = platform_score.score_delivery(d, ROOT, min_chars=100, max_chars=10000)
            self.assertEqual(result["verdict"], "PASS", result)
            self.assertGreaterEqual(result["score"], 80, result)
            self.assertEqual(result["platform"], "miniapp")
            keys = {item["key"] for item in result["scorecard"]}
            self.assertIn("opening_retention", keys)
            self.assertIn("paywall_delivery", keys)
            self.assertIn("evidence_ladder", keys)
            self.assertIn("emotion_curve", keys)
            self.assertIn("reversal_integrity", keys)
            self.assertFalse(result["blockers"], result)
            advisory_keys = set(result.get("advisory") or {})
            self.assertEqual(
                {
                    "compression_check",
                    "villain_karma_check",
                    "style_anchor_check",
                    "expectation_check",
                    "platform_fit_check",
                    "intro_blurb_check",
                },
                advisory_keys,
            )
            self.assertEqual(result["verdict"], "PASS")
            self.assertGreaterEqual(result["score"], 80)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_weak_opening_is_blocker(self):
        d = _delivery(body=BODY_WEAK_OPENING)
        try:
            result = platform_score.score_delivery(d, ROOT, min_chars=100, max_chars=10000)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertIn("strict_opening=false", result["blockers"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_paywall_is_blocker(self):
        d = _delivery(outline=OUTLINE_NO_PAYWALL)
        try:
            result = platform_score.score_delivery(d, ROOT, min_chars=100, max_chars=10000)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertTrue(any(b.startswith("paywall_check") for b in result["blockers"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_missing_evidence_is_blocker(self):
        d = _delivery(body=BODY_NO_EVIDENCE)
        try:
            result = platform_score.score_delivery(d, ROOT, min_chars=100, max_chars=10000)
            self.assertEqual(result["verdict"], "FAIL", result)
            self.assertTrue(any(b.startswith("evidence_ladder") for b in result["blockers"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_platform_normalization(self):
        setting = SETTING.replace("小程序短篇", "番茄")
        d = _delivery(setting=setting)
        try:
            result = platform_score.score_delivery(d, ROOT, min_chars=100, max_chars=10000)
            self.assertEqual(result["platform"], "fanqie")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_json_strict(self):
        d = _delivery()
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--skill-root", str(ROOT), "--min", "100", "--max", "10000", "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_strict_fail(self):
        d = _delivery(body=BODY_WEAK_OPENING)
        try:
            out = subprocess.run(
                [PY, str(SCRIPT), "--delivery", str(d), "--skill-root", str(ROOT), "--min", "100", "--max", "10000", "--json", "--strict"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
