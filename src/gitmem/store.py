"""MemoryStore：.agent-memory/ 目录的增删查与 INDEX.md 派生。

契约：
- write 是 upsert（agent 修正记忆是常态），返回 (path, created: bool)
- INDEX.md 是派生物，只由 rebuild_index() 生成——不许手编
- 召回副作用（touch_recalled）在这里落盘，越用越强
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

from .model import DECAY_CANDIDATE, MemoryEntry, parse_memory, slugify

INDEX_NAME = 'INDEX.md'
# 非记忆文件：目录说明与派生索引，遍历时跳过（doctor 不再误报「坏文件」）
SKIP_FILES = {INDEX_NAME, 'README.md'}


class MemoryStore:
    """一个目录 = 一个记忆库"""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.dir = self.root / '.agent-memory'
        self.dir.mkdir(parents=True, exist_ok=True)

    # ---------- 路径 ----------

    def path_of(self, name: str) -> Path:
        return self.dir / f'{slugify(name)}.md'

    # ---------- CRUD ----------

    def write(self, entry: MemoryEntry) -> tuple[Path, bool]:
        """upsert：存在则覆盖。返回 (路径, 是否新建)"""
        path = self.path_of(entry.name)
        created = not path.exists()
        path.write_text(entry.to_markdown(), encoding='utf-8')
        return path, created

    def get(self, name: str) -> MemoryEntry:
        """按名取记忆；不存在抛 FileNotFoundError"""
        path = self.path_of(name)
        if not path.exists():
            raise FileNotFoundError(f'记忆不存在: {name}（{path.name}）')
        return parse_memory(path.read_text(encoding='utf-8'))

    def delete(self, name: str) -> bool:
        """删除记忆。返回是否真删了（不存在返回 False）"""
        path = self.path_of(name)
        if path.exists():
            path.unlink()
            return True
        return False

    def all_entries(self) -> list[MemoryEntry]:
        """全部记忆（说明/索引文件跳过；解析失败的文件跳过不炸库）"""
        out: list[MemoryEntry] = []
        for path in sorted(self.dir.glob('*.md')):
            if path.name in SKIP_FILES:
                continue
            try:
                out.append(parse_memory(path.read_text(encoding='utf-8')))
            except ValueError:
                continue   # 坏文件不阻塞整个库（宁缺毋炸），doctor 会报告
        return out

    # ---------- 召回副作用 ----------

    def commit_recall(self, entry: MemoryEntry, today: _dt.date | None = None) -> MemoryEntry:
        """把一次召回计到账上（touch + 落盘）"""
        touched = entry.touch_recalled(today)
        self.write(touched)
        return touched

    # ---------- INDEX 派生物 ----------

    def rebuild_index(self) -> Path:
        """重生成 INDEX.md（name | tags | 召回次数 | 摘要），按创建时间降序"""
        entries = sorted(self.all_entries(),
                         key=lambda e: (e.created, e.name), reverse=True)
        lines = [
            '# 记忆索引',
            '',
            f'<!-- 本文件由 gitmem 生成（派生物），手编无效。共 {len(entries)} 条 -->',
            '',
            '| 记忆 | 标签 | 召回 | 摘要 |',
            '|---|---|---|---|',
        ]
        for e in entries:
            tags = ' '.join(f'`{t}`' for t in e.tags) or '—'
            lines.append(f'| [[{e.name}]] | {tags} | {e.recalled_count} | {e.summary()} |')
        index_path = self.dir / INDEX_NAME
        index_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return index_path

    # ---------- 体检 ----------

    def doctor(self) -> dict:
        """记忆库体检：坏文件 / 重复名 / 断链 / 衰减候选"""
        broken: list[str] = []
        entries: list[MemoryEntry] = []
        for path in sorted(self.dir.glob('*.md')):
            if path.name in SKIP_FILES:
                continue
            try:
                entries.append(parse_memory(path.read_text(encoding='utf-8')))
            except ValueError as e:
                broken.append(f'{path.name}: {e}')

        names = {e.name for e in entries}
        all_link_targets = {t for e in entries for t in e.links()}
        broken_links = sorted(all_link_targets - names)
        candidates = [e.name for e in entries if e.decay == DECAY_CANDIDATE]
        today = _dt.date.today()
        stale = [e.name for e in entries
                 if e.last_recalled is None and (today - e.created).days >= 90]
        return {
            'total': len(entries),
            'broken_files': broken,
            'broken_links': broken_links,
            'decay_candidates': candidates,
            'never_recalled_90d': stale,
        }

    def init_readme(self) -> Path:
        """目录说明文件（init 命令用）"""
        p = self.dir / 'README.md'
        p.write_text(
            '# .agent-memory\n\n'
            'agent 的记忆库（gitmem 管理）。\n\n'
            '- 一条记忆一个 `<name>.md`（frontmatter + 正文）\n'
            '- `INDEX.md` 是派生物，勿手编\n'
            '- 这个目录建议纳入 git：记忆的版本历史 = agent 的成长史\n',
            encoding='utf-8')
        return p

    @staticmethod
    def extract_index_names(index_text: str) -> list[str]:
        """从 INDEX.md 提取记忆名（[[name]] 引用），供快速预览"""
        return list(dict.fromkeys(re.findall(r'\[\[([^\[\]]+)\]\]', index_text)))
