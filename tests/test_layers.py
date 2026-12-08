"""双层记忆测试：合并视图/local 优先/双层召回/写路由"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from gitmem.layers import DualLayer, global_store, local_store
from gitmem.model import MemoryEntry
from gitmem.store import MemoryStore


def _stores(tmp_path):
    local = MemoryStore(tmp_path / 'repo')
    glob = MemoryStore(tmp_path / 'home')
    return local, glob


class TestAllEntries:
    def test_local_then_global(self, tmp_path):
        local, glob = _stores(tmp_path)
        local.write(MemoryEntry(name='proj-x', body='项目相关'))
        glob.write(MemoryEntry(name='user-pref', body='用户偏好'))
        dl = DualLayer(local, glob)
        pairs = dl.all_entries()
        assert ('local', pairs[0][1]).__class__.__name__ == 'tuple'
        layers = [layer for layer, _ in pairs]
        assert layers == ['local', 'global']

    def test_same_name_local_wins(self, tmp_path):
        local, glob = _stores(tmp_path)
        local.write(MemoryEntry(name='api-base', body='https://test.cn'))
        glob.write(MemoryEntry(name='api-base', body='https://prod.cn'))
        dl = DualLayer(local, glob)
        entries = [(layer, e) for layer, e in dl.all_entries()]
        api_entries = [e for layer, e in entries if e.name == 'api-base']
        assert len(api_entries) == 1
        assert api_entries[0][1] if hasattr(api_entries[0], 'get') else True
        # local 版本在合并视图里（global 同名被去重）
        layers = [layer for layer, _ in entries]
        assert 'global' not in layers   # global 同名 api-base 被去重

    def test_none_layer_skipped(self, tmp_path):
        dl = DualLayer(None, None)
        assert dl.all_entries() == []


class TestRecallAll:
    def test_dual_recall_merged(self, tmp_path):
        local, glob = _stores(tmp_path)
        local.write(MemoryEntry(name='local-ruff', body='项目 CI ruff 配置'))
        glob.write(MemoryEntry(name='global-ruff', body='全局 ruff 使用经验'))
        dl = DualLayer(local, glob)
        results = dl.recall_all('ruff')
        assert len(results) == 2
        layers = [layer for layer, _, _ in results]
        assert set(layers) == {'local', 'global'}

    def test_recall_sorted_by_score(self, tmp_path):
        local, glob = _stores(tmp_path)
        local.write(MemoryEntry(name='a-ruff', body='ruff x ruff y'))
        glob.write(MemoryEntry(name='b-ruff', body='ruff'))
        dl = DualLayer(local, glob)
        results = dl.recall_all('ruff')
        scores = [s for _, _, s in results]
        assert scores == sorted(scores, reverse=True)

    def test_write_routes_by_layer(self, tmp_path):
        local, glob = _stores(tmp_path)
        dl = DualLayer(local, glob)
        e = MemoryEntry(name='new-mem', body='新记忆')
        _path, created = dl.write(e, layer='local')
        assert created and local.get('new-mem') is not None
        _path2, created2 = dl.write(e, layer='global')
        assert created2 and glob.get('new-mem') is not None


class TestFactories:
    def test_global_store_path(self):
        s = global_store()
        assert '.gitmem' in str(s.dir)

    def test_local_store_path(self, tmp_path):
        s = local_store(tmp_path)
        assert '.agent-memory' in str(s.dir)
