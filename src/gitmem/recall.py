"""召回引擎：关键词 + 结构化信号评分（零向量库、零 API 费）。

评分设计（可解释，每个分数都有出处）：
- 标签命中（每词 3 分）：标签是人/agent 显式给的主题锚点，最强信号
- 名字命中（每词 2 分）：记忆名即主题
- 正文命中（每词 1 分）：兜底
- 使用信号加成：+ 0.3 × ln(1 + recalled_count) —— 越被证明有用的记忆越靠前
- 衰减降权：decay=candidate-forget 的记忆分数 × 0.5（不排除，但沉底）

中文查询：整串按子串匹配（中文短语在正文中子串命中即有效），
英文按空格分词。混合查询两路都走。
"""
from __future__ import annotations

import datetime as _dt
import math
import re

from .model import DECAY_CANDIDATE, MemoryEntry
from .store import MemoryStore


def _tokenize(query: str) -> list[str]:
    """空格/标点切词；中文连续段保持整段（子串匹配友好）"""
    parts = re.split(r'[\s,，。;；!！?？/\\|()（）\[\]{}]+', query.strip())
    return [p for p in (x.strip().lower() for x in parts) if p]


def score(entry: MemoryEntry, query: str) -> float:
    """查询 → 记忆的匹配分（0 = 不相关）"""
    tokens = _tokenize(query)
    if not tokens:
        return 0.0
    name_lower = entry.name.lower()
    body_lower = entry.body.lower()
    tags_lower = [t.lower() for t in entry.tags]

    hits = 0.0
    for token in tokens:
        if any(token in t for t in tags_lower):
            hits += 3.0
        if token in name_lower:
            hits += 2.0
        if token in body_lower:
            hits += 1.0

    if hits == 0:
        return 0.0

    # 整串子串加成：中文整短语直接命中正文（分词切坏的长词补救）
    if query.strip().lower() in body_lower:
        hits += 1.5

    score_value = hits + 0.3 * math.log1p(entry.recalled_count)
    if entry.decay == DECAY_CANDIDATE:
        score_value *= 0.5
    return score_value


def recall(store: MemoryStore, query: str, limit: int = 5,
           today: _dt.date | None = None) -> list[tuple[MemoryEntry, float]]:
    """召回：过滤 0 分 → 评分排序 → 取前 limit；命中条目自动记账。

    返回 [(entry, score)]；记账后返回的是已 touch 的条目。
    """
    ranked = sorted(
        ((e, score(e, query)) for e in store.all_entries()),
        key=lambda pair: (pair[1], pair[0].recalled_count),
        reverse=True,
    )
    hits = [(e, s) for e, s in ranked if s > 0][:limit]
    return [(store.commit_recall(e, today), s) for e, s in hits]
