# gitmem

> 给 agent 的、用 git 管的记忆 —— Markdown 原生的记忆层：纯文件、可 diff、人可读。
> Git-native memory for AI agents: plain markdown, human-readable, version-controlled.

[![CI](https://github.com/kyrenbo/gitmem/actions/workflows/ci.yml/badge.svg)](https://github.com/kyrenbo/gitmem/actions/workflows/ci.yml)

## 为什么

向量库记忆（Mem0 等）记完你**不知道它记了什么**。gitmem 反着来：

- 每条记忆 = 一个 markdown 文件（frontmatter + 正文），随时 `cat`、能 diff、能 `git revert` 一次错误认知
- 召回靠**关键词 + 结构化信号**（标签/互链/召回计数），零向量库、零 API 费用
- 记忆有生命周期：`recalled-count` 越用越强，久未召回自动进归档候选——agent 会遗忘才健康
- `git log .agent-memory/` 就是 agent 的成长史

## 形态

| 形态 | 入口 | 给谁用 |
|---|---|---|
| MCP server | `gitmem-mcp` | agent（工具：`memory_recall` / `memory_write` / `memory_forget` / `memory_stats`） |
| CLI | `gitmem <cmd>` | 人（审阅 / 体检 / 归档 / 从 commit 历史导入初始记忆） |
| 格式规范 | `.agent-memory/` 目录结构 | 开放格式：不用本工具、手写 markdown 也是合法用户 |
| Skill | `skills/gitmem-usage/SKILL.md` | 说明书写作规范（什么值得记、怎么写好一条） |

## 快速开始

```bash
pip install -e .
gitmem init                      # 初始化 .agent-memory/
gitmem write --name bare-pytest-syspath \
  --tags ci,pytest \
  --body "裸 pytest 不把 CWD 加 sys.path；CI 统一 python -m"
gitmem recall "CI 测试全挂"       # → 命中上面这条
gitmem-mcp                       # 或以 MCP server 运行挂给 agent
```

## 状态

v0.1.0：核心库（模型/存储/召回/衰减）+ MCP server + CLI。后续：从 git 历史导入初始记忆、跨仓库全局记忆、LLM rerank 插槽（默认零 AI 依赖）。

## License

MIT
