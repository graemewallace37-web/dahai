#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""动态拆解管道编排器（solo 模式）—— Stage 2-6 串行编排 + _meta.json + resume + 验收。

借鉴 oh-story story-short-analyze 的 Stage 管道，适配 super-fanqie-writer 的 solo 架构。

**重要**：chaiku_analyze.py 是**编排脚本**，不做实际拆解分析。
实际拆解由 LLM（当前会话）做，脚本做：
  - Stage 管理（启动/完成/中断状态）
  - _meta.json 读写（crash safety + resume）
  - 文件落盘校验（non-empty + 最小长度）
  - 验收检查（AI 腔自检 / 数值校验 / BLOCK 项扫描）

5 阶段管道（Stage 2-6，严格串行）：
  2 结构+情节节点 → 3 情感线+爆点 → 4 反转+写作手法 → 5 人物+开头结尾 → 6 综合评估

_meta.json schema：
  version / word_count / genre_detected / created_at /
  stages_completed[] / last_stage_in_progress /
  structure_counts{beats, hooks, setup_clues, character_archetypes,
                   reusable_structures, reversal_type}

crash safety：
  Stage N 开始前 → last_stage_in_progress = N，写盘
  Stage N 文件写完 → non-empty 检查 → 通过则清空 last_stage_in_progress，append N
  中断 → resume 时该 Stage 整段重跑

验收（Stage 6 内容写完后、append 6 前）：
  Step 1：拆文报告 AI 腔自检（调 deai_check.py 扫拆文报告.md）
  Step 2：structure_counts 数值校验
  Step 3：BLOCK 项扫描

退出码语义：advisory，验收未过仍 exit 0，不阻断 CI。

用法：
  python3 chaiku_analyze.py init 拆文库/书名/ --word-count 5234 --genre 追妻
  python3 chaiku_analyze.py start 拆文库/书名/ 2
  python3 chaiku_analyze.py complete 拆文库/书名/ 2
  python3 chaiku_analyze.py status 拆文库/书名/
  python3 chaiku_analyze.py validate 拆文库/书名/
  python3 chaiku_analyze.py 拆文库/书名/ --json
"""
import sys
import os
import re
import json
import argparse
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------- Stage 定义 ----------

STAGES = [2, 3, 4, 5, 6]

STAGE_NAMES = {
    2: '结构+情节节点',
    3: '情感线+爆点',
    4: '反转+写作手法',
    5: '人物+开头结尾',
    6: '综合评估',
}

STAGE_FILES = {
    2: ['拆文报告.md', '情节节点.md'],
    3: ['拆文报告.md'],
    4: ['拆文报告.md', '写作手法.md'],
    5: ['拆文报告.md'],
    6: ['拆文报告.md'],
}

# structure_counts 数值校验阈值
STRUCTURE_COUNTS_MIN = {
    'beats': 4,
    'hooks': 3,
    'setup_clues': 3,
    'character_archetypes': 2,
    'reusable_structures': 3,
}

REVERSAL_TYPES = {'视角反转', '身份反转', '动机反转', '时间线反转',
                  '信息反转', '认知反转', '无反转'}

# 拆文报告最小段长度（每 Stage 新增内容）
MIN_SECTION_LEN = 200


# ---------- _meta.json 读写 ----------

def meta_path(project_dir):
    """返回 _meta.json 路径。"""
    return os.path.join(project_dir, '_meta.json')


def load_meta(project_dir):
    """读取 _meta.json，不存在时返回 None。"""
    fp = meta_path(project_dir)
    if not os.path.isfile(fp):
        return None
    try:
        with open(fp, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def save_meta(project_dir, meta):
    """写入 _meta.json（原子写：先写临时文件再 rename）。"""
    fp = meta_path(project_dir)
    os.makedirs(project_dir, exist_ok=True)
    tmp = fp + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    os.replace(tmp, fp)


def init_meta(project_dir, word_count=0, genre='通用'):
    """初始化 _meta.json。"""
    meta = {
        'version': '2.0',
        'word_count': word_count,
        'genre_detected': genre,
        'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'stages_completed': [],
        'last_stage_in_progress': None,
        'structure_counts': {},
    }
    save_meta(project_dir, meta)
    return meta


# ---------- Stage 管理 ----------

def start_stage(project_dir, stage):
    """Stage N 开始：设置 last_stage_in_progress = N，写盘。

    Returns:
        dict: 更新后的 meta。
    """
    meta = load_meta(project_dir)
    if meta is None:
        meta = init_meta(project_dir)
    meta['last_stage_in_progress'] = stage
    save_meta(project_dir, meta)
    return meta


def complete_stage(project_dir, stage):
    """Stage N 完成：校验文件 → 清空 last_stage_in_progress → append N。

    Returns:
        tuple: (success: bool, message: str, meta: dict)。
    """
    meta = load_meta(project_dir)
    if meta is None:
        return False, '_meta.json 不存在', None

    # 校验该 Stage 的目标文件
    files = STAGE_FILES.get(stage, [])
    for fname in files:
        fp = os.path.join(project_dir, fname)
        if not os.path.isfile(fp):
            return False, f'{fname} 不存在', meta
        try:
            with open(fp, encoding='utf-8', errors='ignore') as f:
                content = f.read()
            if len(content.strip()) == 0:
                return False, f'{fname} 为空', meta
        except Exception as e:
            return False, f'{fname} 读取失败: {e}', meta

    # 拆文报告最小长度检查（Stage 2-6 都会追加到拆文报告.md）
    report_fp = os.path.join(project_dir, '拆文报告.md')
    if os.path.isfile(report_fp):
        with open(report_fp, encoding='utf-8', errors='ignore') as f:
            report_content = f.read()
        # 至少要有 MIN_SECTION_LEN * stage 个字（每 stage 应追加内容）
        min_total = MIN_SECTION_LEN * (stage - 1)
        if len(report_content.strip()) < min_total:
            return False, (f'拆文报告.md 长度 {len(report_content.strip())} '
                           f'< 期望 {min_total}'), meta

    # 通过：清空 last_stage_in_progress，append stage
    meta['last_stage_in_progress'] = None
    if stage not in meta['stages_completed']:
        meta['stages_completed'].append(stage)
    save_meta(project_dir, meta)
    return True, f'Stage {stage} ({STAGE_NAMES[stage]}) 完成', meta


def get_status(project_dir):
    """获取管道状态。

    Returns:
        dict: stage_info, next_stage, is_complete。
    """
    meta = load_meta(project_dir)
    if meta is None:
        return dict(
            initialized=False,
            stages_completed=[],
            last_stage_in_progress=None,
            next_stage=2,
            is_complete=False,
        )

    completed = meta.get('stages_completed', [])
    in_progress = meta.get('last_stage_in_progress')

    if in_progress is not None:
        next_stage = in_progress  # 从中断的 stage 重跑
    elif completed:
        next_stage = max(completed) + 1
        if next_stage > 6:
            next_stage = None  # 已完成
    else:
        next_stage = 2

    is_complete = 6 in completed

    return dict(
        initialized=True,
        stages_completed=completed,
        last_stage_in_progress=in_progress,
        next_stage=next_stage,
        is_complete=is_complete,
        structure_counts=meta.get('structure_counts', {}),
        genre_detected=meta.get('genre_detected', '通用'),
        word_count=meta.get('word_count', 0),
    )


# ---------- 验收 ----------

def validate(project_dir):
    """执行三道验收检查。

    Returns:
        dict: steps (3项), passed (bool), verdict。
    """
    steps = []

    # Step 1: AI 腔自检（调 deai_check.py 扫拆文报告.md）
    step1 = validate_ai_cavity(project_dir)
    steps.append(step1)

    # Step 2: structure_counts 数值校验
    step2 = validate_structure_counts(project_dir)
    steps.append(step2)

    # Step 3: BLOCK 项扫描
    step3 = validate_block_items(project_dir)
    steps.append(step3)

    passed = all(s['passed'] for s in steps)
    return dict(
        steps=steps,
        passed=passed,
        verdict='PASS' if passed else 'FAIL',
    )


def validate_ai_cavity(project_dir):
    """Step 1：拆文报告 AI 腔自检。

    调用 deai_check.py 扫描拆文报告.md，检查分析师写的报告是否有 AI 腔。
    """
    report_fp = os.path.join(project_dir, '拆文报告.md')
    if not os.path.isfile(report_fp):
        return dict(name='AI腔自检', passed=False,
                    message='拆文报告.md 不存在')

    try:
        # 直接导入 deai_check 做扫描（不通过 subprocess）
        sys.path.insert(0, HERE)
        import deai_check
        with open(report_fp, encoding='utf-8', errors='ignore') as f:
            text = f.read()
        result = deai_check.scan(text)
        blocking = result.get('blocking_count', 0)
        if blocking > 0:
            return dict(name='AI腔自检', passed=False,
                        message=f'拆文报告有 {blocking} 处 blocking AI 腔，需修订报告本身',
                        blocking_count=blocking)
        return dict(name='AI腔自检', passed=True,
                    message='拆文报告无 blocking AI 腔')
    except Exception as e:
        return dict(name='AI腔自检', passed=False,
                    message=f'检测异常: {e}')


def validate_structure_counts(project_dir):
    """Step 2：_meta.json.structure_counts 数值校验。"""
    meta = load_meta(project_dir)
    if meta is None:
        return dict(name='数值校验', passed=False, message='_meta.json 不存在')

    sc = meta.get('structure_counts', {})
    if not sc:
        return dict(name='数值校验', passed=False,
                    message='structure_counts 为空（Stage 6 未完成写入）')

    errors = []
    reversal_type = sc.get('reversal_type', '')

    for field, min_val in STRUCTURE_COUNTS_MIN.items():
        # reversal_type=无反转 时跳过 setup_clues
        if reversal_type == '无反转' and field == 'setup_clues':
            continue
        actual = sc.get(field, 0)
        if actual < min_val:
            errors.append(f'{field}={actual} < {min_val}')

    if reversal_type not in REVERSAL_TYPES:
        errors.append(f'reversal_type="{reversal_type}" 不在枚举内')

    genre = meta.get('genre_detected', '')
    if not genre:
        errors.append('genre_detected 为空')

    if errors:
        return dict(name='数值校验', passed=False,
                    message='; '.join(errors))
    return dict(name='数值校验', passed=True,
                message='structure_counts 各项达标')


def validate_block_items(project_dir):
    """Step 3：BLOCK 项扫描。

    检查拆文报告.md 是否包含各 Stage 的关键产出段。
    """
    report_fp = os.path.join(project_dir, '拆文报告.md')
    if not os.path.isfile(report_fp):
        return dict(name='BLOCK项扫描', passed=False,
                    message='拆文报告.md 不存在')

    with open(report_fp, encoding='utf-8', errors='ignore') as f:
        content = f.read()

    # 各 Stage 的关键产出段标题（简化检查）
    block_items = [
        (2, '故事核'),
        (2, '结构划分'),
        (3, '情感曲线'),
        (3, '爆点'),
        (4, '反转'),
        (4, '写作手法'),
        (5, '人物'),
        (5, '开头分析'),
        (6, '综合评估'),
    ]

    missing = []
    for stage, keyword in block_items:
        if keyword not in content:
            missing.append(f'Stage {stage}: {keyword}')

    if missing:
        return dict(name='BLOCK项扫描', passed=False,
                    message=f'缺失 BLOCK 项: {"; ".join(missing)}')
    return dict(name='BLOCK项扫描', passed=True,
                message='所有 BLOCK 项已产出')


# ---------- CLI ----------

def main():
    ap = argparse.ArgumentParser(
        description='动态拆解管道编排器（solo 模式）：Stage 2-6 编排 + _meta.json + resume + 验收')
    ap.add_argument('project_dir', help='拆文项目目录（拆文库/书名/）')
    ap.add_argument('command', nargs='?', default='status',
                    help='命令：init / start / complete / status / validate（默认 status）')
    ap.add_argument('--stage', type=int, help='Stage 编号（start/complete 命令用）')
    ap.add_argument('--word-count', type=int, default=0, help='源文字数（init 命令用）')
    ap.add_argument('--genre', default='通用', help='题材（init 命令用）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()

    cmd = args.command

    if cmd == 'init':
        meta = init_meta(args.project_dir, args.word_count, args.genre)
        result = dict(command='init', project_dir=args.project_dir, meta=meta)
    elif cmd == 'start':
        stage = args.stage or 2
        meta = start_stage(args.project_dir, stage)
        result = dict(command='start', project_dir=args.project_dir,
                      stage=stage, last_stage_in_progress=stage)
    elif cmd == 'complete':
        stage = args.stage or 2
        success, msg, meta = complete_stage(args.project_dir, stage)
        result = dict(command='complete', project_dir=args.project_dir,
                      stage=stage, success=success, message=msg, meta=meta)
    elif cmd == 'status':
        status = get_status(args.project_dir)
        result = dict(command='status', project_dir=args.project_dir, **status)
    elif cmd == 'validate':
        val = validate(args.project_dir)
        result = dict(command='validate', project_dir=args.project_dir, **val)
    else:
        ap.error(f'未知命令: {cmd}（可选 init/start/complete/status/validate）')
        return

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    # 人类可读输出
    if cmd == 'status':
        print(f'项目: {args.project_dir}')
        print(f'已初始化: {result.get("initialized", False)}')
        if result.get('initialized'):
            print(f'已完成 Stage: {result["stages_completed"]}')
            print(f'进行中: {result["last_stage_in_progress"]}')
            print(f'下一 Stage: {result["next_stage"]}')
            print(f'是否完成: {result["is_complete"]}')
            if result.get('structure_counts'):
                print(f'结构计数: {result["structure_counts"]}')
    elif cmd == 'validate':
        print(f'验收结果: {result["verdict"]}')
        for s in result['steps']:
            status = '✅' if s['passed'] else '❌'
            print(f'  {status} {s["name"]}: {s["message"]}')
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
