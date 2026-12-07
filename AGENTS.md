# gitmem 开发约定

## 项目定位

Markdown 原生的 agent 记忆层。卖点=零向量库、零 API 费、人可读、可 git。
所有设计决策从这个定位推导：**宁可召回弱一点，也不引入重依赖。**

## 工程约定

- 纯标准库优先；唯一运行时依赖是 `mcp>=1.2,<2`（server 需要）
- 不引入 PyYAML：frontmatter 是自格式的简单子集（key: value + tags 列表），手写解析
- Python >= 3.10：可用 `X | None` 注解（不受旧约定约束）
- 改完必须 `python -m pytest -q` 全绿 + `ruff check .` 零错再 commit
- CI 已锁 `ruff==0.17.6`（版本漂移前车之鉴），本地用同一版本
- 测试不碰网络、不碰真实 `~/.gitmem`（store 一律注入 tmp_path）

## 记忆格式约定（核心契约，改动=破坏性变更）

- 一条记忆一个文件：`<name>.md`，frontmatter 字段 name/created/last-recalled/recalled-count/tags/decay
- decay ∈ {keep, fade, candidate-forget}
- INDEX.md 是派生物：只由 store.rebuild_index() 生成，不许手编
- 正文首行=一句话摘要（INDEX 与召回预览用）

## 提交纪律

- 分支 + PR，绝不直接推 main
- 每分支 4-6 个小粒度 commit（核心逻辑 → 中间层 → 测试 → docs）
- commit 信息中文、feat:/fix:/docs:/style: 前缀 + 空行 + 要点列表
