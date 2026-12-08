"""gitmem CLI：人的记忆管理面（审阅/体检/写入/召回）。

与 MCP server 共用同一存储层。默认根 GITMEM_ROOT 或 ~/.gitmem；
仓库级记忆用 --root ./.agent-memory 父目录（v0.2 规划双层，当前单根）。
"""
from __future__ import annotations

import argparse
import contextlib
import os
import sys
from pathlib import Path

from .model import MemoryEntry, slugify
from .recall import recall as _recall
from .store import MemoryStore


def _cmd_import(args) -> int:
    """从 git 历史提炼初始记忆：默认 dry-run 列候选，--yes 落盘"""
    from .importer import import_from_git
    store = _store(args)
    try:
        candidates = import_from_git(Path(args.repo), limit=args.limit)
    except RuntimeError as e:
        print(f'失败：{e}')
        return 1
    if not candidates:
        print('历史里没有筛选到教训型 commit（口径保守：宁缺毋假）')
        return 0
    print(f'筛选到 {len(candidates)} 条候选：')
    for c in candidates:
        print(f'  - {c.name}  [{",".join(c.tags)}]  {c.summary()}')
    if not args.yes:
        print('\n默认 dry-run 未写入。确认无误后加 --yes 落盘。')
        return 0
    written = 0
    for c in candidates:
        _, created = store.write(c)
        written += 1 if created else 0
    store.rebuild_index()
    print(f'\n已写入 {written} 条到 {store.dir}（重复名自动跳过）')
    return 0


def _store(args) -> MemoryStore:
    """按 --scope 路由：local=仓库级（默认 cwd/.agent-memory），global=~/.gitmem"""
    if getattr(args, 'scope', None) == 'local':
        # MemoryStore(base).dir = base/.agent-memory，传仓库根本身即可
        return MemoryStore(Path.cwd())
    root = Path(args.root or os.environ.get('GITMEM_ROOT', Path.home() / '.gitmem'))
    return MemoryStore(root)


def _cmd_init(args) -> int:
    store = _store(args)
    store.init_readme()
    store.rebuild_index()
    print(f'记忆库就绪：{store.dir}')
    print('建议把该目录纳入 git：记忆的版本历史 = agent 的成长史')
    return 0


def _cmd_write(args) -> int:
    store = _store(args)
    tags = [t.strip() for t in (args.tags or '').split(',') if t.strip()]
    entry = MemoryEntry(name=slugify(args.name), body=args.body.strip(), tags=tags)
    path, created = store.write(entry)
    store.rebuild_index()
    print(f"{'新建' if created else '更新'}：{path}")
    return 0


def _cmd_recall(args) -> int:
    store = _store(args)
    results = _recall(store, args.query, limit=args.limit)
    if not results:
        print(f'没有命中「{args.query}」相关记忆')
        return 1
    for entry, sc in results:
        print(f'## {entry.name}  (相关度 {sc:.1f}，召回 {entry.recalled_count} 次)')
        print(entry.body[:400])
        print()
    return 0


def _cmd_list(args) -> int:
    store = _store(args)
    entries = sorted(store.all_entries(), key=lambda e: (e.last_recalled or e.created),
                     reverse=True)
    if not entries:
        print('记忆库是空的。用 gitmem write 写第一条。')
        return 0
    for e in entries:
        tags = ','.join(e.tags)
        mark = ' [衰减候选]' if e.decay == 'candidate-forget' else ''
        print(f'{e.name:<32} ×{e.recalled_count:<3} [{tags}]{mark}')
        print(f'  {e.summary()}')
    return 0


def _cmd_stats(args) -> int:
    store = _store(args)
    report = store.doctor()
    print(f"总数：{report['total']}")
    print(f"坏文件：{len(report['broken_files'])}")
    print(f"断链：{len(report['broken_links'])}"
          + (f" {report['broken_links']}" if report['broken_links'] else ''))
    print(f"衰减候选：{len(report['decay_candidates'])}"
          + (f" {report['decay_candidates']}" if report['decay_candidates'] else ''))
    print(f"90 天零召回：{len(report['never_recalled_90d'])}")
    return 0


def _cmd_forget(args) -> int:
    store = _store(args)
    existed = store.delete(slugify(args.name))
    store.rebuild_index()
    print(f'已删除 {args.name}' if existed else f'记忆不存在: {args.name}')
    return 0 if existed else 1


def _cmd_doctor(args) -> int:
    store = _store(args)
    report = store.doctor()
    for key, label in (('broken_files', '坏文件'), ('broken_links', '断链'),
                       ('decay_candidates', '衰减候选'),
                       ('never_recalled_90d', '90 天零召回')):
        items = report[key]
        print(f'{label}（{len(items)}）: {items if items else "无"}')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='gitmem',
        description='Markdown 原生 agent 记忆层（人用管理面）')
    parser.add_argument('--root', default=None,
                        help='记忆根目录（默认 GITMEM_ROOT 或 ~/.gitmem）')
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('init', help='初始化记忆库目录')
    p.add_argument('--scope', choices=['local', 'global'], default='local',
                   help='local=仓库级 .agent-memory（默认）；global=~/.gitmem')
    p.set_defaults(func=_cmd_init)

    p = sub.add_parser('import', help='从 git 提交历史提炼教训型初始记忆')
    p.add_argument('repo', help='目标仓库路径')
    p.add_argument('--limit', type=int, default=50, help='最多回看的提交数')
    p.add_argument('--yes', action='store_true', help='确认落盘（默认 dry-run 只列候选）')
    p.set_defaults(func=_cmd_import)

    p = sub.add_parser('write', help='写入/更新一条记忆（upsert）')
    p.add_argument('--name', required=True, help='记忆名（唯一键）')
    p.add_argument('--body', required=True, help='正文（首行=一句话摘要）')
    p.add_argument('--tags', default='', help='逗号分隔标签')
    p.set_defaults(func=_cmd_write)

    p = sub.add_parser('recall', help='按关键词召回')
    p.add_argument('query', help='查询词（中英文均可）')
    p.add_argument('--limit', type=int, default=5)
    p.set_defaults(func=_cmd_recall)

    p = sub.add_parser('list', help='列出全部记忆（按最近活跃）')
    p.set_defaults(func=_cmd_list)

    p = sub.add_parser('stats', help='库存统计与健康体检')
    p.set_defaults(func=_cmd_stats)

    p = sub.add_parser('forget', help='删除一条记忆')
    p.add_argument('name', help='记忆名')
    p.set_defaults(func=_cmd_forget)

    p = sub.add_parser('doctor', help='体检：坏文件/断链/衰减候选/久未召回')
    p.set_defaults(func=_cmd_doctor)
    return parser


def main(argv=None) -> int:
    """CLI 入口。argv 可注入（测试用）。返回退出码。"""
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == '__main__':
    sys.exit(main())
