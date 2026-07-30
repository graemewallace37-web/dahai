# AGENTS.md 片段 · 超级无敌番茄短篇小说写手

> 合并进项目 `AGENTS.md`（OpenCode / Codex / 通用 Agent）时使用。  
> **主运行时 Grok Build**；六端全量同构、不减配。

---

## 全能短篇写手 / 题材自适应审核

当用户要写短篇、写番茄/点众/知乎/小程序故事、说「写一篇/写短篇」、或要求过审/去 AI 时：

1. 加载 skill：`super-fanqie-writer/SKILL.md`（name：`super-fanqie-writer`）。  
   - **Grok（主）**：`~/.grok/skills/super-fanqie-writer/`  
   - OpenCode：`~/.config/opencode/skills/` 或项目 `skills/`  
   - Claude：`~/.claude/skills/`  
   - QoderWork：`~/.qoderwork/skills/`  
   - WorkBuddy：`~/.workbuddy/skills/`  
   - Codex：`~/.codex/skills/`
2. **未指定题材**：先按 `market_scan_protocol.md` **联网扫近一周热门短篇类型** → `market_recommend.py` 推荐 → **等用户选序号**。
3. **选定题材后、正式开跑前**：只确认一次对标来源（内置 99 篇 / 用户显式本地拆文档）；用户已说明时不重复问。
4. 已指定题材：跳过扫榜，先走对标来源预检，再自动成稿。
5. 严格按写作要求、对标引用、逐章落盘和 `final_gate --strict`；审核画像由题材 + 平台解析，默认 `generic_short`，世情证据流才进入 `social_evidence_miniapp`。
6. 章数/总字数：用户指定优先，否则按选题 plan；正文必须等于 plan 章数。
7. **超高质量交付**：仅 `final_gate --strict` 且 `deliverable=true`/`overall=PASS` 可交用户。
8. **正式交付目录**：写作阶段可用 `./交付` / `./交付目录`；`设定.md` 必须写真实 `标题：...`。strict PASS 后定稿为同级**书名目录**，最终汇报、打开和归档路径必须使用 final_gate 输出 JSON 的 `delivery` 字段；同名目录已存在时不覆盖、不合并、不加序号。

```bash
python3 <SKILL_ROOT>/scripts/profile_resolver.py --genre <当次题材> --platform <目标平台> --json
python3 <SKILL_ROOT>/scripts/market_recommend.py --fallback --out 市场扫榜推荐.md --json
python3 <SKILL_ROOT>/scripts/chaiku_retrieve.py --source builtin --tags <当次标签> --top 8 --json
python3 <SKILL_ROOT>/scripts/final_gate.py --delivery ./交付目录 --skill-root <SKILL_ROOT> --json --strict
```

须完整 skill 目录（scripts + references/chaiku + assets），不可只挂 SKILL.md。  
**不要**另起长篇流水线，除非用户明确要写长篇。
