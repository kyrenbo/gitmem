"""MemoryStore 测试：upsert/get/delete/INDEX 派生/坏文件容错/体检"""
import datetime as dt

import pytest

from gitmem.model import MemoryEntry
from gitmem.store import MemoryStore


def make_store(tmp_path):
    return MemoryStore(tmp_path)


def entry(name='demo', body='首行摘要。\n细节。', tags=None, **kw):
    return MemoryEntry(name=name, body=body, tags=tags or [], **kw)


class TestCrud:
    def test_write_creates_file(self, tmp_path):
        s = make_store(tmp_path)
        path, created = s.write(entry())
        assert created is True
        assert path.exists() and path.name == 'demo.md'

    def test_write_is_upsert(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(body='v1'))
        _, created = s.write(entry(body='v2'))
        assert created is False
        assert s.get('demo').body.startswith('v2')

    def test_slugified_path(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(name='Bare PyTest Syspath'))
        assert s.get('Bare PyTest Syspath').name == 'Bare PyTest Syspath'

    def test_get_missing_raises(self, tmp_path):
        s = make_store(tmp_path)
        with pytest.raises(FileNotFoundError):
            s.get('ghost')

    def test_delete(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry())
        assert s.delete('demo') is True
        assert s.delete('demo') is False

    def test_broken_file_skipped_not_fatal(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry())
        (s.dir / 'broken.md').write_text('---\nno-name\n---\n', encoding='utf-8')
        assert [e.name for e in s.all_entries()] == ['demo']


class TestIndex:
    def test_rebuild_index_rows(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(name='a', body='第一条摘要', tags=['ci']))
        s.write(entry(name='b', body='第二条摘要', tags=['ui', 'qt'],
                      created=dt.date(2026, 1, 1)))
        s.rebuild_index()
        index = (s.dir / 'INDEX.md').read_text(encoding='utf-8')
        assert '共 2 条' in index
        assert '[[a]]' in index and '[[b]]' in index
        assert '第一条摘要' in index

    def test_index_not_counted_as_memory(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry())
        s.rebuild_index()
        assert len(s.all_entries()) == 1   # INDEX.md 不进 all_entries

    def test_extract_index_names(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(name='a'))
        s.rebuild_index()
        text = (s.dir / 'INDEX.md').read_text(encoding='utf-8')
        assert s.extract_index_names(text) == ['a']


class TestRecallBookkeeping:
    def test_commit_recall_persists(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry())
        today = dt.date(2026, 12, 20)
        touched = s.commit_recall(s.get('demo'), today)
        assert touched.recalled_count == 1
        reloaded = s.get('demo')
        assert reloaded.recalled_count == 1
        assert reloaded.last_recalled == today


class TestDoctor:
    def test_clean_library(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(name='a', body='见 [[b]]'))
        s.write(entry(name='b'))
        r = s.doctor()
        assert r['total'] == 2
        assert r['broken_files'] == []
        assert r['broken_links'] == []

    def test_detects_broken_link(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry(name='a', body='见 [[ghost]]'))
        assert s.doctor()['broken_links'] == ['ghost']

    def test_detects_broken_file(self, tmp_path):
        s = make_store(tmp_path)
        s.write(entry())
        (s.dir / 'bad.md').write_text('---\nname: x\ndecay: 无效\n---\n', encoding='utf-8')
        r = s.doctor()
        assert len(r['broken_files']) == 1
        assert 'decay' in r['broken_files'][0]

    def test_init_readme(self, tmp_path):
        s = make_store(tmp_path)
        p = s.init_readme()
        assert p.exists() and 'gitmem' in p.read_text(encoding='utf-8')


class TestSkipNonMemoryFiles:
    def test_readme_not_a_memory(self, tmp_path):
        """init 的 README.md 是说明文件，不算记忆也不进 doctor 坏文件"""
        s = make_store(tmp_path)
        s.init_readme()
        s.write(entry())
        assert [e.name for e in s.all_entries()] == ['demo']
        assert s.doctor()['broken_files'] == []
