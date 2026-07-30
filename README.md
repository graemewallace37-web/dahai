# super-fanqie-writer · 超级无敌番茄短篇小说写手（v2.10）

全能短篇写作与题材自适应审核引擎。**主运行时：Grok Build**。  
**全能力同构（不减配）**：OpenCode · Claude Code · QoderWork · WorkBuddy · Codex。  
**自用定位**：构建 / manifest / ZIP 只用于**本地安装验收**、**自用多端同步**与**完整性防漂移**，不按外部交付处理。

**默认用法**：用户说「写一篇/写短篇」→ **联网扫近一周热门类型并推荐** → 用户选定 → **一气呵成写完全文交付（过程不再问）**。

流水线：扫榜推荐 → 锁定选题 → **按类型规划章数/总字数**（用户指定优先）→ **确认对标来源** → **`chaiku_retrieve`** → 设定/大纲（题材、目标平台、`audit_profile`、关键锚点）→ 逐章写满（连续性/伏笔追踪）→ **`final_gate --strict`** → 5 件套 + **质量终检报告** 交付。

权威文件：`references/写作要求参考样本.md` · `references/writing_requirements.md` · `references/anti_lazy_hallucination.md` · `references/market_scan_protocol.md` · `references/runtime-compat.md` · `references/audit_profiles.json`。

## 定位：全能短篇，不再默认世情

- 默认审核画像是 `generic_short`：严查结构完整、主线承诺兑现、字数/plan 对齐、格式、去 AI、节奏和资料库引用真实性。
- 世情、婚恋背叛、点众/番茄/小程序证据清算保留为 `social_evidence_miniapp`：强开头、证据阶梯、公开反杀、书面清算、付费点和羞辱→反击→爽感释放仍按旧高标准 hard。
- 未明确题材或低置信度时不自动套世情规则；`--audit-profile` / `--genre` / `--platform` 可显式覆盖。

## 依赖

- **Python 3.8+**（必需，stdlib-only，无需 pip install）

## 安装（六端全量）

```bash
# 默认 → Grok Build
python3 scripts/install_skill.py
python3 scripts/install_skill.py --target grok

python3 scripts/install_skill.py --target opencode
python3 scripts/install_skill.py --target claude      # 或 claude-code
python3 scripts/install_skill.py --target qoderwork
python3 scripts/install_skill.py --target workbuddy
python3 scripts/install_skill.py --target codex
python3 scripts/install_skill.py --target all
python3 scripts/install_skill.py --target grok --force
```

| 运行时 | 用户级路径 |
|---|---|
| **Grok Build（主）** | `~/.grok/skills/super-fanqie-writer/` |
| OpenCode | `~/.config/opencode/skills/super-fanqie-writer/` |
| Claude Code | `~/.claude/skills/super-fanqie-writer/` |
| QoderWork | `~/.qoderwork/skills/super-fanqie-writer/` |
| WorkBuddy | `~/.workbuddy/skills/super-fanqie-writer/` |
| Codex | `~/.codex/skills/super-fanqie-writer/` |

详情：`references/runtime-compat.md`。

## 关键命令

```bash
PY=python3
SK=<SKILL_ROOT>/scripts  # Claude Code 中可用 {SKILL_DIR}/scripts；禁止原样执行尖括号占位符

$PY $SK/market_recommend.py --fallback --out 市场扫榜推荐.md --json
$PY $SK/market_recommend.py --from-json scan_raw.json --select 1 --delivery ./交付 --json  # ./交付 是写作阶段临时目录

$PY $SK/profile_resolver.py --genre <当次题材> --platform <目标平台> --json
$PY $SK/chaiku_retrieve.py --source builtin --tags <当次标签> --top 8 --json
$PY $SK/benchmark_discover.py --skill-root <SKILL_ROOT> --tags <当次标签> --top 8 --json
$PY $SK/format_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/dialogue_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/beat_density_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/chaiku_contract_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/plot_node_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/reversal_chain_check.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/final_gate.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/platform_score.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
$PY $SK/repair_plan.py --delivery ./交付目录 --json   # FAIL 后按文件生成改稿顺序
$PY $SK/quality_contract.py --root <SKILL_ROOT> --json --strict
$PY $SK/name_style_check.py --root <SKILL_ROOT> --json --strict
$PY $SK/run_all_checks.py --root <SKILL_ROOT> --json --strict
# 自动写入：质量终检报告.json / 质量终检报告.md
```

> `final_gate --strict` 严格执行当前 `audit_profile` 的 hard 项；soft/advisory 只提示，不把非适用题材误判为不可交付。  
> **正式交付目录命名**：写作阶段可用 `./交付` 等临时目录；`设定.md` 必须写 `标题：...`。`final_gate --strict` PASS 后会把当前 `--delivery` 目录重命名为同级书名目录，最终对用户报告的路径必须使用 JSON 返回的 `delivery`。若同级已存在同名书名目录，不覆盖、不合并、不加序号，需移走旧目录或修改标题后重跑。  
> **禁止** `--strict --no-soft` 当正式交付。

## v2.10 质量增强分层

- **题材自适应 hard**：`references/audit_profiles.json` 决定每项检查是 `hard` / `soft` / `advisory` / `skip`。
- **全局 hard 底线**：反偷懒、5 件套、plan 对齐、字数/节数、格式、去 AI、退化、资料库/本地对标真实性。
- **世情专属 hard**：只在 `social_evidence_miniapp` 下强制付费点、证据阶梯、公开反杀、书面清算和羞辱→反击→爽感释放曲线。
- **5 项 advisory**：`villain_karma_check` / `style_anchor_check` / `expectation_check` / `platform_fit_check` / `intro_blurb_check` 进入 `platform_score.advisory`，不改 `score` / `verdict` / `blockers`。
- **1 项 self-check**：`run_all_checks.py` 串联编译、契约、健康、版本、安装、测试和可选交付终检。
- **仍是 5 件套**：`设定.md` / `小节大纲.md` / `正文.md` / `标签.txt` / `过程检查点.md`；质量报告写入既有 `质量终检报告.json/md`，不新增第 6 件必交文件。

## 超高质量交付线

仅当 `final_gate --strict` 输出 **`overall=PASS` 且 `deliverable=true`** 才可交用户。以下是质量链全集，实际 hard 程度由当前 `audit_profile` 决定：

| 检查项 | 说明 |
|---|---|
| process_guard | 过程/章数 plan 对齐/反偷懒/本地对标路径与摘录真实性 |
| delivery_check | 5 件套；目标平台 / 题材 / 画像 / 大纲契约 |
| deai_check | 去 AI 味与强毒句式 blocking |
| flavor_check | 真人网文感、短篇可读性 |
| degeneration_check | 复读/截断/占位 |
| prose_rhythm_check | 正文节奏、电报体、长短句与动作/对白/承接平衡 |
| format_check | 正文格式门禁：节标、空行、Markdown/工程痕迹 |
| dialogue_check | 对白底线门禁：缺对白、引号破损、说明文倾向 |
| beat_density_check | 爽点 / 虐点 / 情绪 beat 密度门禁 |
| chaiku_contract_check | A 主对标、selected_names、原文摘录与 chaiku / local 项目完整性契约 |
| plot_node_check | 小节大纲 / 正文节数、机器可读字段与节点密度 |
| reversal_chain_check | 多层反转因果链、前中后递进与承载 |
| review_check | 平台化 rubric（番茄/小程序/知乎/generic） |
| opening_check | 前 100 字留人强度、导语门面与零环境开头 |
| paywall_check | 付费点建议是否在正文对应节尾兑现（profile-aware） |
| evidence_ladder_check | 世情证据阶梯或通用关键锚点兑现（profile-aware） |
| reversal_integrity_check | 前种异常/承诺、中段升级、后段兑现与伏笔闭合（profile-aware） |
| emotion_curve_check | 大纲与正文情绪曲线递进（profile-aware） |
| platform_score | 100 分平台可投评分卡；blocking 按画像判定 |

Advisory 只进 `platform_score.advisory`：

| Advisory | 说明 |
|---|---|
| villain_karma_check | 反派作恶—报应闭环 |
| style_anchor_check | 文风画像 / 语感锚点 |
| expectation_check | 期待感管理 |
| platform_fit_check | 平台适配画像 |
| intro_blurb_check | 导语 / 简介 / 投稿门面 |

## 测试（开发源）

```bash
cd /path/to/super-fanqie-writer
python3 -m unittest discover -s tests
```

自用多端完整性验收包默认不含 `tests/`；开发源自测保留 `tests/`。

## 门禁与红线

不适用：涉黄 / 涉暴 / 涉政直描、长篇小说（仅 8000–30000 短篇）。  
弱模型写正文时务必 `final_gate --strict`。