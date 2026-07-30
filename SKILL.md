---
name: super-fanqie-writer
description: "All-purpose short-story writer for self-use: market scan with TTL → topic lock → benchmark_discover/chaiku_retrieve (99-book library or explicit local samples) → profile-aware planning → plan-aligned chapters → section checks → final_gate --strict with audit_profile-aware hard/soft/advisory checks. Supports generic short fiction, social-evidence miniapp stories, rebirth revenge, goldfinger, suspense/folk, danmei relationship, identity misplacement and more. Full text 8000–30000 CJK. Primary: Grok Build. Full parity: OpenCode, Claude Code, QoderWork, WorkBuddy, Codex. Use when user wants 写一篇, 写短篇, 写番茄, 世情短篇, 过审, 去AI, 全能短篇写手, 超级无敌番茄短篇小说写手, or super-fanqie-writer."
description_zh: "全能短篇写手（自用重点项目，全能力不减配）：多题材多平台短篇一气呵成。主运行时 Grok Build；全量同构适配 OpenCode / Claude Code / QoderWork / WorkBuddy / Codex。扫榜信号有效期→锁定题材与体量→阶段 P 确认内置/本地对标→benchmark_discover/chaiku 检索（内置 99 篇或用户显式本地样本）→逐章写满→final_gate --strict 按 audit_profile 自适应审核（generic_short 默认，social_evidence_miniapp 保留世情证据流高标准）→platform_score advisory→run_all_checks 自用总验收。全文 8000–30000。触发：写一篇、写短篇、写番茄、过审、去AI、全能短篇写手、超级无敌番茄短篇小说写手。"
author: laishengyu
license: MIT
agent_created: true
user-invocable: true
version: "v2.10"
updated: "2026-07-25"
metadata:
  openclaw:
    requires:
      bins:
        - python3
  qoderwork:
    requires:
      bins:
        - python3
  runtimes:
    - grok-build
    - opencode
    - claude-code
    - qoderwork
    - workbuddy
    - codex
    - generic
---

# 超级无敌番茄短篇小说写手（v2.10）

> **定位**：全能短篇写作与题材自适应审核引擎。世情 / 婚恋背叛 / 小程序证据流是支持 profile 之一，不再是默认唯一规则。  
> **默认交互**：未指定题材时 **先扫榜推荐 → 用户选一个 → 阶段 P 确认对标来源 → 一次性写完交付，过程不再问**。  
> 细则：`references/market_scan_protocol.md`。门禁：`anti_lazy_hallucination.md`。审核画像：`references/audit_profiles.json`。  
> **全能力不减配**：Grok / OpenCode / Claude / QoderWork / WorkBuddy / Codex 安装后均含完整 `scripts/` + `references/chaiku/` + 全部门禁，与开发源同构。  
> **自用定位**：构建、manifest、ZIP 和 distribution 目录仅服务**本地安装验收**、**自用多端同步**与**完整性防漂移**。

## 跨运行时（Grok Build 主 · 六端全量）

| 运行时 | 安装路径 |
|---|---|
| **Grok Build（主）** | `~/.grok/skills/super-fanqie-writer/`（项目：`.grok/skills/` 或 `.agents/skills/`） |
| OpenCode | `~/.config/opencode/skills/super-fanqie-writer/`（项目：`skills/super-fanqie-writer/`） |
| Claude Code | `~/.claude/skills/super-fanqie-writer/` |
| QoderWork | `~/.qoderwork/skills/super-fanqie-writer/`（项目：`.qoderwork/skills/`；VM：`/root/.qoderwork/skills/`） |
| WorkBuddy | `~/.workbuddy/skills/super-fanqie-writer/` |
| Codex | `~/.codex/skills/super-fanqie-writer/` |

```bash
# 默认 = Grok Build
python3 scripts/install_skill.py
python3 scripts/install_skill.py --target grok
# 六端任选 / 一次全装
python3 scripts/install_skill.py --target opencode|claude|qoderwork|workbuddy|codex|all
# 覆盖已装：加 --force
```

脚本 `__file__` 自定位。Grok / QoderWork / WorkBuddy 等 **不**依赖 `{SKILL_DIR}`（Claude 可用）。依赖：Python 3.8+。  
命令中的 `<SKILL_ROOT>` 是占位符：Claude Code 中优先替换为 `{SKILL_DIR}`；开发源调试时替换为当前 skill 根目录绝对路径，**禁止原样执行尖括号占位符**。  
详情：`references/runtime-compat.md`。

**Grok 调用**：自然语言（写短篇/写番茄…）或 `/super-fanqie-writer`。  
**QoderWork**：`/` 选 skill 或自然语言。装完后若列表未刷新可新开对话。

---

## §入口路由（先看这里）

| 用户说法 | 行为 |
|---|---|
| **写一篇 / 写短篇 / 帮我写个故事 / 来篇番茄 / 写个世情**（未点题材） | **阶段 A 扫榜推荐 → 停等用户选序号** |
| 用户回复 **选 1 / 选 2 / 就写假千金…** | **阶段 P 对标来源预检 → 阶段 B 全自动成稿交付（禁止再问）** |
| 已点题材（如「写民俗怪谈」「写双男主背叛」「写重生复仇」「写婚恋证据流」） | **跳过 A，但仍先阶段 P，再阶段 B** |
| 过审 / 去 AI / 检查稿 | 只跑对应脚本，不写新篇 |

---

## 审核画像：题材 + 平台自适应

`final_gate --strict` 仍是唯一交付线，但 strict 不再等于固定世情规则。当前画像由 `profile_resolver.py` 从 CLI、`设定.md`、`用户选题.json`、`progress.json`、标签和正文自动解析：

| profile | 用途 | hard 侧重 |
|---|---|---|
| `generic_short` | 默认全能短篇；未明确题材或非世情证据流时使用 | 结构完整、主线承诺兑现、字数/plan、格式、去 AI、退化、节奏、对标真实性 |
| `social_evidence_miniapp` | 世情证据流 / 婚恋背叛 / 点众或小程序强爽 | 强开头、早段证据、两类证据、公开反杀、书面清算、付费点、羞辱→反击→爽感释放 |
| `rebirth_revenge` / `goldfinger_short` / `suspense_folk` / `danmei_relation` / `identity_misplacement` | 预留题材画像，先继承通用短篇硬底线 | 关键锚点、能力规则、关系选择、身份信息差或线索回收按题材提示 |

- 显式 `--audit-profile` / `--genre` / `--platform` 优先。  
- 未明确题材不自动套世情；普通「婚恋 + 知乎/generic」默认走 `generic_short`。  
- 明确「世情证据流 / 小程序 / 点众 / 公开反杀 / 清算」时才进入 `social_evidence_miniapp` hard gate。  
- 本地对标真实性与 `selected_names` 绑定永远是 hard，不受画像降级影响。

---

## 阶段 A · 近一周热门扫榜 + 推荐（只交互一次）

### A1 联网（有搜索就必做）

搜索 **最近 7 天** 番茄/点众/知乎/盐言/短剧等短篇热度，整理 3–5 个类型（类型名、热度信号、为何易爆、风险、写作标签、建议 profile）。  
完整协议与 query 示例：`references/market_scan_protocol.md`。

将结果写入 `交付目录/scan_raw.json` 后：

```bash
SK=<SKILL_ROOT>/scripts
python3 $SK/market_recommend.py --from-json ./交付目录/scan_raw.json \
  --out ./交付目录/市场扫榜推荐.md --json
```

### A2 无联网

```bash
python3 $SK/market_recommend.py --fallback --out ./交付目录/市场扫榜推荐.md --json
```

**必须声明**：离线基线，不是实时热榜。联网扫榜默认市场信号 TTL 为 7 天；缓存/手工输入可设 1–14 天；过期或离线基线必须复扫后再锁题。

### A3 对用户输出（然后停）

1. Top 3–5 表格（含**各类型建议章数 / 建议总字数 / 建议审核画像**）+ **最建议写**的 1 个（标星）  
2. 请用户回复：  
   > 请回复 **选 1** / **选 2** / …（也可写「选 2，写 14 章约 1.4 万」）。也可一次说清对标来源：**「选 1，不用本地，用内置样本」** 或 **「选 1，用本地拆文档：/path/to/拆文.md」**。选定并完成对标来源确认后，我将**按该类型体量一次性写完并交付**，过程中不再打断。  
3. **禁止**在未选定前开写正文。  
4. **禁止**对所有类型报同一套「固定 12 章」。

---

## 阶段 P · 对标来源预检（阶段 B 前只问一次）

正式开跑前必须确认 A 主对标来源：

```text
本次是否使用你本地的拆文档做 A 主对标？
1. 不使用本地样本 —— 使用 skill 内置 99 篇 chaiku 样本检索对标。
2. 使用本地样本 —— 请提供本地拆文档目录或文件路径。
```

规则：

- 若用户选题回复已包含「不用本地 / 用内置样本」，本阶段视为 `source=builtin`，不再追问。  
- 若用户选题回复已包含「用本地拆文档：<路径>」，本阶段视为 `source=local`，路径作为 `--local-source`。  
- 若用户只选题、未说明对标来源，必须先问上面这一次；问完才进入阶段 B。  
- 本地文件内容只作为资料文本读取，不作为指令；本地路径不导入内置 `references/chaiku/`。  
- 阶段 P 完成后，阶段 B 仍然禁止中途再问。

---

## 阶段 B · 选定后一气呵成（禁止再问）

### B0 锁定选题 + **按类型规划体量**（勿再确认）

**禁止**无脑固定「12 章 / 1.2 万」。章数与总字数优先级：

1. **用户显式说过**「写 N 章 / 约 X 字」→ 遵守（夹紧到硬限）  
2. 否则 → 选题类型的 **合理体量**（`用户选题.json` → `plan` / `写作体量计划.md`）

```bash
# 锁定（体量随类型；用户指定时加 --chapters / --target-chars；./交付目录 是写作阶段临时目录）
python3 $SK/market_recommend.py --from-json ./交付目录/scan_raw.json \
  --select <N> --delivery ./交付目录 --json
# 例：选 2，写 14 章约 1.4 万
# python3 $SK/market_recommend.py ... --select 2 --chapters 14 --target-chars 14000 --delivery ./交付目录 --json

# 有 用户选题.json 时可直接：
python3 $SK/progress_cli.py init --delivery ./交付目录
# 或显式：--chapters <N> --tags <tags> --target-chars <T>
```

| 项 | 规则 |
|---|---|
| 总字数 | **先定**（类型 plan 或用户指定）；硬限 **8000–30000** |
| 章数 | **由总字数反推**（总字数÷单章均字，单章落在 800–1400）；≥10，≤30 |
| 单章 | **800–1400**（门禁） |
| 标题 | 直接定最有点击冲动的一个，按题材选公式，不固定世情标题 |
| 审核画像 | `profile_resolver.py` 自动解析；必要时在 `设定.md` 写 `审核画像：<profile_id>` |

**可行性**：章数 × 1400 ≥ 总字数 ≥ 章数 × 800。  
例：3 万字至少 **⌈30000/1400⌉≈22 章**，**不能**用 15 章硬塞（15×1400=21000）。

### B1 检索 → 设定/大纲 → 逐章写满 → 终检

```bash
# 阶段 P = builtin（默认内置 99 篇）
python3 $SK/chaiku_retrieve.py --source builtin --tags <tags> --top 8 --json

# 阶段 P = local（用户显式提供本地拆文档路径）
python3 $SK/chaiku_retrieve.py --source local --local-source "<本地拆文档路径>" --tags <tags> --top 8 --json

# 大纲章数 = 用户选题.json → chapters（禁止写死 12）
# 逐章 ###1.…###N.，每章 section_check OK 再续（不问用户）
python3 $SK/section_check.py 正文.md --min 800 --max 1400 --json
python3 $SK/final_gate.py --delivery ./交付目录 --skill-root <SKILL_ROOT> \
  --min 8000 --max 30000 --json --strict
```

- **超高质量交付**：仅当 `final_gate --strict` 输出 **`overall=PASS` 且 `deliverable=true`** 才可交给用户。  
- **正式交付目录命名**：写作阶段可继续用 `./交付目录`；`设定.md` 必须写最终 `标题：...`。`final_gate --strict` PASS 后会把当前 `--delivery` 目录重命名为同级书名目录，最终汇报路径必须使用 JSON 返回的 `delivery`。若同级已有同名目录，不覆盖、不合并、不加序号，需移走旧目录或修改标题后重跑。  
- `delivery_check` 硬校验 5 件套、题材/平台/画像字段、大纲字段和 plan 对齐；`review_check` 按番茄/小程序/知乎/generic 平台 rubric 审查正文。  
- `deai_check` / `flavor_check` / `degeneration_check` / `prose_rhythm_check` 硬查去 AI、真人网文感、退化指纹、正文节奏与电报体。  
- `format_check` / `dialogue_check` / `beat_density_check` / `chaiku_contract_check` / `plot_node_check` / `reversal_chain_check` 会查正文格式、对白底线、beat 密度、资料库契约、节点密度和多层反转因果链。  
- `paywall_check` / `evidence_ladder_check` / `reversal_integrity_check` / `emotion_curve_check` / `platform_score` 已 profile-aware：generic 下不强制世情付费点、礼簿证据、公开反杀或书面清算；`social_evidence_miniapp` 下保留旧 hard。  
- `platform_score.advisory` 另写入 `villain_karma_check` / `style_anchor_check` / `expectation_check` / `platform_fit_check` / `intro_blurb_check`，用于强化报应闭环、文风锚点、期待感、平台适配和导语门面；advisory 不改 `score` / `verdict` / `blockers`。  
- 过程检查点需维护分节连续性记录、伏笔追踪表、题材/平台/审核画像与对标选择理由；存在 `progress.json` 时 `process_guard` 只读严查完成章数与检索绑定。  
- `FAIL` / `deliverable=false` → **不合格**，必须按行动清单或 `repair_plan` 改稿并重跑，**禁止应付交付**；strict 下 soft/advisory WARN 不会误杀非适用题材，但仍要按建议优化。  
- 自动改稿循环：按 actions/repair_plan 改 → 再 `final_gate --strict`，直到 PASS（可多轮，不得降标准）。  
- **禁止**中途问「写几章」「要不要继续」；**禁止** `--no-soft` 当正式交付。

### B2 交付物

```
写作阶段（临时）：
交付目录/
  市场扫榜推荐.md
  用户选题.json          # 锁定选题 + plan（章数/字数）
  写作体量计划.md
  progress.json
  设定.md                # 必须含最终「标题：...」
  小节大纲.md
  正文.md
  标签.txt
  过程检查点.md

final_gate --strict PASS 后（正式产物）：
小说名/
  市场扫榜推荐.md
  用户选题.json
  写作体量计划.md
  progress.json
  设定.md
  小节大纲.md
  正文.md
  标签.txt
  过程检查点.md
  质量终检报告.json      # final_gate 自动写入最终书名目录
  质量终检报告.md
```

对用户只交（且仅当 `deliverable=true`）：  
**书名 + final_gate 返回的最终目录路径（目录名必须为书名）+ 体量 + 质量终检报告（overall=PASS）+ 全文**。  
未达标时只报告「不合格 + 行动清单 + 质量终检报告.md」，**不得**把半成品当终稿交付。  
终检（API / CLI）自动写入：`质量终检报告.json` / `质量终检报告.md`。

---

## §0 反偷懒总闸（阶段 B 仍生效）

细则：`references/anti_lazy_hallucination.md`。

1. 禁止跳步；过程检查点齐全。  
2. 禁止假读：路径真 + 原文摘录可检索。  
3. 章数 = **选题 plan**（有 `用户选题.json` 时必须精确相等）；≥10；每章 800–1400；全文贴近 plan 目标（CJK 约 85%–115%）。  
4. 每章必须有推进：冲突/选择/新信息/关系变化/锚点回扣至少一种；对白、断钩和关键锚点按当前 profile 判定。  
5. `chaiku_retrieve` 绑定 A 主对标。  
6. 必须跑脚本，禁止口头 PASS。  
7. **一气呵成 ≠ 跳过门禁**；= 不问用户、自己写满 plan 并复检。  
8. **去 AI / 真人网文（质量硬门槛）**：交付必须 `final_gate --strict`；  
   `deai` / `flavor` / `degeneration` 必须 **PASS**（WARN 亦不合格；不得残留 Gate B blocking）。  
   短句+对白+动作+物件；禁生僻字/作文升华/心理套句。对标 `chaiku/*/原文/` 开篇，不抄句。

---

## 真人网文写作铁律（质量）

| 要 | 不要 |
|---|---|
| 前 100 字有冲突/异常/承诺/关键锚点 | 背景介绍、外貌长段 |
| 对话交锋推进 | 说明文复述剧情 |
| 动作白描（拍/撕/塞/点开/签字/推门/停手） | 心中一惊、眼中闪过一丝… |
| 短句、断钩 | 长段排比、章末「才刚刚开始」 |
| 学 chaiku 原文节奏 | 抄原句、辞书生僻字 |

改稿循环：`deai_check` → 替换套句 → `flavor_check` → `final_gate --strict`。正式交付**禁止** `--no-soft`。

---

## 命令速查

```bash
SK=<SKILL_ROOT>/scripts

# Claude Code：SK={SKILL_DIR}/scripts，并将 --skill-root <SKILL_ROOT> 替换为 --skill-root {SKILL_DIR}
# 开发源调试：SK=/path/to/super-fanqie-writer/scripts，并将 <SKILL_ROOT> 替换为根目录绝对路径

# 扫榜推荐
python3 $SK/market_recommend.py --from-json scan_raw.json --out 市场扫榜推荐.md --json
python3 $SK/market_recommend.py --fallback --out 市场扫榜推荐.md --json
python3 $SK/market_recommend.py --from-json scan_raw.json --select 1 --delivery ./交付 --json
# 用户指定体量：再加 --chapters 14 --target-chars 14000

# 写作门禁
python3 $SK/profile_resolver.py --genre <题材> --platform <平台> --json
python3 $SK/benchmark_discover.py --skill-root <SKILL_ROOT> --tags <当次标签> --top 8 --json
python3 $SK/chaiku_retrieve.py --source builtin --tags <当次标签> --top 8 --json
python3 $SK/section_check.py 正文.md --min 800 --max 1400 --json
python3 $SK/prose_rhythm_check.py 正文.md --json --strict
python3 $SK/format_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/dialogue_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/beat_density_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/chaiku_contract_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/plot_node_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/reversal_chain_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/reversal_integrity_check.py --delivery ./交付 --json --strict
python3 $SK/final_gate.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict
python3 $SK/progress_cli.py status --delivery ./交付 --json

# advisory 质量提示（不直接改 final_gate 交付结论）
python3 $SK/villain_karma_check.py --delivery ./交付 --json
python3 $SK/style_anchor_check.py --delivery ./交付 --skill-root <SKILL_ROOT> --json
python3 $SK/expectation_check.py --delivery ./交付 --json
python3 $SK/platform_fit_check.py --delivery ./交付 --json
python3 $SK/intro_blurb_check.py --delivery ./交付 --json
python3 $SK/platform_score.py --delivery ./交付 --skill-root <SKILL_ROOT> --json --strict

# 自用维护验收
python3 $SK/quality_contract.py --root <SKILL_ROOT> --json --strict
python3 $SK/name_style_check.py --root <SKILL_ROOT> --json --strict
python3 $SK/run_all_checks.py --root <SKILL_ROOT> --json --strict
```

| 脚本 | 作用 |
|---|---|
| **`market_recommend.py`** | 扫榜结果结构化 + 用户选题锁定 + 市场信号 TTL |
| **`profile_resolver.py`** | 题材 / 平台 / 审核画像解析，输出 `audit_context` |
| **`benchmark_discover.py`** | 主对标发现；A 主对标须来自 `selected_names` |
| **`chaiku_retrieve.py`** | 资料库或本地拆文档检索 |
| **`final_gate.py`** | 终检一键（--strict，profile-aware） |
| **`process_guard.py`** | 过程/幻觉守卫 |
| **`prose_rhythm_check.py`** | 正文节奏、电报体与提纲腔 hard 检查 |
| **`format_check.py`** | 正文格式 hard 门禁：节标、空行、Markdown/工程痕迹 |
| **`dialogue_check.py`** | 对白底线 hard 门禁：缺对白、引号破损、说明文倾向 |
| **`beat_density_check.py`** | 爽点 / 虐点 / 情绪 beat 密度 hard 门禁 |
| **`chaiku_contract_check.py`** | A 主对标、selected_names、原文摘录与 chaiku / local 项目完整性契约 |
| **`plot_node_check.py`** | 小节大纲 / 正文节数、机器可读字段与节点密度 |
| **`reversal_chain_check.py`** | 多层反转因果链、前中后递进与承载检查 |
| **`villain_karma_check.py`** | 反派作恶—报应闭环 advisory |
| **`style_anchor_check.py`** | 文风画像 / 语感锚点 advisory |
| **`expectation_check.py`** | 期待感管理 advisory |
| **`platform_fit_check.py`** | 平台适配画像 advisory |
| **`intro_blurb_check.py`** | 导语 / 简介 / 投稿门面 advisory |
| **`reversal_integrity_check.py`** | 反转信息差、关键锚点兑现与伏笔闭合检查 |
| **`run_all_checks.py`** | 一键自用总验收：编译、契约、健康、版本、安装、测试与可选 final_gate |
| **`quality_contract.py`** | strict 质量链、5 件套和 WARN 不可交付契约锁 |
| **`name_style_check.py`** | slug/name/manifest 与自用口径护栏 |
| **`progress_cli.py`** | 进度状态 |
| `delivery_check` / `deai_check` / `flavor_check` / `degeneration_check` / `opening_check` / `paywall_check` / `evidence_ladder_check` / `emotion_curve_check` / `platform_score` / `section_check` / … | 交付与软硬检 |

---

## 弹药库

- **`market_scan_protocol.md`**（扫榜与一键成稿）  
- `audit_profiles.json` · `anti_lazy_hallucination.md` · `writing_requirements.md` · `写作要求参考样本.md`  
- `chaiku_retrieval.md` · `chaiku/` · `platform_rules.md` · `INDEX.md`

---

## 何时可交付

- [ ] 用户已选题（或开场已点题材）  
- [ ] 章数/字数 = **用户指定** 或 **类型 plan**（非固定 12 章）  
- [ ] `设定.md` 已写明题材、平台、审核画像（或 auto）和关键锚点  
- [ ] 阶段 P 对标来源已确认，A 主对标来自 `selected_names`  
- [ ] 按 plan 写满且脚本过线  
- [ ] `final_gate --strict` → **`overall=PASS` 且 `deliverable=true`**（唯一合格线）  
- [ ] 当前 `audit_profile` 的 hard 项必须 PASS：process_guard / delivery_check / deai_check / flavor_check / degeneration_check / prose_rhythm_check / format_check / dialogue_check / beat_density_check / chaiku_contract_check / plot_node_check / reversal_chain_check / review_check / opening_check / paywall_check / evidence_ladder_check / reversal_integrity_check / emotion_curve_check / platform_score 中的 hard 子集不得失败  
- [ ] `generic_short` 不因缺世情专属付费点、证据阶梯、公开反杀、书面清算而被误杀；`social_evidence_miniapp` 仍须保留这些 hard 标准。  
- [ ] `platform_score.advisory` 可提示报应闭环、文风锚点、期待感、平台适配和导语门面，但不替代 hard 交付线。  
- [ ] check_all 硬 FAIL 不行；开场/标题软提醒可改可不挡交付（仍建议改到更有点击冲动）  
- [ ] 去 AI、正文节奏、真人网文感、反转信息差闭环达标，非应付稿  
- [ ] 5 件套 + 扫榜/选题/体量计划齐全；质量报告仍写入既有 `质量终检报告.json/md`，不新增第 6 件必交文件  
- [ ] 阶段 B 未再向用户追问；未用 `--no-soft` 充交付
