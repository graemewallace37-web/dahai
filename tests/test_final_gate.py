#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""final_gate.py + 黄金交付夹具回归。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import process_guard
import delivery_naming

# 与 test_process_guard 共用夹具（包内相对导入）
sys.path.insert(0, HERE)
from test_process_guard import (  # noqa: E402
    _body,
    _checkpoint,
    _real_chaiku_and_excerpt,
    _setting,
)

PY = sys.executable
FINAL = os.path.join(SCRIPTS, "final_gate.py")
GUARD = os.path.join(SCRIPTS, "process_guard.py")


def _make_staging_dir():
    parent = Path(tempfile.mkdtemp(prefix="sfw-final-gate-"))
    delivery = parent / "交付"
    delivery.mkdir()
    return parent, delivery


def _write_golden(d: Path, name: str, excerpt: str) -> None:
    body = _body(10)
    body = body.replace(
        "###1.\n",
        "###1.\n新娘跑了。\n我当众翻出礼簿，聊天记录和转账截图拍在桌上，司仪话筒当场砸出尖响！\n",
        1,
    )
    body = body.replace(
        "###3.\n",
        "名单公开那一刻，司仪身后的大屏忽然弹出第二份礼金名单！\n###3.\n",
        1,
    )
    body = body.replace(
        "###6.\n",
        "财产转移曝光后，律师电话突然打进来，银行流水还有下一页！\n###6.\n",
        1,
    )
    # delivery_check 对正文空行是 WARN；尽量少空行
    body = "\n".join(ln for ln in body.splitlines() if ln.strip() or ln.startswith("###"))
    (d / "正文.md").write_text(body, encoding="utf-8")
    setting = f"""# 设定
## 基本信息
- 标题：婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来
- 类型：婚恋背叛
- 目标平台：小程序短篇
## 一句话梗概
发现合谋后当场清算，冷静抽身。
## 主要人物
林晓、顾琛、苏曼
## 核心反转
- 表层反转：新娘逃婚不是临时失控，而是多人合谋转移礼金。
- 深层反转：礼簿名单和转账记录能反向锁定所有参与者。
## 关键物件
- 礼簿：公开清算礼金和人情债。
- 聊天记录：证明逃婚与转账合谋。
- 转账截图：压住狡辩。
## 资料库引用
### A 主对标
1. `chaiku/{name}/` — 用处：证据阶梯（已读：原文）
"""
    (d / "设定.md").write_text(setting, encoding="utf-8")
    (d / "过程检查点.md").write_text(_checkpoint(name, excerpt), encoding="utf-8")
    outline_lines = ["# 小节大纲", "## 整体结构", "- 规划节数：10 节", "- 付费点建议：第 2 节末卡\"名单公开\"，第 5 节末卡\"财产转移曝光\"。"]
    names = ["开局", "升级", "对峙", "反杀", "清算", "合谋", "高潮", "余波", "收束", "终章"]
    funcs = ["爆点", "证据", "公开", "反手", "书面", "拆穿", "对质", "切割", "余韵", "收尾"]
    emotions = [
        "震惊与羞辱",
        "冷怒和愤怒",
        "压迫升级",
        "反击",
        "爽感和解气",
        "公开反杀",
        "清算痛快",
        "释放",
        "余韵",
        "释然与余韵",
    ]
    for idx, (name_i, func) in enumerate(zip(names, funcs), 1):
        outline_lines.extend([
            f"###{idx}. {name_i}",
            f"功能：{'导语 + ' if idx == 1 else ''}{func}",
            f"内容：第 {idx} 节推进礼簿、聊天记录、转账截图等证据链。",
            f"情绪：{emotions[idx - 1]}。",
            "钩子：下一层证据或清算动作继续加码。",
        ])
    outline = "\n".join(outline_lines) + "\n"
    (d / "小节大纲.md").write_text(outline, encoding="utf-8")
    labels = """### 精选标签（共8个）
1. **婚姻家庭**
2. **婚恋**
3. **先虐后甜**
4. **救赎**
5. **家庭**
6. **现代**
7. **虐心婚恋**
8. **女性成长**
"""
    (d / "标签.txt").write_text(labels, encoding="utf-8")


class TestFinalGate(unittest.TestCase):
    def test_golden_process_guard_pass(self):
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp())
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [
                    PY, GUARD, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict",
                ],
                capture_output=True, text=True, timeout=90,
            )
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS", data.get("actions"))
            self.assertEqual(out.returncode, 0)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_final_gate_strict_fail_empty(self):
        d = Path(tempfile.mkdtemp())
        try:
            # 空交付 → FAIL + exit 1
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict", "--no-soft",
                ],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["overall"], "FAIL")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_final_gate_golden_no_soft(self):
        """黄金夹具：process_guard 硬门 + delivery 在 --no-soft 下应可达非 FAIL 或给出可解析 JSON。"""
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp())
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--no-soft",
                ],
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(out.returncode, 0, out.stderr)
            data = json.loads(out.stdout)
            self.assertIn(data["overall"], ("PASS", "WARN", "FAIL"))
            self.assertIn("process_guard", data.get("steps") or {})
            # 黄金夹具必须至少 process_guard PASS
            pg = (data.get("steps") or {}).get("process_guard") or {}
            self.assertEqual(pg.get("verdict"), "PASS", data)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_final_gate_full_soft_no_crash(self):
        """完整 final_gate（含 deai/degeneration/flavor）不得崩溃，须可解析 overall。"""
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = Path(tempfile.mkdtemp())
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json",
                ],
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
            data = json.loads(out.stdout)
            self.assertIn(data["overall"], ("PASS", "WARN", "FAIL"))
            steps = data.get("steps") or {}
            self.assertEqual((steps.get("process_guard") or {}).get("verdict"), "PASS", data)
            self.assertIn("degeneration_check", steps)
            self.assertIn("deai_check", steps)
            self.assertIn("flavor_check", steps)
            self.assertIn((steps.get("degeneration_check") or {}).get("verdict"),
                          ("PASS", "WARN", "FAIL", None))
            self.assertNotIn("error", steps.get("degeneration_check") or {},
                             steps.get("degeneration_check"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_strict_golden_deliverable_pass(self):
        """黄金夹具（去复读/去排比/HIGH 标题）在 --strict 下必须 deliverable=true，并定稿为书名目录。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict",
                ],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertIn("deliverable", data)
            self.assertTrue(
                data.get("deliverable"),
                f"期望超高质量可交付，实际 actions={data.get('actions')}",
            )
            self.assertEqual(data["overall"], "PASS")
            self.assertEqual(out.returncode, 0)
            steps = data.get("steps") or {}
            for key in (
                "process_guard",
                "delivery_check",
                "deai_check",
                "flavor_check",
                "degeneration_check",
                "prose_rhythm_check",
                "review_check",
                "opening_check",
                "paywall_check",
                "evidence_ladder_check",
                "reversal_integrity_check",
                "emotion_curve_check",
                "platform_score",
            ):
                self.assertEqual(
                    (steps.get(key) or {}).get("verdict"),
                    "PASS",
                    f"{key} 未 PASS: {steps.get(key)}",
                )
            # 标题应从设定注入
            self.assertIn(
                "新娘",
                (steps.get("writing_plan") or {}).get("book_title") or "",
            )
            # strict PASS 后正式目录必须是书名目录，质量终检报告落在最终目录
            expected_name = delivery_naming.sanitize_title_for_dir(
                (steps.get("writing_plan") or {}).get("book_title") or ""
            )["folder_name"]
            final_dir = Path(data["delivery"])
            self.assertEqual(final_dir.name, expected_name)
            self.assertFalse(d.exists())
            self.assertTrue((final_dir / "质量终检报告.json").is_file())
            self.assertTrue((final_dir / "质量终检报告.md").is_file())
            self.assertEqual(data["quality_report"], str(final_dir / "质量终检报告.json"))
            self.assertEqual((steps.get("delivery_naming") or {}).get("status"), "RENAMED")
            md = (final_dir / "质量终检报告.md").read_text(encoding="utf-8")
            self.assertIn("deliverable", md)
            self.assertIn("可交付", md)
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_target_exists_fails_without_overwrite(self):
        """同级已有书名目录时，strict 不覆盖、不合并、不加序号。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            book = delivery_naming.extract_title_from_setting(d)
            target = parent / delivery_naming.sanitize_title_for_dir(book)["folder_name"]
            target.mkdir()
            (target / "keep.txt").write_text("old", encoding="utf-8")
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict",
                ],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            self.assertEqual(data["overall"], "FAIL")
            self.assertFalse(data.get("deliverable"))
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("reason"), "target_exists")
            self.assertTrue(d.is_dir())
            self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "old")
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_non_strict_does_not_rename_delivery_dir(self):
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertTrue(d.is_dir())
            self.assertEqual(Path(data["delivery"]), d.resolve())
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("status"), "INFO")
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_placeholder_title_fails_before_rename(self):
        """占位标题不能被 strict 定稿成交付目录。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            setting = (d / "设定.md").read_text(encoding="utf-8")
            setting = setting.replace(
                "标题：婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来",
                "标题：示例标题",
            )
            (d / "设定.md").write_text(setting, encoding="utf-8")
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            self.assertEqual(data["overall"], "FAIL")
            self.assertFalse(data.get("deliverable"))
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("reason"), "placeholder_title")
            self.assertTrue(d.is_dir())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_long_title_fails_before_rename(self):
        """长标题不能被截断后误定稿，必须在目录安全检查失败。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            long_title = "长" * 100
            setting = (d / "设定.md").read_text(encoding="utf-8")
            setting = setting.replace(
                "标题：婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来",
                f"标题：{long_title}",
            )
            (d / "设定.md").write_text(setting, encoding="utf-8")
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            self.assertEqual(data["overall"], "FAIL")
            self.assertFalse(data.get("deliverable"))
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("reason"), "folder_name_too_long")
            self.assertTrue(d.is_dir())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_broken_symlink_target_fails_without_overwrite(self):
        """同名 broken symlink 也视为目标已存在，不覆盖。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            book = delivery_naming.extract_title_from_setting(d)
            target = parent / delivery_naming.sanitize_title_for_dir(book)["folder_name"]
            target.symlink_to(parent / "missing-target")
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
            self.assertEqual(data["overall"], "FAIL")
            self.assertFalse(data.get("deliverable"))
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("reason"), "target_exists")
            self.assertTrue(d.is_dir())
            self.assertTrue(target.is_symlink())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_sanitized_title_passes_with_fullwidth_dir(self):
        """标题含跨平台非法字符时，用全角替换后的书名目录定稿。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            raw_title = "婚礼/当天:新娘跑了?我当众翻礼簿逼他们把礼金吐出来"
            setting = (d / "设定.md").read_text(encoding="utf-8")
            setting = setting.replace(
                "标题：婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来",
                f"标题：{raw_title}",
            )
            (d / "设定.md").write_text(setting, encoding="utf-8")
            expected = delivery_naming.sanitize_title_for_dir(raw_title)["folder_name"]
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertTrue(data.get("deliverable"), data.get("actions"))
            self.assertEqual(Path(data["delivery"]).name, expected)
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("status"), "RENAMED")
            self.assertTrue((Path(data["delivery"]) / "质量终检报告.json").is_file())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_golden_already_named_reports_match(self):
        name, ex = _real_chaiku_and_excerpt()
        parent = Path(tempfile.mkdtemp(prefix="sfw-final-gate-"))
        d = parent / "婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来"
        d.mkdir()
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [PY, FINAL, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertTrue(data.get("deliverable"), data.get("actions"))
            self.assertEqual(Path(data["delivery"]).resolve(), d.resolve())
            self.assertEqual((data.get("steps") or {}).get("delivery_naming", {}).get("status"), "MATCH")
            self.assertTrue((d / "质量终检报告.json").is_file())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_quality_report_json_write_failure_blocks_deliverable(self):
        """API 路径也不能吞掉质量报告写入失败。"""
        import final_gate as fg

        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            with mock.patch.object(fg, "_write_quality_report", return_value=["质量终检报告 JSON 写入失败：测试"]):
                result = fg.run_final_gate(d, Path(ROOT), strict=True)
            self.assertEqual(result["overall"], "FAIL")
            self.assertFalse(result.get("deliverable"))
            self.assertEqual((result.get("steps") or {}).get("quality_report", {}).get("verdict"), "FAIL")
            self.assertTrue(any("质量终检报告 JSON 写入失败" in a for a in result.get("actions") or []))
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_generic_strict_demotes_missing_paywall(self):
        """generic_short 下缺付费点只作非 hard 提醒，不应套世情规则阻断。"""
        name, ex = _real_chaiku_and_excerpt()
        parent, d = _make_staging_dir()
        try:
            _write_golden(d, name, ex)
            outline = (d / "小节大纲.md").read_text(encoding="utf-8")
            outline = outline.replace('- 付费点建议：第 2 节末卡"名单公开"，第 5 节末卡"财产转移曝光"。\n', '')
            (d / "小节大纲.md").write_text(outline, encoding="utf-8")
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict", "--audit-profile", "generic_short",
                ],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(data["audit_context"]["profile_id"], "generic_short")
            self.assertTrue(data.get("deliverable"), data.get("actions"))
            self.assertEqual(data["overall"], "PASS")
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
            self.assertIn("paywall_check", data.get("demoted_checks") or [])
            paywall_step = (data.get("steps") or {}).get("paywall_check") or {}
            self.assertEqual(paywall_step.get("hardness"), "advisory")
            self.assertNotEqual(paywall_step.get("verdict"), "FAIL")
            self.assertFalse(d.exists())
            self.assertEqual(Path(data["delivery"]).name, delivery_naming.sanitize_title_for_dir(
                (data.get("steps") or {}).get("writing_plan", {}).get("book_title") or ""
            )["folder_name"])
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_strict_quality_fail_not_deliverable(self):
        """正文掺 AI 套句 → deai/process 失败 → strict 不可交付。"""
        name, ex = _real_chaiku_and_excerpt()
        d = Path(tempfile.mkdtemp())
        try:
            _write_golden(d, name, ex)
            body = (d / "正文.md").read_text(encoding="utf-8")
            body = (
                "他心中涌起一丝不易察觉的情绪，眼中闪过一丝复杂，"
                "空气仿佛凝固，命运的齿轮开始转动。\n"
                + body
            )
            (d / "正文.md").write_text(body, encoding="utf-8")
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict",
                ],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertFalse(data.get("deliverable"))
            self.assertEqual(data["overall"], "FAIL")
            self.assertEqual(out.returncode, 1)
            self.assertTrue(
                any(
                    "不可交付" in a or "不合格" in a or "超高质量" in a
                    for a in data.get("actions", [])
                ),
                data.get("actions", [])[:8],
            )
            self.assertTrue((d / "质量终检报告.md").is_file())
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_strict_no_soft_forbidden(self):
        """--strict --no-soft 视为应付交付 → FAIL。"""
        name, ex = _real_chaiku_and_excerpt()
        d = Path(tempfile.mkdtemp())
        try:
            _write_golden(d, name, ex)
            out = subprocess.run(
                [
                    PY, FINAL, "--delivery", str(d), "--skill-root", ROOT,
                    "--json", "--strict", "--no-soft",
                ],
                capture_output=True, text=True, timeout=180,
            )
            data = json.loads(out.stdout)
            self.assertEqual(data["overall"], "FAIL")
            self.assertFalse(data.get("deliverable"))
            self.assertEqual(out.returncode, 1)
            self.assertTrue(any("no-soft" in a or "跳过" in a for a in data.get("actions", [])))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_fake_delivery_fail(self):
        """故意造假：假路径 + 无检索 → process_guard FAIL。"""
        d = Path(tempfile.mkdtemp())
        try:
            (d / "正文.md").write_text(_body(10), encoding="utf-8")
            (d / "设定.md").write_text(_setting("不存在之书_副本"), encoding="utf-8")
            (d / "过程检查点.md").write_text("# 过程检查点\n## 1. 需求标签\n- x\n", encoding="utf-8")
            out = subprocess.run(
                [PY, GUARD, "--delivery", str(d), "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 1)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_extract_title_heading_and_no_bullet(self):
        """设定标题：无 bullet / ## 标题 块 均应能注入 book_title。"""
        import final_gate as fg

        d = Path(tempfile.mkdtemp())
        try:
            book = "婚礼当天新娘跑了，我当众翻礼簿逼他们把礼金吐出来"
            (d / "设定.md").write_text(
                f"## 基本信息\n标题：{book}\n",
                encoding="utf-8",
            )
            self.assertIn("新娘", fg._extract_title_from_setting(d) or "")

            (d / "设定.md").write_text(
                f"## 基本信息\n## 标题\n{book}\n## 类型\n婚恋\n",
                encoding="utf-8",
            )
            self.assertIn("新娘", fg._extract_title_from_setting(d) or "")

            (d / "设定.md").write_text(
                f"- 标题：{book}\n",
                encoding="utf-8",
            )
            self.assertIn("新娘", fg._extract_title_from_setting(d) or "")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
