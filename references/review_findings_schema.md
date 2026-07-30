# 多视角对抗审查 Findings Schema

> 本文件定义 `review_check.py` 输出的 Findings 数据结构。
> 所有 finding 必须包含 6 个字段：severity / category / location / evidence / issue / fix。

---

## severity 严重度分级

| 等级 | 含义 | 判定标准 | 典型场景 |
|------|------|----------|----------|
| **S1** | 破坏主线/角色/世界规则 | 影响读者信任的硬伤 | 主角全程无反击、世界规则自相矛盾、核心动机断裂 |
| **S2** | 明显影响章节效果 | 影响留存/节奏/可信度 | 开头无证据、无公开反杀、人物弧线缺失、否定翻转句式 ≥2 |
| **S3** | 局部质量问题 | 可快速修正但不影响主线 | 节数不足、证据阶梯单薄、对话标签密度 30-50%、破折号残留 |
| **S4** | 风格微调/可选增强 | 锦上添花 | 感官细节偏少、反派互咬缺失、伏笔回填建议、节数偏多 |

### verdict 阈值（`compute_verdict()`）

```
FAIL: 出现 S1 或 S3 命中 ≥6 处
WARN: S2/S3 命中 3-5 处
PASS: S1/S2 命中 0-2 处（且无 S1）
```

> advisory 退出码：FAIL 仍 exit 0，不阻断 CI。

---

## category 9 类分类

| category | 视角 | 含义 | 典型 finding |
|----------|------|------|-------------|
| `structure` | 结构 | 9 节骨架/证据阶梯/公开反杀/书面清算 | 节数不足、证据类型单薄、缺公开反杀、缺书面清算 |
| `character` | 角色 | 人物弧线/对白合理性/反派互咬 | 对话标签密度过高、主角全程被动、反派互咬缺失 |
| `prose` | 文字 | 去 AI 化/短句节奏/感官细节 | AI 模板词、破折号/省略号残留、否定翻转、感官细节偏少 |
| `consistency` | 一致性 | 伏笔回填/时间线/物件跨节连续 | 物件跨节断线、时间线倒退、伏笔未回填 |
| `format` | 格式 | 段落/对话格式/主语节奏 | （LLM 深审时补充，脚本不单独扫描） |
| `plot` | 剧情 | 卖点/冲突推进/任务卡点 | （LLM 深审时补充，脚本不单独扫描） |
| `emotion` | 情绪 | 情绪曲线/期待感/情绪拉扯 | （LLM 深审时补充，脚本不单独扫描） |
| `dialogue` | 对话 | 对话潜台词/信息控制/声音差异 | （LLM 深审时补充，脚本不单独扫描） |
| `pacing` | 节奏 | 剧情循环/高潮构建/关系进展 | （LLM 深审时补充，脚本不单独扫描） |

> 脚本确定性扫描只覆盖 `structure` / `character` / `prose` / `consistency` 四类。
> 其余 5 类（`format` / `plot` / `emotion` / `dialogue` / `pacing`）由 LLM 深度语义审查时补充。

---

## Finding 字段定义

```json
{
  "severity": "S1 | S2 | S3 | S4",
  "category": "structure | character | prose | consistency | format | plot | emotion | dialogue | pacing",
  "location": "节号 / 段落位置 / 全文 / 跨节",
  "evidence": "从原文提取的具体证据（关键词/数值/摘录），不接受空值",
  "issue": "问题描述：违反了什么规则、为什么是问题",
  "fix": "修正建议：具体可执行的修改方向（不是泛泛评价）"
}
```

### 字段约束

- **evidence**：必须有原文证据。无证据的 finding 不输出，改为「证据不足」。
- **issue**：描述问题本质，不重复 evidence。
- **fix**：必须能指导下一轮修改，引用对应 references 文件（如 `deai_methods.md` / `casebook.md` / `pacing_conflict.md`）。
- **location**：节号用 `§N` 格式；跨节用「跨节」；全文用「全文」。

---

## perspectives 4 视角计数

`review_check.py` 输出中 `perspectives` 字段统计每个视角的 finding 数：

```json
{
  "perspectives": {
    "structure": 2,
    "character": 1,
    "prose": 3,
    "consistency": 0
  }
}
```

---

## 黄金三问（LLM 深审时参考）

1. **读者为什么翻下一页？** 答不出 → 至少 S2。
2. **本章改变了什么？** 情节/关系/信息/情绪至少改变一项；否则至少 S2。
3. **哪个证据支持你的判断？** 无原文证据的 finding 不输出。

---

## 与 check_all.py 的衔接

`check_all.py` 第 7 件套调用 `review_check.py --json`，取 `verdict` 与 `severity_counts`：
- review verdict = FAIL → check_all 综合判定至少 WARN（review 不硬阻断，advisory）
- review verdict = WARN → check_all 行动清单追加 review findings 摘要
- review verdict = PASS → 不追加
