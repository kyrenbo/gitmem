# 更新日志

本项目所有显著变更记录在此文件。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.2.0] - 2026-12-08

主题发布：「冷启动」——记忆库不再是空手起家。

### 新增
- **`gitmem import`（冷启动）**：从 git 提交历史提炼教训型初始记忆——保守口径（fix/revert 前缀或根因/治本/踩坑等教训词），feat:/docs: 动作记录不收；默认 dry-run 列候选、`--yes` 才落盘；MCP 侧同步暴露 `memory_import_from_git`（agent 可代用户初始化）
- **`skills/gitmem-usage`**：记忆写作规范 SKILL.md——什么值得记/不值得记、一条好记忆的三段式与中英双标签、使用节奏（含真实教训：中文"编码"匹配不到英文 tag "encoding"）

### 修复
- `gitmem init` 的目录说明 README.md 不再被误报为「坏文件」（doctor/all_entries 跳过 SKIP_FILES）

### 测试
- 61 → 77 tests（import 口径/CLI 端到端/MCP 工具/回归）

### 计划
- 跨仓库全局记忆（`~/.gitmem`）与仓库级记忆（`.agent-memory/`）双层
- LLM rerank 插槽（默认零 AI 依赖不变）

## [0.1.0]

首个版本。

### 新增
- 记忆模型：frontmatter markdown 单文件单条（name/created/last-recalled/recalled-count/tags/decay）
- MemoryStore：upsert/delete/get/rebuild_index（INDEX.md 为派生物）
- 召回引擎：关键词 + 标签 + 互链评分，召回计数与最近召回时间自动增强（越用越强）
- 衰减建议：久未召回低使用记忆 → candidate-forget
- MCP server：memory_recall / memory_write / memory_forget / memory_stats + 开工清单 prompt
- CLI：init / write / recall / list / stats / forget / doctor
