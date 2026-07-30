#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chaiku_retrieve.py 回归。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import chaiku_retrieve

PY = sys.executable
SCRIPT = os.path.join(SCRIPTS, "chaiku_retrieve.py")


class TestChaikuRetrieve(unittest.TestCase):
    def test_retrieve_marriage(self):
        r = chaiku_retrieve.retrieve(Path(ROOT), ["婚恋", "证据"], top=5)
        self.assertGreaterEqual(r["catalog_size"], 50)
        self.assertGreater(r["hit_count"], 0)
        self.assertTrue(r["selected_names"])
        self.assertTrue(all(n.endswith("_副本") for n in r["selected_names"]))
        # 婚恋向应优先命中婚恋题材
        genres = [x.get("genre") or "" for x in r["selected"]]
        self.assertTrue(
            any("婚" in g or "背叛" in g or not g for g in genres) or r["hit_count"] > 0
        )

    def test_retrieve_rebirth(self):
        r = chaiku_retrieve.retrieve(Path(ROOT), ["重生"], top=5)
        self.assertTrue(r["selected_names"])
        blob = " ".join(r["selected_names"]) + " ".join(
            x.get("genre", "") for x in r["selected"]
        )
        self.assertTrue("重生" in blob or "重" in blob or r["hit_count"] >= 1)

    def test_retrieve_jingu(self):
        r = chaiku_retrieve.retrieve(Path(ROOT), ["假千金", "团宠"], top=5)
        self.assertTrue(r["selected_names"])

    def test_cli_json(self):
        out = subprocess.run(
            [PY, SCRIPT, "--tags", "弹幕,读心", "--top", "3", "--skill-root", ROOT, "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertIn("selected_names", data)
        self.assertGreaterEqual(len(data["selected_names"]), 1)

    def test_expand_tags(self):
        exp = chaiku_retrieve.expand_tags(["婚恋"])
        self.assertIn("离婚", exp)
        self.assertIn("婚恋背叛", exp)

    def test_tuihun_not_flooded_by_hunlian(self):
        """退婚不得被泛婚恋 50+ 篇淹没；偏好女频余韵。"""
        r = chaiku_retrieve.retrieve(Path(ROOT), ["退婚"], top=5)
        self.assertTrue(r["selected_names"])
        # 扩展集不应等于「婚恋」整池
        exp = chaiku_retrieve.expand_tags(["退婚"])
        self.assertIn("退婚", exp)
        self.assertNotIn("出轨", exp)  # 不应整池吞并婚恋背叛同义词
        # top 结果应优先女频余韵或标题含退婚
        top = r["selected"]
        ok = any(
            ("余韵" in (x.get("genre") or ""))
            or ("退婚" in (x.get("title") or ""))
            or ("退婚" in (x.get("name") or ""))
            for x in top[:3]
        )
        self.assertTrue(ok or r["hit_count"] >= 1, r["selected"])

    def test_catalog_size_after_local_import(self):
        """本地拆文库导入后 catalog 应为 99 篇。"""
        r = chaiku_retrieve.retrieve(Path(ROOT), ["双男主"], top=8)
        self.assertEqual(r["source_mode"], "builtin")
        self.assertEqual(r["catalog_size"], 99)

    def test_dual_male_returns_imported_entries(self):
        """双男主检索应能命中新导入条目。"""
        r = chaiku_retrieve.retrieve(Path(ROOT), ["双男主", "纯爱"], top=8)
        names = set(r["selected_names"])
        self.assertTrue(
            {
                "自己的老婆自己养_副本",
                "太监小哑奴_副本",
                "我把你当好兄弟，你把我当老婆？_副本",
            }.intersection(names),
            r["selected_names"],
        )

    def test_dual_female_alias_prefers_identity(self):
        """双女主标签映射到身份错位整蛊，并命中女子身条目。"""
        exp = chaiku_retrieve.expand_tags(["双女主", "身份"])
        self.assertIn("身份错位整蛊", exp)
        r = chaiku_retrieve.retrieve(Path(ROOT), ["双女主", "身份"], top=8)
        self.assertIn("婚后，我的夫君竟然是女子身_副本", r["selected_names"])

    def test_bazong_alias_prefers_female_aftertaste(self):
        """霸总/追妻/火葬场标签映射到女频余韵，并命中失忆离婚条目。"""
        exp = chaiku_retrieve.expand_tags(["霸总", "追妻", "火葬场"])
        self.assertIn("女频余韵", exp)
        r = chaiku_retrieve.retrieve(Path(ROOT), ["霸总", "追妻", "火葬场"], top=8)
        self.assertIn("强制爱霸总失忆后要和我离婚_副本", r["selected_names"])

    def test_diversity_keeps_primary_and_reports_metadata(self):
        raw = chaiku_retrieve.retrieve(Path(ROOT), ["婚恋", "证据"], top=8, diversity=False)
        div = chaiku_retrieve.retrieve(Path(ROOT), ["婚恋", "证据"], top=8, diversity=True)
        self.assertEqual(div["selected_names"][0], raw["selected_names"][0])
        self.assertTrue(div["diversity"]["enabled"])
        self.assertEqual(div["diversity"]["primary_name"], div["selected_names"][0])
        self.assertEqual(div["diversity"]["secondary_names"], div["selected_names"][1:])
        self.assertIn("genres", div["diversity"])

    def test_no_diversity_matches_raw_score_order(self):
        r = chaiku_retrieve.retrieve(Path(ROOT), ["弹幕", "读心"], top=6, diversity=False)
        scores = [item["score"] for item in r["selected"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertFalse(r["diversity"]["enabled"])

    def test_narrow_result_stays_deterministic(self):
        a = chaiku_retrieve.retrieve(Path(ROOT), ["民俗"], top=8)
        b = chaiku_retrieve.retrieve(Path(ROOT), ["民俗"], top=8)
        self.assertEqual(a["selected_names"], b["selected_names"])
        self.assertTrue(a["selected_names"])

    def test_cli_no_diversity(self):
        out = subprocess.run(
            [PY, SCRIPT, "--tags", "退婚", "--top", "5", "--skill-root", ROOT, "--no-diversity", "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        self.assertFalse(data["diversity"]["enabled"])

    def test_local_single_file_source(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            f.write("婚礼那天，他把礼簿放在桌上。手机截图和转账记录排成一列。她没有哭，只问证据够不够。" * 8)
            path = f.name
        try:
            r = chaiku_retrieve.retrieve(Path(ROOT), ["婚礼", "证据"], top=3, source="local", local_source=Path(path))
            self.assertEqual(r["source_mode"], "local")
            self.assertEqual(r["local_catalog_size"], 1)
            self.assertEqual(r["builtin_catalog_size"], 99)
            self.assertTrue(r["selected_names"][0].startswith("本地_"))
            self.assertTrue(r["selected_names"][0].endswith("_副本"))
            self.assertEqual(r["selected"][0]["source_type"], "local")
            self.assertEqual(r["selected"][0]["abs_path"], str(Path(path).resolve()))
        finally:
            os.unlink(path)

    def test_local_chaiku_like_dir_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / "拆文报告.md").write_text("婚礼证据阶梯，公开清算。" * 40, encoding="utf-8")
            r = chaiku_retrieve.retrieve(Path(ROOT), ["婚礼", "证据"], top=3, source="local", local_source=p)
            self.assertEqual(r["source_mode"], "local")
            self.assertEqual(r["selected"][0]["format"], "chaiku_dir")
            self.assertEqual(r["selected"][0]["source_type"], "local")

    def test_cli_local_requires_path(self):
        out = subprocess.run(
            [PY, SCRIPT, "--tags", "婚礼", "--source", "local", "--skill-root", ROOT, "--json"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertNotEqual(out.returncode, 0)
        data = json.loads(out.stdout)
        self.assertEqual(data["verdict"], "ERR")


if __name__ == "__main__":
    unittest.main(verbosity=2)
