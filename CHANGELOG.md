# 更新日志

本项目所有显著变更记录在此文件。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### 计划
- 从 git commit 历史提炼初始记忆（`gitmem import --from-git`）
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
