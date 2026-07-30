#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""process_guard.py 回归：章数/节字数/缩水话术/幻觉路径/摘录真伪/对话断钩/检索绑定。"""
import json
import os
import re
import shutil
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

import process_guard

PY = sys.executable
GUARD = os.path.join(SCRIPTS, "process_guard.py")
CHAIKU = Path(ROOT) / "references" / "chaiku"


def _real_chaiku_and_excerpt():
    """返回 (目录名, 可在原文中命中的摘录)。"""
    prefer = [
        "妻子的第二个手机_副本",
        "喜新厌旧要离婚？巧了，我也一样_副本",
        "从此不再为他点灯_副本",
    ]
    names = prefer + [p.name for p in sorted(CHAIKU.iterdir()) if p.is_dir()]
    seen = set()
    for name in names:
        if name in seen or not name.endswith("_副本"):
            continue
        seen.add(name)
        p = CHAIKU / name
        if not p.is_dir():
            continue
        corp = process_guard.load_chaiku_corpus(Path(ROOT), name)
        corp_n = process_guard.normalize_for_search(corp)
        for m in re.finditer(r"[\u4e00-\u9fff]{12,36}", corp[500:8000] if len(corp) > 8000 else corp):
            s = m.group(0)
            if any(b in s for b in ("网址", "QQ", "http", "章节", "作者")):
                continue
            if process_guard.normalize_for_search(s) in corp_n:
                return name, s
    return None, None


# 黄金夹具场景池：章间名词/动作/钩子全互异，避免 degeneration 复读与 deai 排比重度
_PLACES = [
    "走廊尽头", "客厅沙发旁", "公司茶水间", "酒店走廊", "派出所窗口前",
    "律师事务所会客室", "老家祠堂台阶", "婚礼宴会厅后门", "地库B2车位", "机场安检口",
]
_WHOS = [
    "她", "他", "上司老陈", "闺蜜小雅", "值班民警",
    "律师周洁", "婆婆", "新娘苏曼", "情夫", "前男友",
]
_OBJS = [
    "文件袋", "红木礼簿", "合同复印件", "房卡套", "笔录单",
    "离婚协议草稿", "旧账本", "红包袋", "车钥匙串", "登机牌夹",
]
_PROOFS = [
    "转账截图", "微信备份", "监控U盘", "聊天记录打印件", "银行卡流水",
    "录音文件", "旧照片背面字迹", "礼金名单", "行车记录仪片段", "行李条拍照",
]
_HOOKS = [
    "手机突然震动！", "门铃急促连响三下！", "电梯门叮地开了！", "门外脚步声逼近！",
    "窗口叫到了我的号！", "助理推门说有突发！", "香炉火星跳了一下！", "司仪话筒砸到地上！",
    "地库感应灯全亮了！", "广播开始催登机！",
]
_SMELLS = [
    "烟味和消毒水", "香水混着酒气", "咖啡渣与墨水", "地毯霉味", "打印纸的味道",
    "檀香和灰尘", "酒席油烟", "机油与冷风", "候机厅冷气", "雨水打湿泥土",
]
_ACTIONS = [
    "签字画押", "拉黑备注", "当众摊开证据", "把U盘拍在桌上", "把协议推过去",
    "按下录音确认键", "撕开信封取出单据", "把名单拍照存云", "锁上车门不回头", "把登机牌折进钱包",
]
_VERBS = ["攥紧", "按住", "摊开", "拍上", "塞进", "夹好", "折起", "锁进", "扔进", "收好"]


def _sec(idx, n_sections=10, hook=None):
    """构造一节：够字数 + 多段落 + ≥3 对话 + 证据词 + 断钩 + 章间去重（可过 deai/degen/flavor）。"""
    i = (idx - 1) % len(_PLACES)
    place, who, obj, proof = _PLACES[i], _WHOS[i], _OBJS[i], _PROOFS[i]
    smell, act, verb = _SMELLS[i], _ACTIONS[i], _VERBS[i]
    hook = hook or _HOOKS[i]
    # 每行嵌入 idx + 场景专名；避免连续行首 4 字相同（deai 排比检测）
    lines = [
        f"第{idx}幕我站在{place}，手指{verb}{obj}的边角。",
        f"{who}抬眼：「第{idx}回了，你还要装？」",
        f"台面上是{proof}，烟灰缸压住纸角。",
        f"「别再跟我打太极。」我对{who}说，声线平得像刀背。",
        f"{who}冷笑：「就凭这些你也想{act}？」",
        f"相册第{idx}张被放大：「名字、时间、金额，一项都不缺。」",
        f"车灯从{place}玻璃上扫过，第{idx}声喇叭刺得耳膜发麻。",
        f"「{proof}里有你的指纹。」屏幕转向{who}。",
        f"{who}脸色发白：「你从哪翻出来的{proof}？」",
        f"包里重新塞回{obj}：「从你以为我看不见的夹层。」",
        f"空气里是{smell}，数到第{idx}次呼吸仍没让步。",
        f"有人拖箱子经过{place}，轮子碾过第{idx}块地砖。",
        f"腕表跳到第{idx}分钟，开口：「现在二选一。」",
        f"「{act}，或者材料发到相关群。」对{who}说完退半步。",
        f"{who}的手指碰到{obj}，又像烫到手似的缩回。",
        f"口袋备用机震了：新的{proof}条目第{idx}条进来了。",
        f"没有回头看{who}，只把第{idx}页纸按平。",
        f"风从门缝挤进{place}，吹起{proof}的一角。",
        f"那串第{idx}组数字被盯紧，心跳反而稳了。",
        f"「最后问{who}：还演吗？」",
        f"{who}喉咙动了动，没出声，只盯着{obj}。",
        f"文件夹夹住{obj}，拉链拉到顶格第{idx}齿。",
        f"远处闷响一声，像第{idx}扇门被摔上。",
        f"第{idx}次确认录音绿点还在，准备摊开下一层{proof}。",
        f"秒针跨过第{idx}格，时间不再站在他们那边。",
        f"{place}的灯闪了第{idx}下，眯眼适应。",
        f"「够了。」对{who}说完第{idx}句，更像对自己说。",
    ]
    if idx == n_sections:
        lines += [
            "离婚协议最后一栏填完，签字画押，笔尖在纸上顿了两下。",
            "备注改成「已切割」，头像拉黑，群聊退得干干净净。",
            f"走出{place}时没回头，{obj}扔进垃圾桶上沿。",
            f"雨丝斜过来，撑开伞，步子越走越稳。身后的门重重合上！",
        ]
    else:
        lines.append(f"可还没迈出两步。{hook}")

    body = "\n".join(lines)
    # 补字：句首轮换，杜绝连续同首 4 字
    pads = [
        f"侧身时摸到包里的{obj}，又瞥一眼{proof}时间戳。",
        f"楼道灯再亮半格，第{idx}次核对手机相册。",
        f"{who}的影子被拉得很长，地板反着冷光。",
        f"袖口往上推，表盘裂纹映出第{idx}道痕。",
        f"消毒水混着{smell}，让人清醒得发疼。",
        f"地砖缝数到第{idx}条时停住，不再解释。",
        f"备用机又震一下，{proof}多了一条批注。",
        f"电梯井传来金属摩擦，像倒计时第{idx}拍。",
    ]
    k = 0
    while process_guard.count_chars_with_punct(body) < 920:
        body += "\n" + pads[k % len(pads)] + f"（{idx}-{k}）"
        k += 1
        if k > 40:
            break
    while process_guard.count_chars_with_punct(body) > 1350:
        body = "\n".join(body.split("\n")[:-1])
    return body


def _body(n_sections=10):
    parts = []
    for i in range(1, n_sections + 1):
        parts.append(f"###{i}.\n" + _sec(i, n_sections=n_sections) + "\n")
    text = "".join(parts)
    # 总字数补足：句首轮换，避免 deai 连续同首 4 字排比重度
    pads_global = [
        "相册里还躺着没展开的照片与转账备注。",
        "备用机振动一下，又多了一条未读。",
        "风把窗缝里的纸页掀起一角。",
        "楼道感应灯灭了又亮。",
        "电梯数字停在某一层不动。",
        "口袋里的钥匙串轻响一声。",
        "远处有人喊了半句又吞回去。",
        "雨点开始砸在铁皮雨棚上。",
    ]
    pad_n = 0
    while process_guard.count_chars(text) < 8100:
        base = pads_global[pad_n % len(pads_global)].rstrip("。")
        text += f"\n{base}，第{pad_n}次总补核验，手机忽然震动！"
        pad_n += 1
        if pad_n > 40:
            break
    return text


def _setting(name):
    return f"""# 设定
## 基本信息
- 标题：测
- 类型：测
- 目标平台：小程序短篇
## 一句话梗概
测
## 主要人物
测
## 核心反转
- 表层反转：背叛另有合谋。
## 关键物件
- 手机：证据链入口。
- 礼簿：公开清算道具。
## 资料库引用
### A 主对标
1. `chaiku/{name}/` — 用处：测（已读：原文）
"""


def _retrieve_json(name, extra=None):
    names = [name] + (extra or [])
    return {
        "tags": ["婚恋", "证据"],
        "selected_names": names,
        "selected": [{"name": n, "score": 10, "path": f"references/chaiku/{n}/"} for n in names],
    }


def _checkpoint(name, excerpt, retrieve_name=None):
    rn = retrieve_name or name
    payload = json.dumps(_retrieve_json(rn, [name] if rn != name else None), ensure_ascii=False, indent=2)
    # 保证 name 一定在 selected_names 里
    data = _retrieve_json(name)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    return f"""# 过程检查点
## 1. 需求标签
- 重生
- 婚姻背叛
## 2. 检索证据
- 命令：python3 scripts/chaiku_retrieve.py --tags 婚恋,证据 --json
```json
{payload}
```
## 3. 资料库引用摘录
### A1 路径：`references/chaiku/{name}/`
- 已读文件：原文
- 原文摘录：「{excerpt}」
- 本篇学什么：证据阶梯
## 4. 分章计划
| 1 | 首章 |
| 2 | 快爽 |
| 3 | 快爽 |
| 4 | 强反转 |
| 5 | 快爽 |
| 6 | 强反转 |
| 7 | 快爽 |
| 8 | 强反转 |
| 9 | 快爽 |
| 10 | 余韵清算 |
## 5. 逐章完成记录
| 章 | OK |
## 6. 终检
- process_guard
"""



def _local_setting(name, path):
    return f"""# 设定
## 基本信息
- 标题：测
- 类型：本地对标测试
- 目标平台：小程序短篇
## 一句话梗概
测
## 主要人物
测
## 核心反转
- 表层反转：背叛另有合谋。
## 关键物件
- 手机：证据链入口。
- 礼簿：公开清算道具。
## 资料库引用
### A 主对标
1. `local://{name}/` — 本地路径：`{path}` — 用处：测（已读：本地拆文档）
"""


def _local_checkpoint(name, path, excerpt):
    payload = json.dumps({
        "source_mode": "local",
        "tags": ["婚礼", "证据"],
        "selected_names": [name],
        "selected": [{
            "name": name,
            "source_type": "local",
            "format": "single_file",
            "path": str(path),
            "abs_path": str(path),
            "score": 18,
        }],
    }, ensure_ascii=False, indent=2)
    return f"""# 过程检查点
## 1. 需求标签
- 婚礼
- 证据
## 2. 检索证据
```json
{payload}
```
## 3. 资料库引用摘录
### A1 路径：`local://{name}/`
- 已读文件：本地拆文档
- 原文摘录：「{excerpt}」
- 本篇学什么：证据阶梯
## 4. 分章计划
| 1 | a |
| 2 | b |
| 3 | c |
| 4 | d |
| 5 | e |
| 6 | f |
| 7 | g |
| 8 | h |
| 9 | i |
| 10 | j |
## 5. 逐章完成记录
| 1 | OK |
## 6. 终检
- process_guard
"""


class TestProcessGuardCore(unittest.TestCase):
    def test_pass_minimal(self):
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        body = _body(10)
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "PASS", r["actions"])

    def test_fail_few_chapters(self):
        name, ex = _real_chaiku_and_excerpt()
        body = _body(5)
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 1000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("章数不足" in a for a in r["actions"]))

    def test_fail_lazy_phrase(self):
        name, ex = _real_chaiku_and_excerpt()
        body = _body(10) + "因篇幅有限，后面略写。\n"
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("缩水" in a or "篇幅" in a for a in r["actions"]))

    def test_fail_fake_chaiku(self):
        body = _body(10)
        setting = _setting("根本不存在的书名_副本")
        r = process_guard.run_guard(
            body, setting, "", Path(ROOT), False, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("幻觉" in a for a in r["actions"]))

    def test_fail_fake_excerpt(self):
        name, _ = _real_chaiku_and_excerpt()
        body = _body(10)
        fake = "这是一段完全编造绝不可能出现在原书里的摘录句式啊"
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, fake), Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("摘录" in a or "假" in a for a in r["actions"]))

    def test_fail_no_dialogue(self):
        name, ex = _real_chaiku_and_excerpt()
        parts = []
        for i in range(1, 11):
            parts.append(f"###{i}.\n" + ("他走进房间看手机。" * 80) + "门忽然响了！\n")
        body = "".join(parts)
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("对话" in a for a in r["actions"]))

    def test_fail_short_section(self):
        name, ex = _real_chaiku_and_excerpt()
        body = "###1.\n「你说什么？」短。\n" + "".join(
            f"###{i}.\n" + _sec(i) + "\n" for i in range(2, 11)
        )
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 1000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("偏短" in a for a in r["actions"]))

    def test_fail_missing_retrieve(self):
        name, ex = _real_chaiku_and_excerpt()
        body = _body(10)
        cp = f"""# 过程检查点
## 1. 需求标签
- 测
## 2. 检索证据
- 口头说已检索
## 3. 资料库引用摘录
### A1 路径：`references/chaiku/{name}/`
- 已读文件：原文
- 原文摘录：「{ex}」
- 本篇学什么：测
## 4. 分章计划
| 1 | a |
| 2 | b |
| 3 | c |
| 4 | d |
| 5 | e |
| 6 | f |
| 7 | g |
| 8 | h |
| 9 | i |
| 10 | j |
## 5. 逐章完成记录
| 章 | OK |
## 6. 终检
- x
"""
        r = process_guard.run_guard(
            body, _setting(name), cp, Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("chaiku_retrieve" in a for a in r["actions"]))

    def test_fail_retrieve_not_bound(self):
        name, ex = _real_chaiku_and_excerpt()
        # 检索结果故意用另一本存在的书
        other = None
        for p in sorted(CHAIKU.iterdir()):
            if p.is_dir() and p.name.endswith("_副本") and p.name != name:
                other = p.name
                break
        self.assertIsNotNone(other)
        body = _body(10)
        data = {
            "tags": ["测"],
            "selected_names": [other],
            "selected": [{"name": other, "score": 1}],
        }
        payload = json.dumps(data, ensure_ascii=False)
        cp = f"""# 过程检查点
## 1. 需求标签
- 测
## 2. 检索证据
```json
{payload}
```
## 3. 资料库引用摘录
### A1 路径：`references/chaiku/{name}/`
- 已读：原文
- 原文摘录：「{ex}」
- 本篇学什么：测
## 4. 分章计划
| 1 | a |
| 2 | b |
| 3 | c |
| 4 | d |
| 5 | e |
| 6 | f |
| 7 | g |
| 8 | h |
| 9 | i |
| 10 | j |
## 5. 逐章完成记录
| 1 | OK |
## 6. 终检
- x
"""
        r = process_guard.run_guard(
            body, _setting(name), cp, Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("未命中" in a or "selected_names" in a for a in r["actions"]))

    def test_local_benchmark_passes(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            excerpt = "婚礼那天他把礼簿放在桌上"
            f.write((excerpt + "，手机截图和转账记录排成一列，所有人都看见证据。") * 30)
            path = Path(f.name).resolve()
        try:
            name = "本地_婚礼翻礼簿_a1b2c3_副本"
            r = process_guard.run_guard(
                _body(10), _local_setting(name, path), _local_checkpoint(name, path, excerpt),
                Path(ROOT), True, 10, 800, 1400, 8000, 30000
            )
            self.assertEqual(r["verdict"], "PASS", r["actions"])
            self.assertIn(name, r["details"]["retrieve_binding"]["intersection"])
        finally:
            path.unlink(missing_ok=True)

    def test_local_benchmark_missing_abs_path_fails(self):
        path = Path("/tmp/nonexistent-local-benchmark.md")
        name = "本地_缺路径_a1b2c3_副本"
        cp = _local_checkpoint(name, path, "这是一段足够长的中文摘录")
        cp = cp.replace(f'"abs_path": "{path}"', '"abs_path": ""')
        r = process_guard.run_guard(
            _body(10), _local_setting(name, path), cp, Path(ROOT), True, 10, 800, 1400, 8000, 30000
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("abs_path" in a or "本地路径" in a for a in r["actions"]), r["actions"])

    def test_local_benchmark_fake_excerpt_fails(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            f.write("婚礼那天他把礼簿放在桌上，手机截图和转账记录排成一列。" * 30)
            path = Path(f.name).resolve()
        try:
            name = "本地_婚礼翻礼簿_a1b2c3_副本"
            r = process_guard.run_guard(
                _body(10), _local_setting(name, path), _local_checkpoint(name, path, "这是一段本地文件里完全没有的假摘录"),
                Path(ROOT), True, 10, 800, 1400, 8000, 30000
            )
            self.assertEqual(r["verdict"], "FAIL")
            self.assertTrue(any("摘录" in a or "假" in a for a in r["actions"]), r["actions"])
        finally:
            path.unlink(missing_ok=True)


class TestProcessGuardContinuity(unittest.TestCase):
    def _delivery(self, name, ex, progress=None, checkpoint_extra=''):
        d = Path(tempfile.mkdtemp())
        Path(d, "正文.md").write_text(_body(10), encoding="utf-8")
        Path(d, "设定.md").write_text(_setting(name), encoding="utf-8")
        Path(d, "小节大纲.md").write_text("# 大纲\n## 整体结构\n" + "\n".join(f"###{i}. 节\n功能：导语 + 爆点。\n内容：证据推进。\n情绪：冷怒。\n钩子：手机忽然震动！" if i == 1 else f"###{i}. 节\n功能：推进。\n内容：证据推进。\n情绪：冷怒。\n钩子：手机忽然震动！" for i in range(1, 11)), encoding="utf-8")
        Path(d, "过程检查点.md").write_text(_checkpoint(name, ex) + checkpoint_extra, encoding="utf-8")
        if progress is not None:
            Path(d, "progress.json").write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8")
        return d

    def test_progress_missing_chapters_fail(self):
        name, ex = _real_chaiku_and_excerpt()
        progress = {"planned_chapters": 10, "completed_chapters": list(range(1, 9)), "retrieve_names": [name], "phase": "writing"}
        d = self._delivery(name, ex, progress=progress)
        try:
            out = subprocess.run([PY, GUARD, "--delivery", str(d), "--skill-root", ROOT, "--json"], capture_output=True, text=True, timeout=90)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
            self.assertTrue(any("progress.json 未完成章节" in a for a in data["actions"]), data["actions"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_progress_complete_pass_and_readonly(self):
        name, ex = _real_chaiku_and_excerpt()
        progress = {"planned_chapters": 10, "completed_chapters": list(range(1, 11)), "retrieve_names": [name], "phase": "gate", "chapter_meta": {str(i): {"status": "done"} for i in range(1, 11)}}
        d = self._delivery(name, ex, progress=progress)
        before = Path(d, "progress.json").read_text(encoding="utf-8")
        try:
            out = subprocess.run([PY, GUARD, "--delivery", str(d), "--skill-root", ROOT, "--json"], capture_output=True, text=True, timeout=90)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS", data.get("actions"))
            after = Path(d, "progress.json").read_text(encoding="utf-8")
            self.assertEqual(after, before)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_open_foreshadowing_fail(self):
        name, ex = _real_chaiku_and_excerpt()
        extra = """
## 8. 伏笔追踪表
| 伏笔 | 首次出现 | 读者疑问 | 回收章节 | 回收句 | 状态 |
|---|---|---|---|---|---|
| 备用手机密码 | 第 1 节 | 谁设置的 | - | - | open |
"""
        r = process_guard.run_guard(_body(10), _setting(name), _checkpoint(name, ex) + extra, Path(ROOT), True, 10, 800, 1400, 8000, 30000)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("伏笔仍为 open" in a for a in r["actions"]))

    def test_no_structured_foreshadowing_no_false_positive(self):
        name, ex = _real_chaiku_and_excerpt()
        r = process_guard.run_guard(_body(10), _setting(name), _checkpoint(name, ex), Path(ROOT), True, 10, 800, 1400, 8000, 30000)
        self.assertEqual(r["verdict"], "PASS", r["actions"])


class TestProcessGuardPlan(unittest.TestCase):
    def test_plan_chapter_mismatch_fail(self):
        """用户选题 plan=12 但正文 10 章 → FAIL。"""
        name, ex = _real_chaiku_and_excerpt()
        body = _body(10)
        plan = {"chapters": 12, "target_chars": 12000, "source": "test"}
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True,
            10, 800, 1400, 8000, 30000, plan=plan,
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("选题计划" in a or "12" in a for a in r["actions"]), r["actions"])

    def test_section_numbers_must_be_contiguous(self):
        name, ex = _real_chaiku_and_excerpt()
        # 跳过 ###2.
        parts = [f"###1.\n" + _sec(1) + "\n"]
        for i in range(3, 12):
            parts.append(f"###{i}.\n" + _sec(i) + "\n")
        body = "".join(parts)
        while process_guard.count_chars(body) < 8100:
            body += "\n补字数手机证据。"
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True,
            10, 800, 1400, 8000, 30000, plan=None,
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("不连续" in a for a in r["actions"]), r["actions"])

    def test_plan_match_pass(self):
        name, ex = _real_chaiku_and_excerpt()
        body = _body(10)
        # 目标字数贴近正文 CJK，85%–115% 可过
        cjk = process_guard.count_chars(body)
        plan = {"chapters": 10, "target_chars": max(8000, cjk), "source": "test"}
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True,
            10, 800, 1400, 8000, 30000, plan=plan,
        )
        self.assertEqual(r["verdict"], "PASS", r["actions"])

    def test_plan_chars_too_low_fail(self):
        name, ex = _real_chaiku_and_excerpt()
        body = _body(10)
        plan = {"chapters": 10, "target_chars": 20000, "source": "test"}  # 正文约 8k+ 远低于 85%*20000
        r = process_guard.run_guard(
            body, _setting(name), _checkpoint(name, ex), Path(ROOT), True,
            10, 800, 1400, 8000, 30000, plan=plan,
        )
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("低于选题目标" in a or "85%" in a for a in r["actions"]), r["actions"])


class TestProcessGuardCLI(unittest.TestCase):
    def test_cli_json(self):
        name, ex = _real_chaiku_and_excerpt()
        self.assertIsNotNone(name)
        d = tempfile.mkdtemp()
        try:
            Path(d, "正文.md").write_text(_body(10), encoding="utf-8")
            Path(d, "设定.md").write_text(_setting(name), encoding="utf-8")
            Path(d, "过程检查点.md").write_text(_checkpoint(name, ex), encoding="utf-8")
            # 无 用户选题.json → 不强制 plan 对齐
            out = subprocess.run(
                [
                    PY, GUARD, "--delivery", d, "--skill-root", ROOT, "--json",
                    "--min", "8000", "--max", "30000",
                ],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 0, out.stderr)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "PASS", data.get("actions"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_plan_file_enforced(self):
        name, ex = _real_chaiku_and_excerpt()
        d = tempfile.mkdtemp()
        try:
            Path(d, "正文.md").write_text(_body(10), encoding="utf-8")
            Path(d, "设定.md").write_text(_setting(name), encoding="utf-8")
            Path(d, "过程检查点.md").write_text(_checkpoint(name, ex), encoding="utf-8")
            Path(d, "用户选题.json").write_text(
                json.dumps({"chapters": 14, "target_chars": 14000, "plan": {"chapters": 14, "target_chars": 14000}},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            out = subprocess.run(
                [PY, GUARD, "--delivery", d, "--skill-root", ROOT, "--json", "--strict"],
                capture_output=True, text=True, timeout=60,
            )
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
            self.assertEqual(out.returncode, 1)
            self.assertTrue(any("14" in a for a in data.get("actions", [])))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_strict_exit(self):
        d = tempfile.mkdtemp()
        try:
            Path(d, "正文.md").write_text("###1.\n短\n", encoding="utf-8")
            out = subprocess.run(
                [PY, GUARD, "--delivery", d, "--skill-root", ROOT, "--json", "--strict",
                 "--no-checkpoint"],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(out.returncode, 1, out.stdout)
            data = json.loads(out.stdout)
            self.assertEqual(data["verdict"], "FAIL")
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
