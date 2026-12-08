"""双层记忆——仓库级（项目相关）与全局级（机器/用户/跨项目）。

路由约定：
- local：<repo>/.agent-memory/（项目相关记忆，随仓库 git 化）
- global：~/.gitmem/（跨项目：环境事实/用户偏好/工具坑）

合并视图原则：
- 同名条目 local 优先（项目上下文覆盖全局）
- 召回结果按 (来源权重, 相关度) 排序：local 与 global 的同名条目
  视为同一主题的本地/全局视角，local 在前
- 写入默认路由由调用方指定，不静默猜测
"""
from __future__ import annotations

from pathlib import Path

from .model import MemoryEntry
from .store import MemoryStore


def global_store() -> MemoryStore:
    """全局记忆库（~/.gitmem）"""
    return MemoryStore(Path.home() / '.gitmem')


def local_store(repo_root: Path) -> MemoryStore:
    """仓库级记忆库（<repo>/.agent-memory）"""
    return MemoryStore(Path(repo_root))


class DualLayer:
    """双层记忆聚合：local 优先，global 兜底"""

    def __init__(self, local: MemoryStore | None = None,
                 global_: MemoryStore | None = None):
        self.local = local
        self.global_ = global_

    def all_entries(self) -> list[tuple[str, MemoryEntry]]:
        """合并视图：[(layer, entry)]，local 在前"""
        out: list[tuple[str, MemoryEntry]] = []
        if self.local is not None:
            for e in self.local.all_entries():
                out.append(('local', e))
        if self.global_ is not None:
            seen = {e.name for _, e in out}
            for e in self.global_.all_entries():
                if e.name not in seen:
                    out.append(('global', e))
        return out

    def recall_all(self, query: str, limit: int = 10) -> list[tuple[str, MemoryEntry, float]]:
        """双层召回合并（召回计数记账由各 store 自行 commit_recall）"""
        from .recall import recall
        out = []
        for layer, store in (('local', self.local), ('global', self.global_)):
            if store is None:
                continue
            for entry, score in recall(store, query, limit=limit):
                out.append((layer, entry, score))
        out.sort(key=lambda t: -t[2])
        return [(layer, e, s) for layer, e, s in out[:limit]]

    def write(self, entry: MemoryEntry, layer: str = 'local') -> tuple[Path, bool]:
        store = self.local if layer == 'local' else self.global_
        return store.write(entry)
