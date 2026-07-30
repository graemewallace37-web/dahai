#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import market_recommend

PY = sys.executable
SCRIPT = os.path.join(SCRIPTS, "market_recommend.py")


class TestMarketRecommend(unittest.TestCase):
    def test_fallback_rank(self):
        data = market_recommend.load_scan(None, fallback=True)
        ranked = market_recommend.rank_candidates(data, top=5)
        self.assertEqual(len(ranked), 5)
        self.assertEqual(ranked[0]["rank"], 1)
        self.assertTrue(ranked[0]["tags"])
        # 每项必须有按类型的 plan，且不是写死同一套
        plans = [(c["plan"]["chapters"], c["plan"]["target_chars"]) for c in ranked]
        self.assertTrue(all(10 <= ch <= 15 for ch, _ in plans))
        self.assertTrue(all(8000 <= tc <= 30000 for _, tc in plans))

    def test_scale_differs_by_genre(self):
        """退婚余韵与婚恋证据链体量应可区分（非全局固定 12）。"""
        a = market_recommend.infer_scale("女频余韵", "退婚体面", ["退婚"])
        b = market_recommend.infer_scale("婚恋背叛", "证据清算", ["婚恋", "证据"])
        self.assertNotEqual(
            (a["chapters"], a["target_chars"]),
            (b["chapters"], b["target_chars"]),
        )

    def test_30000_needs_more_than_15_chapters(self):
        """3 万字不能塞进 15 章（15×1400=21000）。"""
        d = market_recommend.chapters_from_target_chars(30000, avg_section=1100)
        self.assertGreaterEqual(d["chapters"], 22)  # ceil(30000/1400)=22
        self.assertLessEqual(d["target_chars"], d["chapters"] * 1400)
        self.assertGreaterEqual(d["target_chars"], d["chapters"] * 800)
        self.assertTrue(d["feasible"])

    def test_chapters_follow_target(self):
        small = market_recommend.chapters_from_target_chars(9000, avg_section=950)
        big = market_recommend.chapters_from_target_chars(20000, avg_section=1100)
        self.assertLess(small["chapters"], big["chapters"])

    def test_user_override_chars_derives_chapters(self):
        plan = market_recommend.infer_scale("金手指爽文", "弹幕", ["弹幕"])
        out = market_recommend.apply_user_override(plan, chapters=None, target_chars=30000)
        self.assertEqual(out["source"], "user_override")
        self.assertGreaterEqual(out["chapters"], 22)
        self.assertTrue(out["feasible"])

    def test_user_15_chapters_cannot_keep_30000(self):
        """用户又要 15 章又要 3 万字 → 必须加章或降字数，不能假装可行。"""
        plan = market_recommend.infer_scale("婚恋背叛", "测", ["婚恋"])
        out = market_recommend.apply_user_override(plan, chapters=15, target_chars=30000)
        self.assertTrue(
            out["chapters"] >= 22 or out["target_chars"] <= 15 * 1400,
            out,
        )
        self.assertTrue(out["feasible"])
    def test_render_contains_select_cta(self):
        data = market_recommend.load_scan(None, fallback=True)
        ranked = market_recommend.rank_candidates(data, top=3)
        md = market_recommend.render_markdown(data, ranked)
        self.assertIn("选 1", md)
        self.assertIn("一次性", md)
        self.assertIn("离线基线", md)
        self.assertIn("建议章数", md)
        self.assertIn("信号状态", md)
        self.assertIn("市场信号有效期", md)
        self.assertIn("先定总字数", md)
        self.assertIn("22 章", md)

    def test_live_scan_default_signal_ttl(self):
        scan = {
            "mode": "live_scan",
            "window": "近7天",
            "scan_date": "2099-01-01",
            "sources": ["test"],
            "candidates": [{"type": "测试类型", "tags": ["婚恋"], "score_hint": 99}],
        }
        with tempfile.TemporaryDirectory(prefix="sfw-market-live-") as td:
            raw = Path(td) / "scan.json"
            raw.write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
            data = market_recommend.load_scan(raw, fallback=False)
        cand = data["candidates"][0]
        self.assertEqual(cand["signal_ttl_days"], 7)
        self.assertEqual(cand["valid_until"], "2099-01-08")
        self.assertFalse(cand["is_stale"])
        self.assertEqual(cand["source_type"], "live_scan")
        self.assertEqual(cand["confidence"], "HIGH")

    def test_signal_ttl_is_clamped(self):
        scan = {
            "mode": "live_scan",
            "window": "近7天",
            "scan_date": "2099-01-01",
            "sources": ["test"],
            "candidates": [
                {"type": "短 TTL", "signal_ttl_days": 0, "tags": ["婚恋"], "score_hint": 99},
                {"type": "长 TTL", "signal_ttl_days": 30, "tags": ["婚恋"], "score_hint": 98},
            ],
        }
        with tempfile.TemporaryDirectory(prefix="sfw-market-ttl-") as td:
            raw = Path(td) / "scan.json"
            raw.write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
            data = market_recommend.load_scan(raw, fallback=False)
        self.assertEqual(data["candidates"][0]["signal_ttl_days"], 1)
        self.assertEqual(data["candidates"][0]["valid_until"], "2099-01-02")
        self.assertEqual(data["candidates"][1]["signal_ttl_days"], 14)
        self.assertEqual(data["candidates"][1]["valid_until"], "2099-01-15")

    def test_old_live_signal_is_stale(self):
        old_day = (market_recommend._today() - timedelta(days=20)).isoformat()
        scan = {
            "mode": "live_scan",
            "window": "近7天",
            "scan_date": old_day,
            "sources": ["test"],
            "candidates": [{"type": "旧信号", "tags": ["婚恋"], "score_hint": 99}],
        }
        with tempfile.TemporaryDirectory(prefix="sfw-market-stale-") as td:
            raw = Path(td) / "scan.json"
            raw.write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
            data = market_recommend.load_scan(raw, fallback=False)
        cand = data["candidates"][0]
        self.assertTrue(cand["is_stale"])
        self.assertIn("超过 7 天", cand["stale_reason"])
        self.assertEqual(cand["next_rescan"], "立即复扫")

    def test_offline_fallback_signal_is_not_realtime(self):
        data = market_recommend.load_scan(None, fallback=True)
        cand = data["candidates"][0]
        self.assertEqual(cand["source_type"], "offline_fallback")
        self.assertTrue(cand["is_stale"])
        self.assertEqual(cand["signal_ttl_days"], 0)
        self.assertIsNone(cand["valid_until"])
        self.assertEqual(cand["confidence"], "LOW")
        self.assertIn("非实时", cand["market_signal"])

    def test_from_json_and_select(self):
        d = Path(tempfile.mkdtemp())
        try:
            # 相对「今天」构造新鲜信号，避免硬编码日期随日历过期
            scan_day = market_recommend._today()
            valid_until = (scan_day + timedelta(days=7)).isoformat()
            scan = {
                "mode": "live_scan",
                "window": "近7天",
                "scan_date": scan_day.isoformat(),
                "sources": ["test"],
                "candidates": [
                    {
                        "type": "测试类型A",
                        "why_burst": "因为测试",
                        "tags": ["婚恋", "证据"],
                        "genre": "婚恋背叛",
                        "score_hint": 99,
                    },
                    {
                        "type": "测试类型B",
                        "tags": ["重生"],
                        "score_hint": 80,
                    },
                ],
            }
            raw = d / "scan_raw.json"
            raw.write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
            out = subprocess.run(
                [
                    PY, SCRIPT, "--from-json", str(raw),
                    "--out", str(d / "市场扫榜推荐.md"),
                    "--select", "1", "--delivery", str(d), "--json",
                ],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
            data = json.loads(out.stdout)
            self.assertIn("locked", data)
            self.assertEqual(data["locked"]["rank"], 1)
            self.assertTrue((d / "用户选题.json").is_file())
            self.assertTrue((d / "市场扫榜推荐.md").is_file())
            self.assertTrue((d / "写作体量计划.md").is_file())
            self.assertTrue((d / "progress.json").is_file())
            locked = json.loads((d / "用户选题.json").read_text(encoding="utf-8"))
            self.assertIn("plan", locked)
            self.assertGreaterEqual(locked["chapters"], 10)
            self.assertEqual(locked["signal_ttl_days"], 7)
            self.assertEqual(locked["valid_until"], valid_until)
            self.assertFalse(locked["is_stale"])
            self.assertEqual(locked["source_type"], "live_scan")
            prog = json.loads((d / "progress.json").read_text(encoding="utf-8"))
            self.assertEqual(prog.get("tags"), ["婚恋", "证据"])
            self.assertEqual(prog.get("planned_chapters"), locked["chapters"])
            self.assertEqual(prog.get("market_signal", {}).get("valid_until"), valid_until)
            self.assertFalse(prog.get("market_signal", {}).get("is_stale"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_select_with_delivery_ignores_external_out_for_delivery_files(self):
        d = Path(tempfile.mkdtemp())
        outside = Path(tempfile.mkdtemp())
        try:
            scan = {
                "mode": "live_scan",
                "window": "近7天",
                "scan_date": market_recommend._today().isoformat(),
                "sources": ["test"],
                "candidates": [
                    {
                        "type": "测试类型A",
                        "why_burst": "因为测试",
                        "tags": ["婚恋", "证据"],
                        "genre": "婚恋背叛",
                        "score_hint": 99,
                    },
                ],
            }
            raw = d / "scan_raw.json"
            raw.write_text(json.dumps(scan, ensure_ascii=False), encoding="utf-8")
            requested_out = outside / "市场扫榜推荐.md"
            out = subprocess.run(
                [
                    PY, SCRIPT, "--from-json", str(raw),
                    "--out", str(requested_out),
                    "--select", "1", "--delivery", str(d), "--json",
                ],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
            data = json.loads(out.stdout)
            self.assertEqual(Path(data["out"]), d / "市场扫榜推荐.md")
            self.assertTrue((d / "市场扫榜推荐.md").is_file())
            self.assertTrue((d / "用户选题.json").is_file())
            self.assertFalse(requested_out.exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)
            shutil.rmtree(outside, ignore_errors=True)

    def test_cli_fallback(self):
        d = Path(tempfile.mkdtemp())
        try:
            out = subprocess.run(
                [PY, SCRIPT, "--fallback", "--out", str(d / "r.md"), "--json"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(out.returncode, 0, out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["mode"], "offline_fallback")
            self.assertGreaterEqual(len(data["ranked"]), 3)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
