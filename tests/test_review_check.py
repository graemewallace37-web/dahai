#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""review_check.py 回归测试 —— 4 视角扫描 / Findings Schema / verdict 阈值 / ERR。

判定契约（scripts/review_check.py docstring + scan() + compute_verdict()）：
  - PASS：S1/S2 命中 0-2 处
  - WARN：S2/S3 命中 3-5 处
  - FAIL：出现 S1 或 S3 命中 ≥6 处
  - advisory 退出码：FAIL 仍 exit 0
"""
import os
import sys
import json
import tempfile
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import review_check
import profile_resolver


# ---- 构造测试文本 ----

GOOD_TEXT = """###1. 开头
婚礼当天，我翻开了礼簿。上面记着三万块的礼金，张伟的名字旁边画了个圈。
我把手机里的聊天记录投到了大屏幕上。全场安静了。

###2. 对质
张伟说是误会。我翻开转账记录，一笔五千，收款人写着「小柔」。
他妈说我不懂事。我当众把礼簿拍在桌上。

###3. 升级
亲戚开始议论。张伟的脸白了。他试图抢手机，我退了一步。
小柔从人群里走出来，说是她主动的。我拿出第二份证据——监控截图。

###4. 反咬
张伟和小柔开始互相推卸。他说是她勾引的，她说是他承诺离婚。
他妈翻脸骂他。一家人当众拆台。

###5. 反杀
我亮出最后一份证据：他转移财产的银行流水。
全场哗然。他跪下来求我别报警。

###6. 清算
我签了离婚协议。他签了字。他妈在旁边哭。
我把礼簿合上，放进包里。

###7. 余韵
走出酒店大门，外面下着雨。
我打了一把伞，头也不回。

###8. 尾声
手机响了。是律师的电话，说财产保全已生效。
我挂了电话，继续走。

###9. 终
雨停了。我把伞收起来，放进后备箱。
发动车子，驶离了这条街。
"""

AI_HEAVY_TEXT = """###1. 开头
我心中一惊，鼻子一酸。他不是冷漠，而是绝望。眼中闪过一丝悲伤。
缓缓开口，仿佛能穿透一切一般。命运的齿轮开始转动。

###2. 继续
他深吸一口气，嘴角勾起一抹冷笑。不禁微微颤抖。
这一刻，他终于明白了。——他不知道的是，更大的风暴即将来临。

###3. 再来
她声音不大，却带着不容置疑的力量。不是A，而是B。
没有伴奏，没有和声，没有提词器。细思极恐。
"""


class TestScanStructure(unittest.TestCase):
    """结构视角：9 节骨架 + 题材自适应锚点 / 证据阶梯。"""

    def _social_context(self):
        return profile_resolver.resolve_audit_context(
            skill_root=os.path.dirname(SCRIPTS),
            audit_profile='social_evidence_miniapp',
            platform='miniapp',
        )

    def test_good_text_structure_ok(self):
        """完整 9 节 + 证据 + 公开反杀 + 书面清算 → 无结构 S2。"""
        sections = review_check.split_sections(GOOD_TEXT)
        findings = review_check.scan_structure(GOOD_TEXT, sections, audit_context=self._social_context())
        s2 = [f for f in findings if f['severity'] == 'S2']
        self.assertEqual(len(s2), 0, f'完整文本不应有 S2 结构问题，实际: {s2}')

    def test_missing_sections_detected(self):
        """节数不足 → 报 S3。"""
        text = '###1. 只有一节\n内容。'
        sections = review_check.split_sections(text)
        findings = review_check.scan_structure(text, sections)
        cats = [f['category'] for f in findings if f['category'] == 'structure']
        self.assertTrue(len(cats) > 0, '节数不足应报结构 finding')

    def test_no_evidence_detected(self):
        """前 1/3 无证据媒介 → 报 S2。"""
        text = '###1. 开头\n他走在路上，天气很好，心情不错。\n' * 20
        sections = review_check.split_sections(text)
        findings = review_check.scan_structure(text, sections, audit_context=self._social_context())
        ev = [f for f in findings if '证据' in f.get('evidence', '')]
        self.assertTrue(len(ev) > 0, '无证据媒介应报 S2')

    def test_no_public_reversal_detected(self):
        """无公开反杀关键词 → 报 S2。"""
        text = ('###1. 一\n他回家看了礼簿。聊天记录在手机里。\n'
                '###2. 二\n他签了离婚协议。\n') * 5
        sections = review_check.split_sections(text)
        findings = review_check.scan_structure(text, sections, audit_context=self._social_context())
        pub = [f for f in findings if '公开反杀' in f.get('issue', '')]
        self.assertTrue(len(pub) > 0, '无公开反杀应报 S2')

    def test_generic_structure_does_not_force_social_evidence(self):
        """通用画像不因无礼簿/公开反杀/书面清算报世情 S2。"""
        text = ('###1. 一\n纸人站在门后，我意识到村规第三条是假的。\n'
                '###2. 二\n红绳上的结少了一个，禁忌开始反噬。\n') * 5
        sections = review_check.split_sections(text)
        ctx = profile_resolver.resolve_audit_context(
            skill_root=os.path.dirname(SCRIPTS),
            audit_profile='generic_short',
        )
        findings = review_check.scan_structure(text, sections, audit_context=ctx)
        social_issues = [f for f in findings if '证据阶梯' in f.get('issue', '') or '公开反杀' in f.get('issue', '')]
        self.assertEqual(social_issues, [])


class TestScanCharacter(unittest.TestCase):
    """角色视角：人物弧线 + 对白 + 反派互咬。"""

    def test_passive_protagonist_detected(self):
        """主角全程被动无主动反击 → 报 S2。"""
        text = '他愣住了。不知道该怎么办。发呆。颤抖。不明白。' * 10
        sections = review_check.split_sections(text)
        findings = review_check.scan_character(text, sections)
        arc = [f for f in findings if '弧线' in f.get('issue', '')]
        self.assertTrue(len(arc) > 0, '主角全程被动应报 S2 弧线问题')

    def test_active_protagonist_no_arc_issue(self):
        """有主动反击信号 → 不报弧线问题。"""
        text = '他翻出礼簿。报警了。当众揭穿。起诉。签字。清算。退婚。'
        sections = review_check.split_sections(text)
        findings = review_check.scan_character(text, sections)
        arc = [f for f in findings if '弧线' in f.get('issue', '')]
        self.assertEqual(len(arc), 0, '有主动反击不应报弧线问题')

    def test_dialogue_tag_density(self):
        """对话标签密度过高 → 报 S3/S4。"""
        text = '他说道：「你好。」她问道：「什么？」他笑道：「哈哈。」' \
               '她怒道：「不行。」他冷道：「滚。」她叹道：「唉。」' * 3
        sections = review_check.split_sections(text)
        findings = review_check.scan_character(text, sections)
        tag = [f for f in findings if '标签' in f.get('issue', '')]
        self.assertTrue(len(tag) > 0, '对话标签密度过高应报')


class TestScanProse(unittest.TestCase):
    """文字视角：去 AI 化 + 短句节奏 + 感官细节。"""

    def test_ai_template_words_detected(self):
        """AI 模板词命中 → 报 prose finding。"""
        findings = review_check.scan_prose('心中一惊，鼻子一酸，瞳孔骤缩，如坠冰窟，命运的齿轮', [])
        ai = [f for f in findings if f['category'] == 'prose' and 'AI' in f.get('issue', '')]
        self.assertTrue(len(ai) > 0, 'AI 模板词应命中')

    def test_em_dash_detected(self):
        """破折号残留 → 报 prose finding。"""
        findings = review_check.scan_prose('他走了——然后停下……又走了——', [])
        dash = [f for f in findings if '破折号' in f.get('issue', '')]
        self.assertTrue(len(dash) > 0, '破折号应命中')

    def test_negation_flip_detected(self):
        """否定翻转句式 → 报 prose finding。"""
        findings = review_check.scan_prose('他不是冷漠，而是绝望。这不是巧合，是必然。', [])
        neg = [f for f in findings if '否定翻转' in f.get('issue', '')]
        self.assertTrue(len(neg) > 0, '否定翻转应命中')

    def test_clean_prose_no_findings(self):
        """干净文字 → 无 prose S2/S3。"""
        text = '他把礼簿拍在桌上。茶水洒了。她别过脸。'
        findings = review_check.scan_prose(text, [])
        s2s3 = [f for f in findings if f['severity'] in ('S2', 'S3')]
        self.assertEqual(len(s2s3), 0, f'干净文字不应有 S2/S3，实际: {s2s3}')


class TestVerdictThresholds(unittest.TestCase):
    """compute_verdict 阈值：PASS / WARN / FAIL。"""

    def test_zero_findings_pass(self):
        self.assertEqual(review_check.compute_verdict([]), 'PASS')

    def test_two_s2_pass(self):
        findings = [{'severity': 'S2'}, {'severity': 'S2'}]
        self.assertEqual(review_check.compute_verdict(findings), 'PASS')

    def test_three_s2_warn(self):
        findings = [{'severity': 'S2'}] * 3
        self.assertEqual(review_check.compute_verdict(findings), 'WARN')

    def test_s1_fail(self):
        findings = [{'severity': 'S1'}]
        self.assertEqual(review_check.compute_verdict(findings), 'FAIL')

    def test_six_s3_fail(self):
        findings = [{'severity': 'S3'}] * 6
        self.assertEqual(review_check.compute_verdict(findings), 'FAIL')

    def test_five_s3_warn(self):
        findings = [{'severity': 'S3'}] * 5
        self.assertEqual(review_check.compute_verdict(findings), 'WARN')


class TestScanIntegration(unittest.TestCase):
    """scan() 集成：4 视角 + verdict。"""

    def test_good_text_passes(self):
        """完整好文本 → PASS 或 WARN（不 FAIL）。"""
        findings, counts, verdict = review_check.scan(GOOD_TEXT)
        self.assertNotEqual(verdict, 'FAIL', f'好文本不应 FAIL: {counts}')

    def test_ai_heavy_text_fails(self):
        """AI 味重的文本 → WARN 或 FAIL。"""
        findings, counts, verdict = review_check.scan(AI_HEAVY_TEXT)
        self.assertIn(verdict, ('WARN', 'FAIL'), f'AI 味重应 WARN/FAIL: {counts}')

    def test_findings_have_all_fields(self):
        """所有 finding 包含 6 个必填字段。"""
        findings, counts, verdict = review_check.scan(AI_HEAVY_TEXT)
        for f in findings:
            for field in ('severity', 'category', 'location', 'evidence', 'issue', 'fix'):
                self.assertIn(field, f, f'finding 缺字段 {field}: {f}')


class TestCliJson(unittest.TestCase):
    """CLI --json 输出 + ERR。"""

    def _run(self, text, *extra_args):
        fd, path = tempfile.mkstemp(suffix='.txt')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        try:
            out = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, 'review_check.py'),
                 path, '--json', *extra_args],
                capture_output=True, text=True, timeout=30)
            return json.loads(out.stdout), out.returncode
        finally:
            os.unlink(path)

    def test_json_output_format(self):
        data, rc = self._run(GOOD_TEXT)
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertIn('verdict', data[0])
        self.assertIn('findings', data[0])
        self.assertIn('severity_counts', data[0])
        self.assertIn('platform', data[0])
        self.assertIn('rubric', data[0])
        self.assertIn('platform', data[0]['perspectives'])
        self.assertEqual(rc, 0, 'advisory: FAIL 也 exit 0')

    def test_err_on_missing_file(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'review_check.py'),
             '/nonexistent/file.txt', '--json'],
            capture_output=True, text=True, timeout=10)
        data = json.loads(out.stdout)
        self.assertEqual(data[0]['verdict'], 'ERR')
        self.assertEqual(out.returncode, 0, 'advisory: ERR 也 exit 0')

    def test_platform_fanqie_json_output(self):
        data, rc = self._run(GOOD_TEXT, '--platform', 'fanqie')
        self.assertEqual(rc, 0)
        row = data[0]
        self.assertEqual(row['platform'], 'fanqie')
        self.assertIn('番茄短篇', row['rubric'])
        self.assertIn('platform', row['perspectives'])

    def test_platform_weak_opening_detected(self):
        weak = """###1. 开头
很多年前，我总觉得生活像一条安静的河。天气很好，云也很慢。
###2. 继续
他走在路上。
"""
        data, rc = self._run(weak, '--platform', 'fanqie')
        self.assertEqual(rc, 0)
        platform_findings = [f for f in data[0]['findings'] if f['category'] == 'platform']
        self.assertTrue(platform_findings, data[0])
        self.assertTrue(any(f['severity'] == 'S2' for f in platform_findings), platform_findings)

    def test_platform_from_setting_and_outline(self):
        fd1, setting = tempfile.mkstemp(suffix='.md')
        fd2, outline = tempfile.mkstemp(suffix='.md')
        with os.fdopen(fd1, 'w', encoding='utf-8') as f:
            f.write('- 目标平台：小程序短篇\n')
        with os.fdopen(fd2, 'w', encoding='utf-8') as f:
            f.write('- 付费点建议：第 2 节末卡"名单公开"。\n')
        try:
            data, rc = self._run(GOOD_TEXT, '--setting', setting, '--outline', outline)
            self.assertEqual(rc, 0)
            self.assertEqual(data[0]['platform'], 'miniapp')
            self.assertIn('小程序短篇', data[0]['rubric'])
        finally:
            os.unlink(setting)
            os.unlink(outline)

    def test_help_flag(self):
        out = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, 'review_check.py'), '--help'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0)
        self.assertIn('审查', out.stdout)


if __name__ == '__main__':
    unittest.main()
