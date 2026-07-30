# _meta.json Schema（chaiku_analyze.py 管道元数据）

> 本文件定义 chaiku_analyze.py 的 `_meta.json` 数据结构。
> `_meta.json` 是管道元数据 + 结构计数，不放分析内容，只放数字和枚举。

---

## 完整 Schema

```jsonc
{
  "version": "2.0",                    // schema 版本
  "word_count": 5234,                  // 源文字数（init 时填入）
  "genre_detected": "追妻",            // 题材识别；未识别填 "通用"
  "created_at": "2026-07-19T12:00:00Z", // 拆文启动时间（ISO8601 UTC）
  "stages_completed": [2, 3, 4, 5],    // 已完成 Stage，按完成顺序 append
  "last_stage_in_progress": null,      // 当前正在执行的 Stage；空闲为 null
  "structure_counts": {                // Stage 6 完成时一次性写入
    "beats": 5,                        // 结构段数（开端/发展/高潮/结局）
    "hooks": 4,                        // 钩子数
    "setup_clues": 3,                  // 反转铺垫线索数
    "character_archetypes": 3,         // 有反差人物数
    "reusable_structures": 3,          // 可复用手法条数
    "reversal_type": "视角反转"         // 反转类型枚举
  }
}
```

---

## 字段定义

### version
- 类型：`string`
- 值：`"2.0"`
- 说明：schema 版本号
- **注意**：此 `version` 是 chaiku_meta_schema 自身的 schema 版本号，与 skill 的当前版本相互独立，不要混淆。skill 升级时 schema 版本不一定跟随变更。

### word_count
- 类型：`int`
- 说明：源文字数（init 命令时由 `--word-count` 参数填入）

### genre_detected
- 类型：`string`
- 值：题材名称（如 "追妻" / "重生" / "世情" / "悬疑" / "甜宠" / "通用"）
- 说明：Phase 1 题材识别结果；未识别填 "通用"
- 校验：非空

### created_at
- 类型：`string`（ISO8601 UTC 时间戳）
- 说明：拆文启动时间

### stages_completed
- 类型：`list[int]`
- 值：`[2, 3, 4, 5, 6]`（按完成顺序 append）
- 说明：已完成的 Stage 列表。每完成一个 Stage，append 该 Stage 编号。
- 校验：含 6 表示管道已完成

### last_stage_in_progress
- 类型：`int | null`
- 值：当前正在执行的 Stage 编号，或 `null`（空闲）
- 说明：crash safety 用。Stage 开始前置为该编号，完成后清为 null。
- Resume 逻辑：
  - 非空 → 该 Stage 上次中断，从头重跑
  - 为空 → 从 `max(stages_completed) + 1` 开始

### structure_counts
- 类型：`object`
- 说明：Stage 6 完成时一次性写入，验收数值依据

#### structure_counts.beats
- 类型：`int`
- 最低值：4
- 说明：结构段数（开端/发展/高潮/结局）

#### structure_counts.hooks
- 类型：`int`
- 最低值：3
- 说明：钩子数

#### structure_counts.setup_clues
- 类型：`int`
- 最低值：3（`reversal_type=无反转` 时跳过）
- 说明：反转铺垫线索数

#### structure_counts.character_archetypes
- 类型：`int`
- 最低值：2
- 说明：有反差人物数

#### structure_counts.reusable_structures
- 类型：`int`
- 最低值：3
- 说明：可复用手法条数

#### structure_counts.reversal_type
- 类型：`string`
- 枚举值：`视角反转` / `身份反转` / `动机反转` / `时间线反转` / `信息反转` / `认知反转` / `无反转`
- 说明：反转类型。甜宠/喜剧/报应型填「无反转」。
- 特殊：`无反转` 时 `setup_clues` 校验跳过

---

## 写入顺序（crash safety）

1. **Stage N 开始前**：`last_stage_in_progress = N`，写盘
2. **Stage N 文件写完后**：non-empty + 最小长度检查
3. **通过**：清空 `last_stage_in_progress`，append `N` 到 `stages_completed[]`
4. **失败**：`stages_completed` 不动，`last_stage_in_progress` 保留为 `N`
5. **Stage 6 完成时**：先把 `structure_counts` 写入 `_meta.json`，然后才进入验收

---

## CLI 命令与 _meta.json 交互

| 命令 | _meta.json 操作 |
|------|----------------|
| `init` | 创建 `_meta.json`，写入 version/word_count/genre_detected/created_at，stages_completed=[]，last_stage_in_progress=null |
| `start N` | 设置 `last_stage_in_progress = N`，写盘 |
| `complete N` | 校验文件 → 清空 `last_stage_in_progress` → append `N` 到 `stages_completed` |
| `status` | 读取 `_meta.json`，返回管道状态 |
| `validate` | 读取 `_meta.json.structure_counts` 做数值校验 |

---

## 示例

### 初始化后
```json
{
  "version": "2.0",
  "word_count": 8500,
  "genre_detected": "追妻",
  "created_at": "2026-07-19T10:00:00+00:00",
  "stages_completed": [],
  "last_stage_in_progress": null,
  "structure_counts": {}
}
```

### Stage 2 进行中
```json
{
  "version": "2.0",
  "word_count": 8500,
  "genre_detected": "追妻",
  "created_at": "2026-07-19T10:00:00+00:00",
  "stages_completed": [],
  "last_stage_in_progress": 2,
  "structure_counts": {}
}
```

### Stage 2-5 完成
```json
{
  "version": "2.0",
  "word_count": 8500,
  "genre_detected": "追妻",
  "created_at": "2026-07-19T10:00:00+00:00",
  "stages_completed": [2, 3, 4, 5],
  "last_stage_in_progress": null,
  "structure_counts": {}
}
```

### 全部完成
```json
{
  "version": "2.0",
  "word_count": 8500,
  "genre_detected": "追妻",
  "created_at": "2026-07-19T10:00:00+00:00",
  "stages_completed": [2, 3, 4, 5, 6],
  "last_stage_in_progress": null,
  "structure_counts": {
    "beats": 5,
    "hooks": 4,
    "setup_clues": 3,
    "character_archetypes": 3,
    "reusable_structures": 4,
    "reversal_type": "认知反转"
  }
}
```
