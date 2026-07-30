#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_all.py 回归测试 —— 五件套综合 + 频向识别 + 标题公式推荐 + --json/--no-tone/--strict + 行动清单。

综合判定契约（scripts/check_all.py main()）：
  per-file: hard = (wc!=OK) or (audit==FAIL) or (section==FAIL);
            soft = audit NEED_FIX 或 opening/title/ending ∈ {MEDIUM,LOW} 或 review/deai soft
            verdict = FAIL if hard else (WARN if soft else PASS)
  overall:  任一 FAIL => FAIL；任一 WARN => WARN；全 PASS => PASS
  --no-tone: 跳过频向，tone='其他/未识别'，samples=[]
  --strict:  透传给 audit_check（软提醒升 FAIL）
词表同步须知见 references/INDEX.md §四（TONE_KEYWORDS/TONE_SAMPLE/TONE_TITLE_TEMPLATES）。

并含 task 8：11 篇真实样稿回归锚点（不误杀 = 不崩溃/频向正确/audit 不硬红线 FAIL）。
"""
import os
import sys
import json
import tempfile
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, 'scripts')
ASSETS = os.path.join(ROOT, 'assets')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import check_all

PY = sys.executable
CHECK_ALL = os.path.join(SCRIPTS, 'check_all.py')

# 干净填充句（无 HARD/SOFT 命中词，无 跟/和/与/同/被 前缀）
_FILLER = '他每天按时出门工作，认真对待每一件事。'


def _make_file(text):
    fd, path = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


def _run_checkall(args):
    out = subprocess.run([PY, CHECK_ALL, *args],
                         capture_output=True, text=True, timeout=90)
    return out


def _run_json(args):
    out = _run_checkall(args + ['--json', '--no-review', '--no-deai'])
    assert out.returncode == 0, f'check_all 异常: {out.stderr}'
    return json.loads(out.stdout)


def _pass_text():
    """构造一份六件套全 PASS 的成稿（字数 OK + 过审 PASS + 开场/标题/结尾 HIGH + 节级 OK）。"""
    # 首行兼标题+开场：「新娘跑了。」我翻出礼簿，亮出聊天记录。
    #   title: 新娘(PERP)+跑了(EXTREME)+翻(REVERSE) => HIGH
    #   opening: 冲突+证据+首句短+对话 => HIGH
    head = '「新娘跑了。」我翻出礼簿，亮出聊天记录。\n'
    # 每节 50 次 filler = 950 字含标点，在 800-1400 区间
    # 节末加 \n 确保 ###N. 在行首（SECTION_RE MULTILINE 匹配）
    sec = _FILLER * 50 + '\n'
    parts = []
    for i in range(1, 11):
        parts.append(f'###{i}.\n' + sec)
    body = ''.join(parts)
    body += '他们最终协议离婚，一切有了了结。'
    tail = '\n她换了一把新锁，转身走进风雪里。'
    return head + body + tail


def _sectioned_body(extra_mid='', n_sections=10):
    """带 ###N. 的正文主体，每节约 950 字（在 800-1400 内）。"""
    sec = _FILLER * 50 + '\n'
    parts = []
    for i in range(1, n_sections + 1):
        mid = extra_mid if i == 5 else ''
        parts.append(f'###{i}.\n' + mid + sec)
    return ''.join(parts)


def _warn_text():
    """软提醒（audit NEED_FIX）但无硬失败 + 字数 OK + 节级 OK => WARN。"""
    head = '「新娘跑了。」我翻出礼簿，亮出聊天记录。\n'
    body = _sectioned_body(extra_mid='我心中一惊。')  # 心中一惊 => SOFT
    body += '他们最终协议离婚，一切有了了结。'
    tail = '\n她换了一把新锁，转身走进风雪里。'
    return head + body + tail


def _fail_short_text():
    """字数 SHORT => 硬失败 => FAIL。"""
    return '「新娘跑了。」我翻出礼簿。\n短文。'


def _fail_audit_text():
    """audit HARD 命中 => FAIL（即使字数 OK、节级 OK）。"""
    head = '「新娘跑了。」我翻出礼簿，亮出聊天记录。\n'
    body = _sectioned_body(extra_mid='他们赤裸相对。')  # 赤裸 => HARD
    body += '他们最终协议离婚，一切有了了结。'
    tail = '\n她换了一把新锁，转身走进风雪里。'
    return head + body + tail


class TestDetectTone(unittest.TestCase):
    """detect_tone 频向识别（TONE_KEYWORDS + TONE_STRONG 加权）。"""

    def test_hunlian_betrayal(self):
        tone, cnt = check_all.detect_tone('老婆出轨了，婚礼上新娘跑了，我要离婚。')
        self.assertEqual(tone, '婚恋背叛')

    def test_chongsheng_revenge(self):
        # 重生类有 TONE_STRONG 加权 10x
        tone, cnt = check_all.detect_tone('我重生了，上一世她背叛我，这一世重活一世。')
        self.assertEqual(tone, '重生复仇')

    def test_nanpin_zuoju(self):
        tone, cnt = check_all.detect_tone('摊主做局坑人，一车烂菜逼我赔钱，这是套路。')
        self.assertEqual(tone, '男频做局')

    def test_nvpin_yuyun(self):
        tone, cnt = check_all.detect_tone('大婚当街退婚，红妆掉头，悔婚和离。')
        self.assertEqual(tone, '女频余韵')

    def test_qinmiquan_hemou(self):
        tone, cnt = check_all.detect_tone('她把我的痛当流量素材，拍成涨粉日记发上网。')
        self.assertEqual(tone, '亲密圈合谋')

    def test_shenfen_cuowei(self):
        tone, cnt = check_all.detect_tone('我脸盲，婚礼上认错人，身份错位整蛊。')
        self.assertEqual(tone, '身份错位整蛊')

    def test_jinshou_zhi_kuangwen(self):
        # 金手指爽文：弹幕/读心强信号 10x 加权
        tone, cnt = check_all.detect_tone('弹幕说未婚夫和继妹要毁我上岸路，我靠弹幕反杀。')
        self.assertEqual(tone, '金手指爽文')

    def test_duxin_jinshou(self):
        # 读心金手指
        tone, cnt = check_all.detect_tone('贵妃拿死婴换我皇儿，我靠读心让她诛九族！')
        self.assertEqual(tone, '金手指爽文')

    def test_jiaqianjin_tuanchong(self):
        # 假千金团宠：假千金/团宠强信号 10x 加权
        tone, cnt = check_all.detect_tone('别说我嫉妒假千金！被八个大佬舅舅团宠只想跟美人贴贴。')
        self.assertEqual(tone, '假千金团宠')

    def test_cijing_hujie(self):
        # 假千金雌竞变体
        tone, cnt = check_all.detect_tone('说我要和假千金雌竞？我可是护姐狂人！')
        self.assertEqual(tone, '假千金团宠')

    def test_unknown_tone(self):
        tone, cnt = check_all.detect_tone('今天天气真好，去公园散步。')
        self.assertEqual(tone, '其他/未识别')

    def test_strong_weight_beats_cross_keywords(self):
        # 「新娘/婚礼」属婚恋背叛词，但「重生」强信号 10x 加权应让重生复仇胜出
        tone, cnt = check_all.detect_tone('婚礼上新娘跑了，但我重生了，上一世的记忆回来了。')
        self.assertEqual(tone, '重生复仇')


class TestRecommendSamples(unittest.TestCase):
    """recommend_samples 返回样稿全路径。"""

    def test_known_tone_returns_paths(self):
        paths = check_all.recommend_samples('婚恋背叛')
        self.assertEqual(len(paths), 3)
        self.assertEqual(
            [os.path.basename(p) for p in paths],
            ['sample_婚礼翻礼簿.md', 'sample_退婚翻账册.md', 'sample_婚礼退婚冷静抽身.md'],
        )
        for p in paths:
            self.assertTrue(os.path.isabs(p))
            self.assertTrue(p.endswith('.md'))

    def test_unknown_tone_returns_empty(self):
        self.assertEqual(check_all.recommend_samples('其他/未识别'), [])

    def test_sample_files_actually_exist(self):
        for tone in ['婚恋背叛', '重生复仇', '男频做局', '女频余韵',
                     '亲密圈合谋', '身份错位整蛊',
                     '金手指爽文', '假千金团宠', '双男主']:
            with self.subTest(tone=tone):
                for p in check_all.recommend_samples(tone):
                    self.assertTrue(os.path.isfile(p), f'样稿不存在: {p}')


class TestVerdictLogic(unittest.TestCase):
    """综合 verdict：PASS / WARN / FAIL。"""

    def test_pass_all_high(self):
        path = _make_file(_pass_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['verdict'], 'PASS')
            self.assertEqual(r['wordcount'], 'OK')
            self.assertEqual(r['audit'], 'PASS')
            self.assertEqual(r['opening'], 'HIGH')
            self.assertEqual(r['title'], 'HIGH')
            self.assertEqual(r['ending'], 'HIGH')
            self.assertEqual(d['overall'], 'PASS')
        finally:
            os.unlink(path)

    def test_warn_soft_only(self):
        path = _make_file(_warn_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['verdict'], 'WARN')
            self.assertEqual(r['audit'], 'NEED_FIX')
            self.assertEqual(d['overall'], 'WARN')
        finally:
            os.unlink(path)

    def test_fail_short_wordcount(self):
        path = _make_file(_fail_short_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(r['wordcount'], 'SHORT')
            self.assertEqual(d['overall'], 'FAIL')
        finally:
            os.unlink(path)

    def test_fail_audit_hard(self):
        path = _make_file(_fail_audit_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(r['audit'], 'FAIL')
        finally:
            os.unlink(path)

    def test_strict_upgrades_warn_to_fail(self):
        # 同样的软提醒文本，--strict => audit FAIL => check_all FAIL
        path = _make_file(_warn_text())
        try:
            d = _run_json([path, '--strict'])
            r = d['files'][0]
            self.assertEqual(r['audit'], 'FAIL')
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(d['overall'], 'FAIL')
        finally:
            os.unlink(path)

    def test_custom_min_max_affects_verdict(self):
        # PASS 文本用超大 min => SHORT => FAIL
        path = _make_file(_pass_text())
        try:
            d = _run_json([path, '--min', '50000', '--max', '60000'])
            r = d['files'][0]
            self.assertEqual(r['wordcount'], 'SHORT')
            self.assertEqual(r['verdict'], 'FAIL')
        finally:
            os.unlink(path)


class TestNoToneFlag(unittest.TestCase):
    """--no-tone 跳过频向识别。"""

    def test_no_tone_skips_detection(self):
        path = _make_file(_pass_text())
        try:
            d = _run_json([path, '--no-tone'])
            r = d['files'][0]
            self.assertEqual(r['tone'], '其他/未识别')
            self.assertEqual(r['recommend_samples'], [])
        finally:
            os.unlink(path)

    def test_no_tone_still_has_verdict(self):
        path = _make_file(_pass_text())
        try:
            d = _run_json([path, '--no-tone'])
            self.assertEqual(d['files'][0]['verdict'], 'PASS')
        finally:
            os.unlink(path)


class TestToneAndTemplates(unittest.TestCase):
    """频向 + 标题公式/候选推荐输出。"""

    def test_tone_in_report(self):
        path = _make_file('老婆出轨了，婚礼上新娘跑了，我翻礼簿。' + _FILLER * 700)
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['tone'], '婚恋背叛')
            self.assertTrue(len(r['recommend_samples']) > 0)
        finally:
            os.unlink(path)

    def test_title_templates_present(self):
        path = _make_file('老婆出轨了，婚礼上新娘跑了，我翻礼簿。' + _FILLER * 700)
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertTrue(len(r['title_templates']) >= 1)
            joined = ''.join(r['title_templates'])
            self.assertIn('公式', joined)
        finally:
            os.unlink(path)

    def test_title_suggestion_in_actions_when_low(self):
        # 标题不够炸时，行动清单应含候选标题
        path = _make_file('今天天气真好。\n' + _FILLER * 700 +
                          '他们离婚了。她换了一把新锁，走进风雪。')
        try:
            d = _run_json([path])
            joined = ' '.join(d['actions'])
            self.assertIn('标题', joined)
            self.assertIn('《', joined)
        finally:
            os.unlink(path)


class TestActionsList(unittest.TestCase):
    """行动清单按问题类型生成。"""

    def test_short_action_has_delta(self):
        path = _make_file(_fail_short_text())
        try:
            d = _run_json([path])
            joined = ' '.join(d['actions'])
            self.assertIn('字数偏短', joined)
            self.assertIn('增补', joined)
        finally:
            os.unlink(path)

    def test_audit_fail_action(self):
        path = _make_file(_fail_audit_text())
        try:
            d = _run_json([path])
            joined = ' '.join(d['actions'])
            self.assertIn('过审不通过', joined)
        finally:
            os.unlink(path)

    def test_pass_has_no_critical_actions(self):
        path = _make_file(_pass_text())
        try:
            d = _run_json([path])
            # PASS 文本行动清单不含 字数偏短/过审不通过/不够炸 等问题项
            joined = ' '.join(d['actions'])
            self.assertNotIn('字数偏短', joined)
            self.assertNotIn('过审不通过', joined)
            self.assertNotIn('不够炸', joined)
        finally:
            os.unlink(path)

    def test_tone_recommendation_in_actions(self):
        path = _make_file('老婆出轨了，婚礼上新娘跑了，我翻礼簿。' + _FILLER * 700)
        try:
            d = _run_json([path])
            joined = ' '.join(d['actions'])
            self.assertIn('频向', joined)
            self.assertIn('对标', joined)
        finally:
            os.unlink(path)


class TestCLIOutput(unittest.TestCase):
    """CLI 输出格式与退出码。"""

    def test_plain_output_has_header(self):
        path = _make_file(_pass_text())
        try:
            out = _run_checkall([path])
            self.assertIn('交付前统一复测', out.stdout)
            self.assertIn('综合判定', out.stdout)
            self.assertIn('PASS', out.stdout)
        finally:
            os.unlink(path)

    def test_plain_output_five_dimensions(self):
        path = _make_file(_pass_text())
        try:
            out = _run_checkall([path])
            self.assertIn('字数', out.stdout)
            self.assertIn('过审', out.stdout)
            self.assertIn('开场', out.stdout)
            self.assertIn('标题', out.stdout)
            self.assertIn('结尾', out.stdout)
            self.assertIn('节级', out.stdout)
        finally:
            os.unlink(path)

    def test_exit_code_zero_even_when_fail(self):
        path = _make_file(_fail_short_text())
        try:
            out = _run_checkall([path])
            self.assertEqual(out.returncode, 0)
        finally:
            os.unlink(path)

    def test_multiple_files(self):
        p1 = _make_file(_pass_text())
        p2 = _make_file(_fail_short_text())
        try:
            d = _run_json([p1, p2])
            self.assertEqual(len(d['files']), 2)
            self.assertEqual(d['overall'], 'FAIL')  # p2 FAIL => overall FAIL
        finally:
            os.unlink(p1)
            os.unlink(p2)


# ---------- task 8：真实样稿回归锚点 ----------
EXPECTED_TONES = {
    'sample_婚礼翻礼簿.md': '婚恋背叛',
    'sample_退婚翻账册.md': '女频余韵',
    'sample_高铁重生撕绿茶.md': '重生复仇',
    'sample_一车烂菜做局反杀.md': '男频做局',
    'sample_大婚当街退婚.md': '女频余韵',
    'sample_亲密圈合谋流量背叛.md': '亲密圈合谋',
    'sample_身份错位婚礼整蛊.md': '身份错位整蛊',
    'sample_弹幕反杀绿茶.md': '金手指爽文',
    'sample_假千金团宠反杀.md': '假千金团宠',
    'sample_婚礼退婚冷静抽身.md': '婚恋背叛',
    'sample_双男主白眼狼反水.md': '双男主',
}


class TestSampleRegression(unittest.TestCase):
    """11 篇样稿锚点回归：不误杀（不崩溃 / 频向正确 / audit 不硬红线 FAIL）。

    样稿是切片（非完整成稿），字数 SHORT 属预期，不算误杀；
    误杀特指：脚本崩溃、audit 硬红线 FAIL、频向识别为「其他/未识别」。
    """

    def test_all_samples_run_without_crash(self):
        for name in EXPECTED_TONES:
            with self.subTest(sample=name):
                path = os.path.join(ASSETS, name)
                out = _run_checkall([path])
                self.assertEqual(out.returncode, 0, f'{name} 崩溃: {out.stderr}')

    def test_all_samples_tone_correct(self):
        for name, expected in EXPECTED_TONES.items():
            with self.subTest(sample=name):
                path = os.path.join(ASSETS, name)
                d = _run_json([path])
                self.assertEqual(d['files'][0]['tone'], expected,
                                 f'{name} 频向识别错误')

    def test_no_sample_audit_hard_fail(self):
        """样稿不应触发过审硬红线（audit 必须 PASS，非 FAIL）。"""
        for name in EXPECTED_TONES:
            with self.subTest(sample=name):
                path = os.path.join(ASSETS, name)
                d = _run_json([path])
                self.assertNotEqual(d['files'][0]['audit'], 'FAIL',
                                    f'{name} 误触发过审硬红线')

    def test_samples_recommend_correct_samples(self):
        for name, expected in EXPECTED_TONES.items():
            with self.subTest(sample=name):
                path = os.path.join(ASSETS, name)
                d = _run_json([path])
                r = d['files'][0]
                # 推荐样稿应与该频向 TONE_SAMPLE 映射一致
                expected_samples = check_all.TONE_SAMPLE.get(expected, [])
                self.assertEqual(r['recommend_samples'], expected_samples)

    def test_sample_title_templates_match_tone(self):
        for name, expected in EXPECTED_TONES.items():
            with self.subTest(sample=name):
                path = os.path.join(ASSETS, name)
                d = _run_json([path])
                r = d['files'][0]
                self.assertEqual(r['title_templates'],
                                 check_all.TONE_TITLE_TEMPLATES.get(expected, []))


class TestErrorHandling(unittest.TestCase):
    """ERR 路径：不存在文件综合 FAIL / 空文件 SHORT FAIL / 混搭 / read_text 兜底。

    契约（scripts/check_all.py main() + read_text()）：
      - read_text(fp) 失败返回 ''（A1 修复关键函数）
      - 不存在文件 => 各子脚本 JSON 返回 ERR（title_check 例外返回 LOW）
        => wc_status='ERR' => hard=True => verdict='FAIL'
      - read_text 返回 '' => detect_tone('') => '其他/未识别'
      - 空文件 => wordcount SHORT => hard=True => FAIL
      - 混搭（好+坏）=> overall='FAIL'
    """

    def test_nonexistent_file_fail_with_err_dimensions(self):
        """不存在文件 => 各维度 ERR（title 为 LOW 回退）, verdict=FAIL, overall=FAIL。"""
        d = _run_json(['/nonexistent/NoSuchFile_checkall.txt'])
        r = d['files'][0]
        # wordcount/audit/opening/ending 子脚本各自 JSON 返回 ERR
        self.assertEqual(r['wordcount'], 'ERR')
        self.assertEqual(r['audit'], 'ERR')
        self.assertEqual(r['opening'], 'ERR')
        self.assertEqual(r['ending'], 'ERR')
        # section_check 也返回 ERR
        self.assertEqual(r['section'], 'ERR')
        # title_check 例外：extract_title 回退为路径字符串 => rate => LOW
        self.assertEqual(r['title'], 'LOW')
        # hard = (wc != OK) => True => FAIL
        self.assertEqual(r['verdict'], 'FAIL')
        self.assertEqual(d['overall'], 'FAIL')

    def test_nonexistent_file_tone_unknown(self):
        """不存在文件 => read_text 返回 '' => detect_tone('') => '其他/未识别'。"""
        d = _run_json(['/nonexistent/NoSuchFile_checkall_tone.txt'])
        r = d['files'][0]
        self.assertEqual(r['tone'], '其他/未识别')
        self.assertEqual(r['recommend_samples'], [])

    def test_empty_file_short_fail(self):
        """空文件 => wordcount count_chars('')=0 => SHORT => hard => FAIL。"""
        path = _make_file('')
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['wordcount'], 'SHORT')
            self.assertEqual(r['audit'], 'PASS')  # 空文本无命中
            self.assertEqual(r['verdict'], 'FAIL')
            self.assertEqual(d['overall'], 'FAIL')
        finally:
            os.unlink(path)

    def test_mixed_good_and_bad_file(self):
        """一个好文件 + 一个不存在文件 => overall=FAIL，好文件仍有结果。"""
        good = _make_file(_pass_text())
        try:
            d = _run_json([good, '/nonexistent/NoSuchFile_checkall_mixed.txt'])
            self.assertEqual(len(d['files']), 2)
            # 好文件 PASS
            self.assertEqual(d['files'][0]['verdict'], 'PASS')
            # 坏文件 FAIL
            self.assertEqual(d['files'][1]['verdict'], 'FAIL')
            # overall FAIL
            self.assertEqual(d['overall'], 'FAIL')
        finally:
            os.unlink(good)

    def test_read_text_nonexistent_returns_empty(self):
        """read_text() 对不存在文件返回 ''（A1 修复核心函数）。"""
        self.assertEqual(check_all.read_text('/nonexistent/NoSuchFile_readtext.txt'), '')

    def test_read_text_directory_returns_empty(self):
        """read_text() 对目录路径返回 ''（IsADirectoryError 被吞）。"""
        d = tempfile.mkdtemp()
        try:
            self.assertEqual(check_all.read_text(d), '')
        finally:
            os.rmdir(d)


class TestSectionDimension(unittest.TestCase):
    """节级字数维度（第 6 维）测试：section FAIL 升 hard FAIL。"""

    def test_section_field_in_report(self):
        """check_all JSON 报告含 section 字段。"""
        path = _make_file(_pass_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertIn('section', r)
            self.assertEqual(r['section'], 'OK')
        finally:
            os.unlink(path)

    def test_section_fail_is_hard_fail(self):
        """无 ###N. 标记 => section FAIL => hard => verdict FAIL。"""
        head = '「新娘跑了。」我翻出礼簿，亮出聊天记录。\n'
        body = (_FILLER * 500) + '他们最终协议离婚，一切有了了结。'
        tail = '\n她换了一把新锁，转身走进风雪里。'
        path = _make_file(head + body + tail)
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['section'], 'FAIL')
            self.assertEqual(r['wordcount'], 'OK')
            self.assertEqual(r['audit'], 'PASS')
            self.assertEqual(r['verdict'], 'FAIL')  # hard
            self.assertEqual(d['overall'], 'FAIL')
        finally:
            os.unlink(path)

    def test_section_fail_with_short_stays_fail(self):
        """字数 SHORT + section FAIL => 仍 FAIL。"""
        path = _make_file(_fail_short_text())
        try:
            d = _run_json([path])
            r = d['files'][0]
            self.assertEqual(r['section'], 'FAIL')
            self.assertEqual(r['wordcount'], 'SHORT')
            self.assertEqual(r['verdict'], 'FAIL')
        finally:
            os.unlink(path)

    def test_section_action_in_list(self):
        """无 ###N. 标记时行动清单含节级 FAIL 提示。"""
        head = '「新娘跑了。」我翻出礼簿，亮出聊天记录。\n'
        body = (_FILLER * 500) + '他们最终协议离婚，一切有了了结。'
        tail = '\n她换了一把新锁，转身走进风雪里。'
        path = _make_file(head + body + tail)
        try:
            d = _run_json([path])
            joined = ' '.join(d['actions'])
            self.assertIn('节', joined)
            self.assertIn('FAIL', joined)
        finally:
            os.unlink(path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
