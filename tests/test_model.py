"""记忆模型测试：frontmatter 回环/容错/互链/slugify"""
import datetime as dt

import pytest

from gitmem.model import MemoryEntry, MemoryFormatError, parse_memory, slugify

SAMPLE = """---
name: bare-pytest-syspath
created: 2026-12-07
last-recalled: 2026-12-20
recalled-count: 3
tags: [ci, pytest]
decay: keep
---
裸 `pytest` 不把 CWD 加 sys.path，本地绿 CI 全挂。

治本：根 conftest.py + CI 统一 python -m。
关联：[[ruff-version-drift]] [[pandas-dev-extras]]
"""


class TestParse:
    def test_parse_sample(self):
        e = parse_memory(SAMPLE)
        assert e.name == 'bare-pytest-syspath'
        assert e.created == dt.date(2026, 12, 7)
        assert e.last_recalled == dt.date(2026, 12, 20)
        assert e.recalled_count == 3
        assert e.tags == ['ci', 'pytest']
        assert e.decay == 'keep'
        assert 'sys.path' in e.body

    def test_markdown_roundtrip(self):
        e = parse_memory(SAMPLE)
        assert parse_memory(e.to_markdown()) == e

    def test_missing_frontmatter_raises(self):
        with pytest.raises(MemoryFormatError, match='frontmatter'):
            parse_memory('就是一段正文，没有 frontmatter')

    def test_unclosed_frontmatter_raises(self):
        with pytest.raises(MemoryFormatError, match='闭合'):
            parse_memory('---\nname: x\n没有结尾')

    def test_missing_name_raises(self):
        with pytest.raises(MemoryFormatError, match='name'):
            parse_memory('---\ncreated: 2026-12-07\n---\n正文')

    def test_defaults_when_fields_missing(self):
        e = parse_memory('---\nname: t\n---\n正文')
        assert e.created == dt.date.today()
        assert e.last_recalled is None
        assert e.recalled_count == 0
        assert e.tags == []
        assert e.decay == 'keep'

    def test_bad_decay_raises(self):
        with pytest.raises(MemoryFormatError, match='decay'):
            parse_memory('---\nname: t\ndecay: forgotten\n---\n')

    def test_bad_tags_raises(self):
        with pytest.raises(MemoryFormatError, match='tags'):
            parse_memory('---\nname: t\ntags: ci, pytest\n---\n')


class TestEntryBehavior:
    def test_summary_first_nonempty_line_truncated(self):
        e = MemoryEntry(name='t', body='\n\n' + '长' * 80)
        assert len(e.summary()) == 60

    def test_links_dedup_preserve_order(self):
        e = MemoryEntry(name='t', body='[[a]] [[b]] [[a]] [[c]]')
        assert e.links() == ['a', 'b', 'c']

    def test_touch_recalled(self):
        e = MemoryEntry(name='t', body='x', created=dt.date(2026, 1, 1),
                        recalled_count=2)
        e2 = e.touch_recalled(dt.date(2026, 12, 20))
        assert e2.recalled_count == 3
        assert e2.last_recalled == dt.date(2026, 12, 20)
        assert e.recalled_count == 2   # 原对象不变（不可变风格）


class TestSlugify:
    def test_basic(self):
        assert slugify('Bare PyTest Syspath') == 'bare-pytest-syspath'

    def test_chinese_kept(self):
        assert slugify('中文记忆') == '中文记忆'

    def test_path_chars_stripped(self):
        assert slugify('../../etc/passwd') == 'etc-passwd'

    def test_empty_falls_back(self):
        assert slugify('///') == 'untitled'
