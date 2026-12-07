"""gitmem MCP server：把记忆层以工具形式暴露给任何 agent。

存储根：环境变量 GITMEM_ROOT（默认 ~/.gitmem，全局记忆）。
工具设计原则（宁缺毋假）：
- memory_write 是 upsert，返回落盘路径——agent 修正记忆是常态
- memory_recall 返回格式化文本（name/score/摘要/正文截断），记账副作用自动发生
- memory_forget 是硬删；衰减类软操作走 CLI 的 doctor
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .model import MemoryEntry, slugify
from .recall import recall as _recall
from .store import MemoryStore

mcp = FastMCP(
    'gitmem',
    instructions='Markdown 原生 agent 记忆：开工先 memory_recall 查旧账，'
                 '收工把新踩的坑/新结论 memory_write 下来。',
)


def _store() -> MemoryStore:
    root = Path(os.environ.get('GITMEM_ROOT', Path.home() / '.gitmem'))
    return MemoryStore(root)


@mcp.tool()
def memory_recall(query: str, limit: int = 5) -> str:
    """按查询召回相关记忆（命中自动记账，越用越强）。

    开工前先查旧账再动手——之前踩过的坑、定过的约定都在这里。

    Args:
        query: 关键词（中英文均可，整串子串+分词双路匹配）
        limit: 最多返回条数
    """
    results = _recall(_store(), query, limit=max(1, min(limit, 20)))
    if not results:
        return f'没有命中「{query}」相关记忆。'
    lines = []
    for entry, sc in results:
        lines.append(f'## {entry.name}（相关度 {sc:.1f}，被召回 {entry.recalled_count} 次）\n'
                     f'{entry.body[:400]}')
    return '\n\n'.join(lines)


@mcp.tool()
def memory_write(name: str, body: str, tags: str = '') -> str:
    """写入/更新一条记忆（upsert）。

    只记「学到的」：坑的根因与防法、定过的约定、用户的偏好、外部事实。
    不记流水账。正文首行写一句话摘要。

    Args:
        name: 记忆名（唯一键，如 bare-pytest-syspath）
        body: 正文；首行=一句话摘要；关联旧记忆用 [[名字]]
        tags: 逗号分隔的主题标签（如 ci,pytest）
    """
    tag_list = [t.strip() for t in tags.split(',') if t.strip()]
    entry = MemoryEntry(name=slugify(name), body=body.strip(), tags=tag_list)
    path, created = _store().write(entry)
    _store().rebuild_index()
    verb = '新建' if created else '更新'
    return f'已{verb}记忆 {entry.name} → {path}'


@mcp.tool()
def memory_forget(name: str) -> str:
    """删除一条记忆（硬删；项目废弃/认知作废时用）。"""
    existed = _store().delete(slugify(name))
    _store().rebuild_index()
    return f'已删除 {name}' if existed else f'记忆不存在: {name}'


@mcp.tool()
def memory_stats() -> str:
    """记忆库统计：总数/健康体检（坏文件/断链/衰减候选/久未召回）。"""
    store = _store()
    entries = store.all_entries()
    report = store.doctor()
    lines = [f'共 {report["total"]} 条记忆。']
    if report['broken_files']:
        lines.append(f"坏文件 {len(report['broken_files'])} 个：{report['broken_files']}")
    if report['broken_links']:
        lines.append(f"断链：{report['broken_links']}")
    if report['decay_candidates']:
        lines.append(f"衰减候选：{report['decay_candidates']}（可用 memory_forget 清理）")
    if not entries:
        lines.append('记忆库是空的——干完活记得 memory_write。')
    return '\n'.join(lines)


@mcp.tool()
def memory_import_from_git(repo_path: str) -> str:
    """从 git 仓库提交历史提炼教训型初始记忆（dry-run 列候选）。

    筛选保守口径：fix/revert 前缀或 message 含根因/治本/踩坑等教训词。
    只列候选不落盘——把候选名报给用户，经确认后逐条 memory_write（可顺手
    补上更贴切的标签与摘要再写，比机器直写质量高）。
    """
    from .importer import import_from_git
    try:
        candidates = import_from_git(Path(repo_path))
    except RuntimeError as e:
        return f'失败：{e}'
    if not candidates:
        return '历史里没有筛选到教训型 commit（口径保守：宁缺毋假）。'
    lines = [f'筛选到 {len(candidates)} 条候选（未写入，确认后用 memory_write 落盘）：']
    for c in candidates:
        lines.append(f'- {c.name}：{c.summary()}')
    return '\n'.join(lines)


@mcp.prompt()
def startup_checklist() -> str:
    """开工清单：先查旧账再动手，收工写新账。"""
    return """开工前按此清单执行：
1. 用 memory_recall 查本次任务关键词的旧账（踩过的坑/定过的约定/用户偏好）
2. 旧账命中则先读再规划——不要重踩已知坑
3. 任务完成或踩到新坑时，用 memory_write 记一条（只记学到的，正文首行=一句话摘要）
4. 发现旧记忆已过时（流程废弃/认知修正）→ memory_forget 删除后写新的"""


def main() -> None:
    """stdio 传输入口"""
    parser = argparse.ArgumentParser(prog='gitmem-mcp')
    parser.add_argument('--root', default=None,
                        help='记忆根目录（默认 GITMEM_ROOT 或 ~/.gitmem）')
    args = parser.parse_args()
    if args.root:
        os.environ['GITMEM_ROOT'] = args.root
    mcp.run()


if __name__ == '__main__':
    main()
