"""记忆模型：一条记忆 = 一个 frontmatter markdown 文件。

格式契约（改动=破坏性变更，见 AGENTS.md）：

    ---
    name: bare-pytest-syspath
    created: 2026-12-07
    last-recalled: 2026-12-20
    recalled-count: 3
    tags: [ci, pytest, syspath]
    decay: keep
    ---
    正文首行 = 一句话摘要（INDEX 与召回预览用）。
    更多细节……
    关联：[[other-memory]]

不引 PyYAML：frontmatter 是自格式的简单子集（key: value + tags 列表），
手写解析。宁缺毋假：缺字段给安全默认，name 缺失直接报错（没有名字的记忆无主）。
"""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field, replace

DECAY_KEEP = 'keep'
DECAY_FADE = 'fade'
DECAY_CANDIDATE = 'candidate-forget'
DECAY_VALUES = (DECAY_KEEP, DECAY_FADE, DECAY_CANDIDATE)

_TODAY = _dt.date.today


class MemoryFormatError(ValueError):
    """记忆文件格式非法（缺 name / frontmatter 不完整 / 字段类型坏）"""


@dataclass
class MemoryEntry:
    """单条记忆"""

    name: str
    body: str
    created: _dt.date = field(default_factory=lambda: _dt.date.today())
    last_recalled: _dt.date | None = None
    recalled_count: int = 0
    tags: list[str] = field(default_factory=list)
    decay: str = DECAY_KEEP

    def summary(self) -> str:
        """正文首个非空行（截 60 字），INDEX 与召回预览用"""
        for line in self.body.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped[:60]
        return ''

    def links(self) -> list[str]:
        """正文里的 [[互链]] 目标名列表（去重保序）"""
        seen: list[str] = []
        for m in re.finditer(r'\[\[([^\[\]]+)\]\]', self.body):
            target = m.group(1).strip()
            if target and target not in seen:
                seen.append(target)
        return seen

    def to_markdown(self) -> str:
        return (
            '---\n'
            f'name: {self.name}\n'
            f'created: {self.created.isoformat()}\n'
            f'last-recalled: {self.last_recalled.isoformat() if self.last_recalled else ""}\n'
            f'recalled-count: {self.recalled_count}\n'
            f'tags: [{", ".join(self.tags)}]\n'
            f'decay: {self.decay}\n'
            '---\n'
            f'{self.body.rstrip()}\n'
        )

    def touch_recalled(self, today: _dt.date | None = None) -> MemoryEntry:
        """召回副作用：计数 +1、刷新最近召回（返回新对象，不可变风格）"""
        return replace(self,
                       recalled_count=self.recalled_count + 1,
                       last_recalled=today or _TODAY())


def _parse_date(text: str, field_name: str) -> _dt.date:
    try:
        return _dt.date.fromisoformat(text.strip())
    except ValueError as e:
        raise MemoryFormatError(f'{field_name} 日期格式非法: {text!r}') from e


def _parse_tags(text: str) -> list[str]:
    """[a, b, c] 形式；空/缺失 → 空列表"""
    inner = text.strip()
    if not (inner.startswith('[') and inner.endswith(']')):
        raise MemoryFormatError(f'tags 必须是 [a, b, ...] 列表形式: {text!r}')
    items = [t.strip() for t in inner[1:-1].split(',') if t.strip()]
    return items


def parse_memory(text: str) -> MemoryEntry:
    """markdown 文本 → MemoryEntry（frontmatter 缺失/name 缺失即抛错）"""
    lines = text.lstrip('\ufeff').splitlines()
    if not lines or lines[0].strip() != '---':
        raise MemoryFormatError('缺少 frontmatter（首行必须是 ---）')
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == '---')
    except StopIteration as e:
        raise MemoryFormatError('frontmatter 未闭合（缺第二个 ---）') from e

    fields: dict[str, str] = {}
    for raw in lines[1:end]:
        line = raw.strip()
        if not line:
            continue
        key, sep, value = line.partition(':')
        if not sep:
            raise MemoryFormatError(f'frontmatter 行缺少冒号: {raw!r}')
        fields[key.strip().lower()] = value.strip()

    name = fields.get('name', '').strip()
    if not name:
        raise MemoryFormatError('缺少 name 字段（没有名字的记忆无主）')

    decay = fields.get('decay', DECAY_KEEP) or DECAY_KEEP
    if decay not in DECAY_VALUES:
        raise MemoryFormatError(f'decay 必须是 {DECAY_VALUES} 之一: {decay!r}')

    recalled_count = int(fields.get('recalled-count', '0') or 0)

    last_recalled_text = fields.get('last-recalled', '')
    last_recalled = _parse_date(last_recalled_text, 'last-recalled') if last_recalled_text else None

    created_text = fields.get('created', '')
    created = _parse_date(created_text, 'created') if created_text else _TODAY()

    body = '\n'.join(lines[end + 1:]).strip('\n')
    return MemoryEntry(
        name=name,
        body=body,
        created=created,
        last_recalled=last_recalled,
        recalled_count=recalled_count,
        tags=_parse_tags(fields.get('tags', '') or '[]'),
        decay=decay,
    )


def slugify(name: str) -> str:
    """记忆名 → 安全文件名（小写、空白→-、滤路径与非法字符）"""
    slug = re.sub(r'[^0-9a-zA-Z\u4e00-\u9fff_-]+', '-', name.strip().lower())
    slug = re.sub(r'-{2,}', '-', slug).strip('-')
    return slug or 'untitled'
