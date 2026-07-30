# CHANGELOG · super-fanqie-writer（超级无敌番茄短篇小说写手 · Grok Build 主 · 六端全量）

## v2.10（2026-07-25）— 12 项质量增强 · 自用验收防漂移

### v2.10 热修（2026-07-30）— 安装/总验收 scrub 运行时缓存

- **`install_verify.py`**：`check_cli_smoke` / `check_retrieve` / `check_version` 后自动 `scrub_runtime_artifacts`（清理 `__pycache__` / `*.pyc` / `.DS_Store`），再跑 `clean_package`；子进程统一 `-B` + `PYTHONDONTWRITEBYTECODE=1`。
- **`run_all_checks.py`**：`py_compile` 后、`health_check` 前与步骤间隙 scrub；unittest 用 `python -B`，避免 `clean_tree` 被验收自身污染。
- **测试**：`tests/__init__.py` 默认不写字节码；`test_docs_consistency` 跑 health 前 scrub；`test_install_verify` 覆盖 scrub 与安装树无残留 pycache；`test_market_recommend` 新鲜信号日期改为相对 `_today()`，避免硬编码过期。

### v2.10 热修（2026-07-27）— 全能短篇定位与题材自适应审核

- **定位修正**：项目全局口径改为全能短篇写作与题材自适应审核引擎；世情 / 婚恋背叛 / 小程序证据流降级为 `social_evidence_miniapp` 支持画像之一，不再作为默认唯一规则。
- **审核画像**：新增 `references/audit_profiles.json` 与 `scripts/profile_resolver.py`；默认 `generic_short`，显式题材 / 平台 / 审核画像可覆盖，低置信度不自动套世情 hard gate。
- **strict 改造**：`final_gate --strict`、`platform_score`、`paywall_check`、`evidence_ladder_check`、`reversal_integrity_check`、`emotion_curve_check`、`delivery_check`、`review_check`、`process_guard` 改为 profile-aware；generic 下不因缺付费点、礼簿证据、公开反杀或书面清算误阻断，世情证据流下保留旧高标准。
- **文档模板去默认世情化**：README / SKILL / 交付模板 / 大纲模板 / 人物卡 / 平台规则 / review rubric / 扫榜协议 / 分发 README 改为“当次题材 + 平台 + audit_profile”口径。
- **防回退**：补充 profile、文档和分发一致性检查；后续自用验收继续通过 `health_check`、`install_verify`、`build_distribution` 与 `run_all_checks` 防漂移。

### v2.10 热修（2026-07-26）— 拆文库扩容至 99 篇

- **资料库增补**：从本地拆文库导入 7 个完整拆解项目，chaiku 由 92 → 99 篇；其中双男主 +5、身份错位整蛊 +1、女频余韵 +1。
- **检索与路由同步**：更新 `chaiku_index.md`、`chaiku_频向路由表.md` 与全局 99 篇口径；补强双男主、双女主、霸总、追妻、火葬场相关检索标签。
- **质量验收**：新导入条目的 `_meta.json` 已规范化，`拆文报告.md` 已去除 AI 腔 blocking，并逐条通过 `chaiku_analyze.py validate --json`。

### v2.10 基线（2026-07-25）— 12 项质量增强 · 自用验收防漂移

- **6 项 hard 门禁进入 `final_gate --strict`**：`format_check` / `dialogue_check` / `beat_density_check` / `chaiku_contract_check` / `plot_node_check` / `reversal_chain_check`，正式成稿仍须 `overall=PASS` 且 `deliverable=true`。
- **5 项 advisory 进入 `platform_score.advisory`**：`villain_karma_check` / `style_anchor_check` / `expectation_check` / `platform_fit_check` / `intro_blurb_check`，只提示报应闭环、文风锚点、期待感、平台适配与导语门面，不改 `score` / `verdict` / `blockers`。
- **新增 `run_all_checks.py`**：一键串联 py_compile、quality_contract、health_check、version_check、install_verify、unittest 与可选 `final_gate --strict`，作为自用总验收入口。
- **自用安装验收链路同步**：`health_check.py` / `install_verify.py` / `build_distribution.py` / `distribution/package-manifest.json` 纳入 12 个新脚本，持续校验六端全量同构、不减配和完整性防漂移。
- **文档与测试同步**：README / SKILL / TESTS / references/INDEX / 六端 README / permissions 示例同步 v2.10；明确仍为 5 件套，质量报告写入既有 `质量终检报告.json/md`，不新增第 6 件必交文件。

## v2.9（2026-07-23）— Grok Build 为主 · 六端全能力不减配

- **主运行时改为 Grok Build**：默认 `install_skill.py --target grok` → `~/.grok/skills/super-fanqie-writer/`；`primary_runtime: grok-build`。
- **六端全量同构**：OpenCode / Claude Code / QoderWork / WorkBuddy / Codex 与 Grok 同一完整树（scripts + 92 篇 chaiku + 全部门禁），**禁止减配**。
- **安装器**：别名 `grok-build` / `claude-code`；`all` 按六端顺序装用户级路径；OpenCode / QoderWork 不可写时回退备选路径。
- **文档**：`runtime-compat.md` 能力对照表六端全 ✅；自用安装验收包 README 默认 Grok 向；附 WorkBuddy / QoderWork 说明。
- **版本**：**v2.9** / 包 **2.9**；测试同步。
- **资料库增补**：新增《白月光与白眼狼》完整拆解（双男主 / 黑道 / 强取豪夺 / 视角反转），chaiku 由 91 → 92 篇；同步索引、路由表、检索标签与自用安装验收 manifest。

### v2.9 全面强化优化（重点项目收口）

- `version_check.py` / `install_verify.py`：以 `_meta.json` 为版本单源，安装后只读验收关键脚本、chaiku、模板、CLI smoke 与自用安装验收包 clean contract。
- `opening_check.py` 新增 `opening_type` 分类；`paywall_check.py`、`evidence_ladder_check.py`、`emotion_curve_check.py` 补齐付费点正文命中、证据/反转阶梯、情绪曲线硬检查。
- `platform_score.py` 输出 100 分平台可投评分卡；`repair_plan.py` 将 strict FAIL actions 归并为五件套文件级改稿顺序，并写入既有质量终检报告。
- `final_gate --strict` 正式纳入 review/opening/paywall/evidence/emotion/platform_score 全链路；strict 仍要求 `overall=PASS` 且 `deliverable=true`。
- `chaiku_retrieve.py` 默认启用确定性多样性重排，第一名保留最高精准分；`--no-diversity` 保留旧排序。
- 新增 `tests/fixtures/e2e_golden_delivery/` 与 `tests/test_e2e_golden_delivery.py`，真实 5 件套黄金样本覆盖 strict PASS 与破坏样本负测；自用验收 manifest 同步黄金样本相关文件。

### v2.9 热修（复审收口）

- manifest 正式名 **`distribution/package-manifest.json`**（废弃 `workbuddy-manifest.json`，构建时删除旧文件防漂移）。
- 自用安装验收包补齐 **`README.opencode.md` / `README.claude.md` / `README.codex.md`**，六端安装说明齐全。
- 工作区 `Agents.md` 标题改为「多端 Skill 开发工作区（Grok 主）」。

### v2.9 强化（短篇质量门禁）

- `opening_check.py` 增加前 100 字事件密度、前三句慢热识别与 `strict_opening`。
- `deai_check.py` 增加短篇情绪卖点保护，避免误杀有具体动作/物件承载的直白情绪。
- `degeneration_check.py` 修复长句复读切分，并扩展工程词泄漏检测。
- `final_gate --strict` 纳入 `review_check` / `opening_check`，S1/S2 审查与开头留人进入正式交付线。
- `delivery_check.py` / `process_guard.py` 强化核心反转、关键物件、小节字段与大纲/正文/plan 节数一致性。
- `health_check.py` / `build_distribution.py` 同步检查新增门禁脚本与自用验收 smoke。

### v2.9 内部合流强化（oh-story 工艺回流）

- `delivery_check.py` 新增目标平台、付费点建议、第一节导语/爆点与正文 `strict_opening` 契约，输出 `platform_contract`。
- `review_check.py` 新增 `--platform` / `--setting` / `--outline`，按番茄/小程序/知乎/generic 平台 rubric 增加 platform 视角 findings。
- `final_gate.py` 调用 `review_check.py` 时传入设定与大纲，终检报告记录平台与 rubric。
- `progress_cli.py` 抽出只读纯函数 `evaluate_final_state()`；`process_guard.py` 对存在的 `progress.json` 做只读连续性检查，不再触发状态写入。
- `过程检查点.md` 模板加入分节连续性记录与伏笔追踪表；`process_guard.py` 保守检查 open/closed 伏笔状态。
- `health_check.py` / 测试 / 文档同步新增契约，保持 5 件套不变。

## v2.8（2026-07-23）— QoderWork 全能力兼容（不减配）

- **QoderWork 一等公民**：安装路径 `~/.qoderwork/skills/super-fanqie-writer/`（项目级 `.qoderwork/skills/`；VM `/root/.qoderwork/skills/`）。
- **`install_skill.py --target qoderwork`**：全量复制 scripts/references/assets；`--target all` 含 QoderWork。
- **frontmatter 对齐 QoderWork 规范**：`name: super-fanqie-writer`（小写+连字符）；新增 `description_zh`；`metadata.qoderwork.requires.bins: [python3]`。
- **文档**：`references/runtime-compat.md` 能力对照表加入 QoderWork（扫榜/检索/门禁/91 篇库全 ✅）；`distribution/README.qoderwork.md` + `permissions-example.qoderwork.json`。
- **自用安装验收包**：`build_distribution` 白名单附带 QoderWork README/权限示例；版本 **2.8**。
- **测试**：`tests/test_install_skill.py`（目标解析、frontmatter slug、全量复制不减配）。
- **不减配声明**：任意运行时安装物与开发源同构，禁止只拷 SKILL.md 冒充交付。

## v2.7（2026-07-22）— 重点项目全面收口

- **标题检测**：跳过 `###` 节标；优先读「标题：」/`#` 标题；`check_all --title` + final_gate 从设定.md 注入书名。
- **终检落盘**：`run_final_gate` / CLI 均写入 `质量终检报告.json` + `质量终检报告.md`（含 deliverable）。
- **复读阈值**：process_guard 章内机械复读改为 32 字片断≥8 次，减少误杀。
- final_gate 内 check_all 默认 `--no-review --no-deai`（去AI/质量由独立硬步骤负责）。
- **黄金夹具**：测试正文去复读/去排比/HIGH 标题；`--strict` 全链路 **`deliverable=true`** 可回归。
- 文档对齐 v2.7（README / TESTS.md / SKILL 交付清单）。
- **审计补强**：`final_gate` 标题注入对齐 delivery（bullet 可选 + `## 标题` 块）；`progress_cli final-state` 的 `ready_for_gate` 须章写满且已绑定检索或用户选题。
- **progress_cli**：全部子命令接受 `--json`（agent 统一传参不再 `unrecognized arguments`）。

## v2.6.2（2026-07-22）— 超高质量可交付性修复

- **修复**：`--strict` 不再因 `check_all` 开场/标题启发式 **WARN** 永远无法 `deliverable=true`（标题扫正文易误报 LOW）。
- 超高质量硬门槛保持：`process_guard` / `delivery` / `deai` / `flavor` / `degeneration` 必须 **PASS**；check_all **仅 FAIL 阻断**，软提醒仍输出。
- 禁止 `--strict --no-soft` 不变。

## v2.6.1（2026-07-22）— 超高质量交付：不达标即不合格

- **`final_gate --strict` = 超高质量唯一合格线**：仅 `overall=PASS` 且 **`deliverable=true`** 可交用户。
- deai/flavor/degeneration/delivery 的 WARN/FAIL 在 strict 下抬 FAIL。
- 禁止 `--strict --no-soft`；行动清单含不可交付说明。

## v2.6（2026-07-22）— 去 AI / 真人网文质量硬门槛

- **deai_check 加严**：禁用词 >8/千字 或 blocking≥2 或 gate_issues≥3 → **FAIL**；扩充作文腔词表。
- **flavor_check 强化**：短句节奏、动作白描、AI 套句扣分；PASS≥72 / FAIL<55。
- **final_gate --strict**：deai/flavor/degeneration **FAIL 抬硬**；deai **WARN 且仍有 blocking** 也抬硬。
- **process_guard**：正文 AI 心理/表情/升华套句硬拦。
- **SKILL**：交付铁律表 + 改稿循环；禁止 `--no-soft` 正式交付。

## v2.5.2（2026-07-22）— 重点项目零瑕疵收口

- **节号连续**：`process_guard` 要求 `###1…N` 连续，禁止跳号。
- **final_gate**：有选题时自动把字数门禁收到 plan 目标 **85%–115%（CJK）**。
- **progress_cli**：`init` 默认读 `用户选题.json` 章数/标签/字数；无选题时默认 **10** 章（非 12）；claim/complete 校验章号与单章字数。
- **口径声明**：plan `target_chars`=CJK；单章=含标点；样本原文加执行覆盖说明。
- **delivery_check** 复用 `load_writing_plan`。

## v2.5.1（2026-07-22）— plan 硬对齐

- **`process_guard`**：读取 `用户选题.json` / `progress.json`；**正文章数必须 = plan 章数**；全文 CJK 须在目标约 **85%–115%**；检查点分章表行数 ≥ plan 章数。
- **`delivery_check`**：正文/大纲节数与选题 plan 不一致 → **FAIL**。
- 堵住「plan 22 章、正文只写 10 章仍过门禁」漏洞。

## v2.5（2026-07-22）— 扫榜推荐 + 选定后一气呵成

- **默认入口**：用户说「写一篇/写短篇」等未点题材时，**先联网扫近一周热门短篇类型**并推荐最易爆选项；用户选定后 **一次性写完全文交付，过程禁止再问**。
- 新增 `references/market_scan_protocol.md`（扫榜 query、推荐模板、全自动流水线、禁止清单）。
- 新增 `scripts/market_recommend.py`：结构化扫榜 JSON / 离线基线 / 输出 `市场扫榜推荐.md` / `--select` 锁定 `用户选题.json`。
- **体量按类型规划（非固定 12 章）**：`infer_scale` 按频向给出目标字数；用户 `--chapters` / `--target-chars` 优先；落盘 `写作体量计划.md`。
- **先定总字数再反推章数**：`chapters_from_target_chars`；单章 800–1400 约束下，3 万字至少约 22 章（禁止 15 章硬塞 3 万）。章数上限规划至 30。
- `SKILL.md` 入口路由改为「阶段 A 扫榜 → 阶段 B 全自动」；AGENTS.snippet 同步。
- 与现有门禁兼容：一气呵成不问用户，**不豁免** process_guard / final_gate。

## v2.4.1（2026-07-22）— 全量收紧门禁

- **`delivery_check`**：升级为 **5 件套**，强制 `过程检查点.md`；缺文件/缺检索 JSON → FAIL；缺摘录 → WARN。
- **`final_gate --strict`**：`degeneration` / `deai` 的 FAIL **抬 overall FAIL** 并 exit 1；接入 `flavor_check`。
- **`flavor_check.py`**：番茄味启发式（开场冲突/证据/对白/断钩/余韵），软检。
- **`progress_cli.py`**：轻量进度状态机（init/claim/complete/status/final-state），可续写。
- **`chaiku_retrieve`**：修复标签过宽（退婚不再吞并整池婚恋）；偏好频向加权。
- 模板 / SKILL / 测试同步；全套回归。

## v2.4（2026-07-22）— 终检收敛 · 确定性检索 · 包体瘦身

- **`scripts/chaiku_retrieve.py`**：按标签对 91 篇 chaiku 确定性打分排序，输出 `selected_names` JSON，供过程检查点粘贴。
- **`scripts/final_gate.py`**：一键串跑 process_guard → check_all → degeneration → deai → delivery_check；支持 `--strict`（FAIL→exit 1）与 `--no-soft`。
  - **热修**：兼容 deai/degeneration 输出的 **JSON 数组**（此前按 dict 取值会 `AttributeError` 崩溃，完整终检不可用）。

- **`process_guard` 加强**：
  - 每章 ≥3 句对白；证据媒介词密度；28 字片断机械复读
  - **强制绑定** `chaiku_retrieve` 结果（A 主对标 ⊆ selected_names）
  - 摘录核验聚焦「原文摘录」，避免 JSON 字段误伤
  - `--strict` 退出码
- **SKILL.md 瘦身**：入口收敛为 4 条命令 + 5 步流程；细则外链 references。
- **自用安装验收包**：默认 **不含 `tests/` / TESTS.md**；版本 **v2.4**。
- **模板**：`过程检查点.md` 要求粘贴检索 JSON + final_gate 摘要。
- **测试**：`test_chaiku_retrieve` / `test_final_gate` 黄金夹具 + 造假 FAIL；process_guard 回归同步。

## 反偷懒 / 反幻觉加固（2026-07-22）

- 针对 DeepSeek 等「幻觉重、跳步、缩章缩字、口头声称已执行」的模型：新增 `references/anti_lazy_hallucination.md`。
- 新增/加强确定性门禁 `scripts/process_guard.py`：
  - 章数≥10、节 800–1400、全文 8000–30000
  - 缩水话术 + **大纲腔**黑名单
  - **逐章对话/段落/断钩**；相邻章复制粘贴检测
  - chaiku / sample 路径真实存在
  - **原文摘录必须在引用篇原文中可检索**（防假金句）
  - 强制 `过程检查点.md` + 设定/检查点引用交集
- `SKILL.md` **§3.0 总闸**；逐章写作；终检先 `process_guard`。
- 模板 `过程检查点.md`；`tests/test_process_guard.py` 回归。

## 跨运行时兼容（2026-07-22）

- **主交付 WorkBuddy**，完整兼容 **Grok Build / OpenCode / Codex / Claude Code / 通用 Agent**。
- 新增 `references/runtime-compat.md`（安装路径表、命令约定、能力对照、验证步骤）。
- 新增 `scripts/install_skill.py`：`--target workbuddy|grok|claude|codex|opencode|agents|all`。
- 新增 `distribution/AGENTS.snippet.md`（OpenCode/Codex/通用并入 `AGENTS.md`）。
- `SKILL.md` 增加跨运行时专章；`user-invocable: true`（Grok slash）；frontmatter `metadata.runtimes`。
- `permissions-example.json` 覆盖多运行时 skill 路径；脚本一律 `__file__` 自定位，不依赖 `{SKILL_DIR}` 才能跑。
- README / 自用安装验收包 README / `_meta.json` 同步多端说明。

## 写作纪律升级（2026-07-22）

- **写作要求模版化**：内置 `references/写作要求参考样本.md`（与用户样本一～七同构）；`writing_requirements.md` 按模版重写为执行手册（首章四段、双档章字数拆解、每200字爽点、合谋三层、金手指双配置、人设六条、红线七条）。
- **默认配方落地**：重生复仇 + 真假千金 + 婚姻背叛/合谋 + 弱金手指 + 阶梯团宠 + 女频余韵；全文 **10–15 章 / 1.0–1.5 万**；`outline_template.md` 按此对齐。
- **资料库引用**：按需求全局检索 91 篇；`设定.md` **## 资料库引用** 固定字段；`delivery_check` 缺则 FAIL；`chaiku_retrieval.md`。
- **字数硬门禁**：单章 **800–1400**（`section_check` **FAIL**）；全文硬限 8000–30000、目标 1.0–1.5 万。
- **文风**：真人网文感、禁生僻字、禁 AI 腔；`deai_methods.md` 同步。
- **SKILL.md** 第 0–3 步与硬规则按模版一～七改写。

## 质量全修（2026-07-22）

- **开头分析**：为缺原生开头的篇目统一写入「开头分析（深锚点）」（钩子类型 / 前50·100字 / 证据媒介 / 留人原因 / 可复用动作 / 原文锚点），移除「深锚点补全」半成品段。
- **写作手法**：重写 8 篇模板补全手法为结构完整版（POV/句式/对话/信息控制/本篇招式/禁忌），保留原拆解要点附录。
- **情节节点**：`妻子的第二个手机` 从章节摘要+故事线提炼完整 N 节点与证据阶梯。
- **题材重标**：修正通用误标；新增路由分组「末世脑洞 / 民俗怪谈 / 悬疑」；主频向清单同步。
- 重建 `chaiku_index.md`、`chaiku_频向路由表.md`、SKILL 深锚点表（共 91 篇）。

## 资料库重建（2026-07-22）

- 自 `WorkBuddy小说/拆文库` **内置导入 91 篇**完整拆解到 `references/chaiku/`（非外链引用，安装即可离线用）。
- 规范化：统一 `原文/` + `拆文报告.md` + `写作手法.md`/`文风.md` + `情节节点.md` + schema 2.0 `_meta.json`；清理本机绝对路径。
- 残缺补全：缺失「开头分析」的报告补深锚点段（含前 50/100 字原文切片）；偏短写作手法/情节节点按模板补全。
- 重建 `chaiku_index.md`、`chaiku_频向路由表.md`，同步 SKILL 深锚点必读清单（8 频向）。
- 题材归类覆盖婚恋背叛/重生复仇/金手指/假千金团宠/亲密圈合谋/身份错位/女频余韵/男频做局等。

## 重命名（2026-07-22）

- 技能展示名：**世情炸裂短篇写作** → **超级无敌番茄短篇小说写手**
- 安装 / 包内顶层目录 slug：`novel-writer-dahai` → `super-fanqie-writer`
- 自用安装验收包文件名：`超级无敌番茄短篇小说写手-v2.3-WorkBuddy版.zip`
- 文风口径表述：世情炸裂风 → 番茄短篇风（写作规则与脚本逻辑未改）
- 历史版本条目中的旧路径已随文案同步，语义以本条为准

## v2.3

- **18 篇 chaiku 入库**：`references/chaiku/` 从 29 篇扩充到 47 篇，覆盖婚恋背叛/重生复仇/金手指爽文/假千金团宠/亲密圈合谋等频向。入库时清理了 2 个项目的 `_archive_*` 子目录，排除 `.DS_Store`，`_meta.json` schema 与现有一致。
- **新增 2 个频向**：金手指爽文（4 篇支撑：弹幕/读心/系统金手指前置预警 + 反杀节拍）、假千金团宠（3 篇支撑：真假千金身份错位 + 团宠打脸 + 拒绝雌竞）。`check_all.py` 四张词表（`TONE_KEYWORDS` / `TONE_SAMPLE` / `TONE_STRONG` / `TONE_TITLE_TEMPLATES`）全部同步新增。
- **写作流程改造（核心新要求）**：SKILL.md §3.1 第 1 步从「读双层锚点」改为「按频向强制读 2-3 篇 chaiku 深锚点」，加「深锚点必读清单」表格（频向 → 必读篇目 → 每篇学什么）。§3.2 新增硬规则 #0：「写稿前必读 2-3 篇深锚点，少读一篇不许写」。`chaiku_频向路由表.md` 速查段从「至少深读 1 篇」改为「至少深读 2-3 篇」，每个频向列出 2-3 篇首选深锚点。
- **配套内容**：
  - 新增 `genre_styles/假千金团宠.md` 题材包（核心情绪/标题公式/开篇范式/钩子母题/招式库/节奏骨架/深锚点篇目）。
  - 现有题材包补充新洞察：`追妻火葬场.md` 补「婚前冷静抽身」招式、`宅斗宫斗.md` 补「读心金手指隐忍反杀」招式、`复仇打脸.md` 补「舆论证据链反杀」招式。
  - 新增 3 篇 assets 样稿锚点：`sample_弹幕反杀绿茶.md`（金手指爽文）、`sample_假千金团宠反杀.md`（假千金团宠）、`sample_婚礼退婚冷静抽身.md`（婚恋背叛/追妻火葬场）。样稿总数 7→10。
  - `casebook.md` 新增 §十一-十四 四组技法：金手指前置预警+反杀节拍、假千金雌竞误判+团宠打脸、婚礼退婚当场抽身+事后清算、舆论反杀证据链+公开施压。
- **索引与导航同步**：`chaiku_index.md`（29→47 篇，按题材分组加 18 条目）、`chaiku_频向路由表.md`（6→8 频向，18 篇归入对应频向）、`INDEX.md`（chaiku 数量/样稿数量/频向数同步）、`SKILL.md`（chaiku 数量/样稿数量/深锚点必读清单/硬规则同步）。
- **新增 ~12 项测试**（频向识别 4 项 + 样稿回归 subTest），总计 354 项全 PASS（v2.2 基线 342 + v2.3 新增 12）。
- **文档同步更新**：SKILL.md / README.md / TESTS.md / INDEX.md / CHANGELOG.md / _meta.json / distribution/README.workbuddy.md / distribution/permissions-example.workbuddy.json / build_distribution.py 版本号同步 v2.3。

### v2.3 技术决策

- 18 篇 chaiku 入库用 rsync 排除 `.DS_Store` + `_archive_*`，保持 `_副本` 后缀命名一致。
- 金手指爽文频向的 `TONE_STRONG` 用「弹幕/读心/金手指/靠弹幕/靠读心/神豪」做强信号词，避免与「反杀」等泛词冲突。
- 假千金团宠频向的 `TONE_STRONG` 用「假千金/真千金/团宠/雌竞/大佬舅舅」，避免与泛词「豪门/千金」冲突。
- 身份错位整蛊频向仍无专属 chaiku，在路由表标注「写时必读婚恋背叛 2-3 篇深锚点」补足。
- 深锚点必读清单表格在 SKILL.md §3.1 第 1 步，按 8 频向各列 2-3 篇首选 + 每篇学什么。

## v2.2

- **借鉴 oh-story 4 skill**（story-review / story-deslop / story-short-analyze / story-short-write），新增 4 模块：
  - 模块1：多视角对抗审查（`review_check.py`）—— 4 视角扫描（结构/角色/文字/一致性）+ Findings Schema（S1-S4）+ verdict + solo 模式。接入 check_all 第 7 件套。
  - 模块2：去 AI 7 Gate（`deai_check.py` + `degeneration_check.py`）—— 6 类 blocking 确定性检测 + 6 项量化指标 + 轻/中/重阈值 + verdict。接入 check_all 第 8 件套。
  - 模块3：动态拆解管道（`chaiku_analyze.py`）—— Stage 2-6 串行编排 + _meta.json schema + crash safety + resume + 验收（AI腔自检/数值校验/BLOCK项扫描）。
  - 模块4：情绪目标 + 题材风格包 —— 6 类情绪矩阵 + 情绪反推剧情方法 + 10 题材风格包 + 钩子设计手册 + 反转工具箱。
- **新增 4 个复测脚本**（stdlib-only，Python3 运行）：
  - `review_check.py`：多视角对抗审查（4视角 + Findings Schema + PASS/WARN/FAIL，advisory）
  - `deai_check.py`：去 AI 7 Gate 检测（6类blocking + 量化打分 + PASS/WARN/FAIL，advisory）
  - `degeneration_check.py`：模型退化检测（复读/截断/工程词/占位符 + PASS/WARN/FAIL，advisory）
  - `chaiku_analyze.py`：动态拆解管道编排器（Stage管理 + _meta.json + resume + 验收）
- **check_all.py 升级八件套**：串接 review_check（第7件套）+ deai_check（第8件套），report 新增 review/deai 字段，--no-review / --no-deai 可跳过。
- **deai_methods.md 升级 7 Gate 体系**：从 5 条经验法则升级为 7 Gate 门禁（A禁用词/B句式/C心理/D节奏/E对话/F结尾/G解释腔）+ 6项量化指标 + 删除比例上限 + 白名单。
- **新增 12 个 references 文件**：review_rubric.md / review_findings_schema.md / chaiku_pipeline.md / chaiku_meta_schema.md / emotion_targets.md / hooks.md / reversal_toolkit.md + genre_styles/（10 题材包）。
- **SKILL.md §3.1 加情绪反推前置步骤**（第0步：定情绪目标 → 反推剧情）。
- **新增 ~56 项测试**（4 个新测试文件），总计 342 项全 PASS（v2.2 首发 318 项，后续 test_cover_prompt/test_smoke/test_utils_cjk 又补 24 项达到 342）。
- **文档同步更新**：SKILL.md / README.md / TESTS.md / INDEX.md / CHANGELOG.md / _meta.json / permissions-example.json 版本号同步 v2.2。

### v2.2 技术决策

- oh-story 的 agent 派生机制不照搬 —— 全部用 solo 模式，主线程 inline 执行。
- review_check verdict 阈值：PASS（S1/S2 0-2）/ WARN（S2/S3 3-5）/ FAIL（S1 或 S3≥6），advisory 退出码。
- deai_check 与 audit_check 区分：audit 是过审红线（露骨/擦边），deai 是 AI 味量化。
- chaiku_analyze.py 是编排脚本，不做实际拆解（由 LLM 做），只做 Stage管理 + 落盘 + 校验。
- check_all 测试默认 --no-review --no-deai（保持 262 旧测试向后兼容）。

## v2.1

- **字数纪律调整**：默认区间 1.0万-2.3万 → 8000-30000，新增节级字数检测（默认 800-1500 含标点口径）。
- **新增 5 个复测脚本 + 1 个共享模块**（stdlib-only，Python3 运行）：
  - `utils_cjk.py`：共享模块（CJK 字数口径 count_chars / 含标点口径 count_chars_with_punct / ###N. 切分 split_sections / 文件读取 load_text）
  - `section_check.py`：节级字数检测（###N. 切分，含标点口径，OK/WARN，advisory）
  - `label_check.py`：标签校验（比对标签词表，PASS/FAIL）
  - `label_recommend.py`：标签推荐（5 维各 5 候选共 25 个，流量权重 × (1+频向匹配+文本命中)）
  - `cover_prompt.py`：封面生图提示词（关键词选风格 二次元/超写实，输出 prompt+负面词）
  - `delivery_check.py`：交付校验（当时为设定/小节大纲/正文/标签；v2.9 已升级为 5 件套，含过程检查点，PASS/WARN/FAIL）
- **check_all.py 升级六件套**：串接 section_check 为第 6 维，节级 WARN 归 soft 不升 FAIL，report 新增 section 字段。
- **wordcount.py 增强**：import utils_cjk（保持 CJK/WORD/count_chars 属性可访问），默认 8000-30000，新增 --section 节级明细模式。
- **新增标签词表**：`references/标签词表.md`（番茄短故事可选标签池，5 维 100 词，逐个标注频向）。
- **新增封面提示词模板**：`assets/cover_prompt_template.md`（超写实/二次元两套骨架 + 通用负面词）。
- **新增当时版交付模板**：`assets/delivery_template/`（设定.md / 小节大纲.md / 正文.md / 标签.txt；后续 v2.9 已升级为 5 件套，含过程检查点）。
- **新增 ~50 项测试**（5 个新测试文件），总计 ~215 项全 PASS。
- **文档同步更新**：SKILL.md / README.md / TESTS.md / INDEX.md / permissions-example.json 版本号同步 v2.1。

### v2.1 技术决策

- 两套字数口径不可混用：全篇 count_chars（CJK 1字+英数串 1词，标点不计）/ 节级 count_chars_with_punct（所有非空白字符含标点）。
- ###N. 切分正则 `^###(\d+)\.`（MULTILINE），marker 行不计入节文本。
- 标签推荐流量权重：启发式（维度基础权重 × (1+频向匹配加分+文本命中加分)）。
- delivery_check 调 label_check subprocess（+0.1s 可接受）。
- 封面负面词硬编码（对齐 audit_redline）。
- 节级 WARN 不升 FAIL（advisory）。

## v2.0

- 从 novel-writer-v1 fork 改造为番茄短篇风短篇写作引擎，适配 WorkBuddy 运行时。
- 新增 6 个复测脚本（stdlib-only，Python3 运行）：
  - `wordcount.py`：字数口径 + 达标判定（OK / SHORT / LONG）
  - `audit_check.py`：过审自检（硬红线 FAIL / 软提醒 NEED_FIX / --strict 升级）
  - `opening_check.py`：开场炸裂度（五维计分 HIGH / MEDIUM / LOW）
  - `title_check.py`：标题三要素（施害者 + 极端行为 + 我反手，不够炸自动给 2-3 个候选替换标题）
  - `ending_check.py`：结尾清算 + 余韵（HIGH / MEDIUM / LOW）
  - `check_all.py`：一键五件套 + 频向识别 + 标题公式/候选推荐 + 行动清单（PASS / WARN / FAIL）
- 新增 7 篇同调性样稿锚点（`assets/sample_*.md`，标题 / 开头切片 / 结尾切片）：
  - 5 篇提取自真实成稿：婚礼翻礼簿 / 退婚翻账册 / 高铁重生撕绿茶 / 一车烂菜做局反杀 / 大婚当街退婚
  - 2 篇新题材原创示范：亲密圈合谋流量背叛 / 身份错位婚礼整蛊
- 新增弹药库（`references/`）：
  - `platform_rules.md`：平台规则 + 实时榜单（刷新于 2026-07-19）
  - `casebook.md`：拆文库 / 点众对标提炼的可复用技法
  - `chaiku/`：29 篇完整拆解项目（原文 + 拆文报告 + 写作手法 / 情节节点 / 概要 / 文风 / 角色 / 设定），已内置随 skill 自用同步
  - `dianzhong_*.md`：点众对标 6 份拆解报告
  - `pacing_conflict.md`：炸裂节奏 / 矛盾手册
  - `audit_redline.md`：过审红线明细
  - `deai_methods.md`：去 AI 化方法
  - `INDEX.md`：总导航 + 词表同步须知
- 补齐 165 项回归测试（8 个测试文件），覆盖 6 脚本核心判定逻辑 + CLI 行为 + ERR 路径 + 7 样稿回归锚点，全部 PASS。
- 加 MIT LICENSE，frontmatter / `_meta.json` 补 `author: laishengyu` / `license: MIT`。

### v2.0 优化（自用安装验收准备）

- 修复 `check_all.py` `read_text()` 无 try/except 导致传不存在文件崩溃的 bug；对齐其他 5 脚本的 ERR 兜底风格，文件不可读时返回空串，子脚本各自报 ERR，综合判定 FAIL。
- 清理 `references/chaiku/` 14 个 `_meta.json` 中的本机绝对路径，改为相对文件名。
- 删除 `references/chaiku/妻子的第二个手机_副本/_progress.md`（story-long-analyze 残留）。
- 清理 `_meta.json` note 字段内部痕迹，改写为对外说明。
- 删除根目录 `.DS_Store`。
- `TESTS.md` 硬编码路径改为 `/path/to/super-fanqie-writer`。
- 补 `distribution/` 目录（`README.workbuddy.md` + `workbuddy-manifest.json` + `permissions-example.workbuddy.json`）。
- 补根目录 `permissions-example.json`（python3 白名单）。
- `references/INDEX.md` chaiku 描述从「外部路径，不复制原文」改为「已内置随 skill 自用同步」。
- `references/platform_rules.md` §九「暂无同调性样稿锚点——后续补样稿」改为「已有 2 篇原创示范样稿」。
- `SKILL.md` §3.3 补退出码语义说明。
- `references/chaiku/出狱后发现妻子怀孕五个月_副本/拆文报告.md` 「待补」小节标题改为「复用注意」。
- 5 篇真实样稿删除「推荐语：暂无 / 长书名：暂无」占位字段。
- 2 篇短样稿扩写到 2KB+，补完整开头切片与结尾切片。
- `assets/sample_婚礼翻礼簿.md` 开头切片截断处补「...（省略 N 字）」标记。
- 补 30 项 ERR 路径测试（不存在文件 / 空文件 / GBK 编码 / 目录，含 check_all `read_text` 兜底验证），总计 165 项全 PASS。
