# 动态拆解管道（chaiku_pipeline）

> 本文件定义 chaiku_analyze.py 的 Stage 管道、Stage 间依赖、验收阈值。
> 借鉴 oh-story story-short-analyze 的 5 阶段管道，适配 super-fanqie-writer solo 架构。

---

## 5 阶段管道（Stage 2-6，严格串行）

| Stage | 名称 | 输入 | 输出 | 完成标志 |
|-------|------|------|------|----------|
| 2 | 结构+情节节点 | 全文 | 故事核 + 4-6 段结构 + 情节节点清单 | 结构段 ≥4 + 故事核已提取 |
| 3 | 情感线+爆点 | 故事核+结构+节点 | 情感曲线（≥5 节点）+ 爆点分析（6 维度）+ 期待感 | 爆点 6 维度齐全 |
| 4 | 反转+写作手法 | 节点+情感数据 | 反转机制（铺垫 ≥2 条）+ 写作手法（≥5 项） | 写作手法 ≥5 项 |
| 5 | 人物+开头结尾 | 情节节点+全文 | 人物分类+功能评估 + 开头分析 + 结尾分析 | 人物功能评估完成 |
| 6 | 综合评估 | 全部数据 | 五维评分 + 爆点性 + 话题性 + 共鸣（≥3 层）+ 可复用（≥3 条）+ 节奏速报 + `_meta.json.structure_counts` | 五维评分完成 + structure_counts 达标 |

> 管道执行顺序：2 → 3 → 4 → 5 → 6（严格串行，每阶段依赖前一阶段数据）。

---

## Stage → 文件映射

| Stage | 落地文件 |
|-------|----------|
| 2 | `拆文报告.md`（故事核+结构+梗概段） + `情节节点.md` |
| 3 | `拆文报告.md`（情感曲线+爆点段） |
| 4 | `拆文报告.md`（反转段） + `写作手法.md` |
| 5 | `拆文报告.md`（人物+首尾段） |
| 6 | `拆文报告.md`（综合段） + `_meta.json.structure_counts` |

---

## 输出目录结构

```
拆文库/{书名}/
├── 原文/                # 原文备份（管道前置步骤产出）
├── 拆文报告.md           # 人类可读综合报告（Stage 2-6 所有可读段）
├── 情节节点.md           # Stage 2 情节节点清单（独立成文）
├── 写作手法.md           # Stage 4 写作手法分析（独立成文）
└── _meta.json           # 管道元数据 + 结构计数（resume + 验收依据）
```

---

## crash safety 写盘协议

1. **Stage N 开始前**：`last_stage_in_progress = N`，写盘。
2. **Stage N 文件写完后**：non-empty + 最小长度合理性检查（`拆文报告.md` 新增段 ≥ 200 字）。
3. **通过**：清空 `last_stage_in_progress`，append `N` 到 `stages_completed[]`。
4. **失败**：`stages_completed` 不动，`last_stage_in_progress` 保留为 `N`。
5. **Stage 6 完成时额外动作**：把 `structure_counts` 一次性算出并写入 `_meta.json`，然后才进入验收。

---

## Resume 协议

- `last_stage_in_progress` 非空 → 该 Stage 上次中断，**从头**重跑（不复用半成品）。
- `last_stage_in_progress` 为空 → 从 `max(stages_completed) + 1` 开始。
- `stages_completed` 含 6 → 已完成，询问用户覆盖/取消。

> Stage 6 = 内容写完 AND 验收通过。验收未过前 `last_stage_in_progress` 保持 `6`、`stages_completed` 不含 `6`。

---

## 验收阈值（Stage 6 之后）

### Step 1：拆文报告 AI 腔自检

调用 `deai_check.py` 扫描 `拆文报告.md`：
- blocking 命中 > 0 → 阻断（不写 `stages_completed[6]`）
- blocking = 0 → 通过

### Step 2：structure_counts 数值校验

| 字段 | 最低值 | 不达标 |
|------|--------|--------|
| `beats` | ≥ 4 | 阻断 |
| `hooks` | ≥ 3 | 阻断 |
| `setup_clues` | ≥ 3（`reversal_type=无反转` 时跳过） | 阻断 |
| `character_archetypes` | ≥ 2 | 阻断 |
| `reusable_structures` | ≥ 3 | 阻断 |
| `reversal_type` | 在枚举内（含「无反转」） | 阻断 |
| `genre_detected` | 非空 | 阻断 |

### Step 3：BLOCK 项扫描

检查 `拆文报告.md` 是否包含各 Stage 的关键产出段：
- Stage 2：故事核 / 结构划分
- Stage 3：情感曲线 / 爆点
- Stage 4：反转 / 写作手法
- Stage 5：人物 / 开头分析
- Stage 6：综合评估

任一缺失 → 阻断。

---

## 与 oh-story 的映射关系

| oh-story | super-fanqie-writer |
|----------|-------------------|
| story-short-analyze SKILL.md 5 阶段管道 | chaiku_analyze.py Stage 2-6 编排 |
| story-short-analyze references/output-contract.md | chaiku_meta_schema.md |
| story-short-analyze Agent 派生 | solo 模式（主线程 inline） |
| check-degeneration.js 验收 | deai_check.py（chaiku_analyze 调用） |

> oh-story 的 agent 派生机制不照搬——chaiku_analyze.py 是编排脚本，实际拆解由 LLM 做。
