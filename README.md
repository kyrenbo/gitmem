# gitmem

> 给 agent 的、用 git 管的记忆 —— Markdown 原生的记忆层：纯文件、可 diff、人可读。
> Git-native memory for AI agents: plain markdown, human-readable, version-controlled.

[![CI](https://github.com/kyrenbo/gitmem/actions/workflows/ci.yml/badge.svg)](https://github.com/kyrenbo/gitmem/actions/workflows/ci.yml)

## 为什么

向量库记忆（Mem0 等）记完你**不知道它记了什么**。gitmem 反着来：

- **一条记忆 = 一个 markdown 文件**：随时 `cat`、能 diff、能 `git revert` 一次错误认知
- **召回零费用**：关键词 + 标签 + 互链评分，零向量库、零 API 费用；整段子串匹配天然支持中文
- **记忆有生命周期**：命中自动记账（`recalled-count` 越用越强），久未召回进归档候选——agent 会遗忘才健康
- **成长史**：`git log .agent-memory/` 就是 agent 学会了什么的完整时间线

## 形态

| 形态 | 入口 | 给谁用 |
|---|---|---|
| MCP server | `gitmem-mcp` | agent（`memory_recall` / `memory_write` / `memory_forget` / `memory_stats` + 开工清单 prompt） |
| CLI | `gitmem <cmd>` | 人（审阅 / 体检 / 归档 / 召回） |
| 格式规范 | `.agent-memory/` 目录结构 | 开放格式：不用本工具、手写 markdown 也是合法用户 |

## 快速开始

```bash
pip install -e .

# 人的视角（默认 local：当前仓库下建 .agent-memory/；--scope global 建全局 ~/.gitmem）
gitmem init
gitmem write --name bare-pytest-syspath --tags ci,pytest \
  --body "裸 pytest 不把 CWD 加 sys.path；治本：根 conftest.py + CI 统一 python -m"
gitmem recall "CI 测试全挂"
gitmem doctor

# 冷启动：从现有仓库的提交历史提炼初始记忆（默认 dry-run，--yes 才落盘）
gitmem import /path/to/your-repo            # 只列候选
gitmem import /path/to/your-repo --yes      # 确认写入

# agent 的视角（MCP 配置）
# { "mcpServers": { "gitmem": { "command": "gitmem-mcp" } } }
```

挂上 MCP 后约定三步（server 自带 prompt 引导）：**开工先 `memory_recall` 查旧账 → 干活 → 收工 `memory_write` 记新账**。

### 记忆 vs git log（常见疑问）

commit 记「做了什么」，记忆记「学到了什么」。环境事实、协作偏好、跨仓库约定、
调研结论——这些没有 diff 的知识写进 commit 是污染，是 gitmem 的宿主；
`import` 只从历史里捞教训型 commit（fix/根因/治本口径），其余知识靠日常 `write` 积累。

## 双层记忆

记忆分两层，各管各的事：

- **local**：`<repo>/.agent-memory/`——项目相关（这个仓库的坑、约定），随仓库 git 化，`git log` 就是成长史
- **global**：`~/.gitmem/`（`GITMEM_ROOT` 可改）——跨项目（环境事实、用户偏好、工具通病）

合并规则：同名条目 **local 覆盖 global**（项目上下文优先）；`recall_all` 双层召回按相关度合并排序。
CLI 用 `gitmem init --scope local|global` 初始化对应层；双层聚合见 `gitmem.layers.DualLayer`。

## 记忆格式

一条记忆一个文件（`.agent-memory/<name>.md`）：

```markdown
---
name: bare-pytest-syspath
created: 2026-12-07
last-recalled: 2026-12-20
recalled-count: 3
tags: [ci, pytest]
decay: keep
---
裸 pytest 不把 CWD 加 sys.path，本地绿 CI 全挂。

治本：根 conftest.py + CI 统一 python -m。
关联：[[ruff-version-drift]]
```

`INDEX.md` 是派生物（由工具生成勿手编）；正文 `[[互链]]` 自动纳入体检（断链检测）。

## 设计取舍（诚实边界）

- 召回是**关键词+结构化匹配**，非语义检索——精确词命中强，同义改写弱（v0.2 留 rerank 插槽，默认零 AI 依赖不变）
- 记忆质量靠写入把关（prompt 引导"只记学到的"），不做自动事实抽取——**宁缺毋假，假记忆比没记忆更害人**
- 仓库级/全局级双层已落地（`DualLayer` + CLI `--scope`）；MCP server 当前接全局层，双层路由规划中

## 状态

v0.2.0：核心库 + MCP server（5 工具）+ CLI（8 子命令，含 `import` 冷启动）+ 写作规范 skill，77 tests。
main 已合入：双层记忆（`DualLayer` + CLI `--scope`），85 tests。
规划中：MCP 双层路由、LLM rerank 插槽（默认零 AI 依赖不变）、衰减自动归档。

## License

MIT
