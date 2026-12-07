"""召回引擎测试：评分可解释/排序/记账副作用/衰减沉底/中文"""
import datetime as dt

from gitmem.model import MemoryEntry
from gitmem.recall import _tokenize, recall, score
from gitmem.store import MemoryStore


def seeded_store(tmp_path):
    s = MemoryStore(tmp_path)
    s.write(MemoryEntry(name='ruff-drift', body='CI ruff 版本漂移导致红叉，锁版本治本。',
                        tags=['ci', 'ruff']))
    s.write(MemoryEntry(name='user-prefs', body='用户偏好全自动执行，别频繁打扰。',
                        tags=['user', 'workflow']))
    s.write(MemoryEntry(name='gbk-encoding', body='Windows 控制台 GBK 编码会炸中文输出。',
                        tags=['windows', 'encoding']))
    return s


class TestTokenize:
    def test_space_split(self):
        assert _tokenize('ci  pytest') == ['ci', 'pytest']

    def test_punct_split(self):
        assert _tokenize('CI，pytest!ruff') == ['ci', 'pytest', 'ruff']

    def test_chinese_kept_whole(self):
        assert _tokenize('版本漂移') == ['版本漂移']


class TestScore:
    def test_zero_for_unrelated(self):
        s = seeded_store
        e = MemoryEntry(name='x', body='完全不相关的内容', tags=[])
        assert score(e, 'quantum physics') == 0.0

    def test_tag_beats_body(self):
        by_tag = score(MemoryEntry(name='x', body='无', tags=['ci']), 'ci')
        by_body = score(MemoryEntry(name='x', body='ci 提一下', tags=[]), 'ci')
        assert by_tag > by_body

    def test_recalled_count_boosts(self):
        fresh = score(MemoryEntry(name='ci', body='ci'), 'ci')
        veteran = score(MemoryEntry(name='ci', body='ci', recalled_count=10), 'ci')
        assert veteran > fresh

    def test_candidate_decays(self):
        keep = score(MemoryEntry(name='ci', body='ci', tags=['ci']), 'ci')
        cand = score(MemoryEntry(name='ci', body='ci', tags=['ci'],
                                 decay='candidate-forget'), 'ci')
        assert cand < keep


class TestRecall:
    def test_ranking_and_order(self, tmp_path):
        s = seeded_store(tmp_path)
        results = recall(s, 'ci ruff')
        names = [e.name for e, _ in results]
        assert names[0] == 'ruff-drift'
        assert 'gbk-encoding' not in names

    def test_no_match_returns_empty(self, tmp_path):
        assert recall(seeded_store(tmp_path), '量子力学') == []

    def test_limit(self, tmp_path):
        s = seeded_store(tmp_path)
        s.write(MemoryEntry(name='ci-more', body='ci 相关第二条'))
        assert len(recall(s, 'ci', limit=1)) == 1

    def test_chinese_query_hits(self, tmp_path):
        s = seeded_store(tmp_path)
        results = recall(s, '编码')
        assert results and results[0][0].name == 'gbk-encoding'

    def test_recall_side_effect_counted(self, tmp_path):
        s = seeded_store(tmp_path)
        today = dt.date(2026, 12, 20)
        (e1, _) = recall(s, 'ruff', today=today)[0]
        assert e1.recalled_count == 1
        # 落盘可查：重新 get 计数已在
        assert s.get('ruff-drift').recalled_count == 1

    def test_recall_twice_boosts_rank(self, tmp_path):
        """同权重对比：两条都只有 body 命中，被召回多的排前（count 加成纯验证）"""
        s = MemoryStore(tmp_path)
        s.write(MemoryEntry(name='plain-a', body='ci 相关内容甲'))
        s.write(MemoryEntry(name='plain-b', body='ci 相关内容乙'))
        recall(s, 'plain-a')
        recall(s, 'plain-a')
        names = [e.name for e, _ in recall(s, 'ci')]
        assert names.index('plain-a') < names.index('plain-b')

    def test_tag_beats_recalled_count(self, tmp_path):
        """显式标签锚点应压过使用热度（结构化信号优先）"""
        s = seeded_store(tmp_path)
        s.write(MemoryEntry(name='hot-but-untagged', body='ci 内容，被召回过多次'))
        for _ in range(5):
            recall(s, 'hot-but-untagged')
        names = [e.name for e, _ in recall(s, 'ci')]
        assert names[0] == 'ruff-drift'   # 带 ci 标签的仍排第一
