"""从 git commit 历史提炼初始记忆。

回答一个问题：「agent 直接翻 git log 不就行了？」——不行，因为：
- commit 记的是「做了什么」，记忆记的是「学到了什么」；教训型 commit
  （fix:/revert:/含"根因/治本"字样）是历史里唯一可自动提炼的知识富矿
- 提炼产物经过 gitmem 的召回/记账/衰减通道，比通读 log 便宜得多

筛选口径（保守，宁缺毋假）：
- subject 以 fix:/hotfix:/revert:/bugfix: 开头，或
- message 含教训关键词（根因/治本/教训/踩坑/漂移/误报/死锁/翻车）
feat:/docs:/chore: 一律不收——它们是动作记录不是知识。

候选默认 dry-run（只列不写），--yes 才落盘——记忆质量由人把关。
"""
from __future__ import annotations

import datetime as _dt
import re
import subprocess
from pathlib import Path

from .model import MemoryEntry, slugify

# subject 前缀白名单（教训型动作）
_FIX_PREFIXES = ('fix', 'hotfix', 'revert', 'bugfix')
# 动作记录型前缀：无论如何不收（教训词出现在正文多为引用）
_ACTION_PREFIXES = ('feat', 'docs', 'chore', 'style', 'test', 'perf', 'refactor')
# message 教训关键词（中英）
_LESSON_WORDS = ('根因', '治本', '教训', '踩坑', '踩过的坑', '漂移', '误报',
                 '死锁', '翻车', '前车之鉴', 'regression', 'gotcha')


def _run_git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ['git', '-C', str(repo), *args],
        capture_output=True, text=True, encoding='utf-8', errors='replace',
        timeout=120)
    if out.returncode != 0:
        raise RuntimeError(f'git 失败: {(out.stderr or "")[:120]}')
    return out.stdout


def is_lesson_commit(subject: str, body: str) -> bool:
    """是否教训型 commit（保守口径）。

    - fix/hotfix/revert/bugfix 前缀 → 直接入选
    - feat/docs/chore/style/test/perf/refactor 前缀 → 直接排除
      （动作记录；即使正文提到"教训"也多半是引用而非本commit的教训——
       真实误收案例：docs commit 正文含"真实教训入规范"被误选）
    - 其余前缀/无前缀 → message 含教训关键词才入选
    """
    subject_lower = subject.strip().lower()
    prefix = subject_lower.split(':', 1)[0].strip() if ':' in subject_lower else ''
    if prefix in _FIX_PREFIXES:
        return True
    if prefix in _ACTION_PREFIXES:
        return False
    full = f'{subject}\n{body}'.lower()
    return any(w in full for w in _LESSON_WORDS)


def _parse_log(raw: str) -> list[dict]:
    """git log --pretty=format:%h|%ad|%s%n%b 自定义格式 → 结构化列表。

    subject 与 body 用换行（%n）分隔而非 `|`——body 无前导换行时
    `|` 分隔会把 body 首行并进 subject（真实污染案例）。
    """
    commits: list[dict] = []
    for block in raw.split('\x1e'):   # 记录分隔符
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        if not lines:
            continue
        head = lines[0].split('|')
        if len(head) < 3:
            continue
        sha, date_text, subject = head[0].strip(), head[1].strip(), head[2].strip()
        body = '\n'.join(lines[1:]).strip()
        try:
            date = _dt.datetime.strptime(date_text[:10], '%Y-%m-%d').date()
        except ValueError:
            date = _dt.date.today()
        commits.append({'sha': sha, 'date': date, 'subject': subject, 'body': body})
    return commits


def import_from_git(repo: Path, limit: int = 50) -> list[MemoryEntry]:
    """扫描仓库提交历史，返回教训型候选记忆（不落盘）。

    候选字段：name=slug(subject 前 40 字符)、body=subject+正文、
    tags=[imported, git]、created=commit 日期。
    """
    repo = Path(repo)
    if not (repo / '.git').exists():
        raise RuntimeError(f'不是 git 仓库: {repo}')
    raw = _run_git(
        repo, 'log', '--pretty=format:%h|%ad|%s%n%b%x1e',
        '--date=short', '-n', str(max(1, limit)))
    candidates: list[MemoryEntry] = []
    seen_names: set[str] = set()
    for c in _parse_log(raw):
        if not is_lesson_commit(c['subject'], c['body']):
            continue
        base = re.sub(r'^(fix|hotfix|revert|bugfix)[:：]\s*', '', c['subject'],
                      flags=re.IGNORECASE)
        name = slugify(base[:40])
        if name in seen_names or name == 'untitled':
            continue
        seen_names.add(name)
        body_text = c['subject'] + ('\n\n' + c['body'] if c['body'] else '')
        candidates.append(MemoryEntry(
            name=name,
            body=body_text.strip(),
            created=c['date'],
            tags=['imported', 'git'],
        ))
    return candidates
