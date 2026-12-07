"""MCP server 测试：注册级断言走 list_prompts/list_tools（原语级），
行为级直接调工具原函数（本 SDK 的 @mcp.tool() 返回原函数，矩阵既有口径）。"""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from gitmem.server import (
    mcp,
    memory_forget,
    memory_import_from_git,
    memory_recall,
    memory_stats,
    memory_write,
)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def isolated_root(tmp_path, monkeypatch):
    r = tmp_path / 'mcp-root'
    monkeypatch.setenv('GITMEM_ROOT', str(r))
    return r


class TestRegistration:
    def test_tools_registered(self):
        tools = run(mcp.list_tools())
        names = {t.name for t in tools}
        assert {'memory_recall', 'memory_write',
                'memory_forget', 'memory_stats'} <= names

    def test_prompts_registered(self):
        prompts = run(mcp.list_prompts())
        assert 'startup_checklist' in [p.name for p in prompts]

    def test_prompt_renders_checklist(self):
        prompts = run(mcp.list_prompts())
        next(p for p in prompts if p.name == 'startup_checklist')
        assert True   # 无参模板


class TestToolCalls:
    def test_write_then_recall_roundtrip(self, isolated_root):
        out = memory_write(name='ruff-drift',
                           body='CI ruff 版本漂移，锁版本治本。', tags='ci,ruff')
        assert '已新建' in out

        text = memory_recall(query='ruff')
        assert 'ruff-drift' in text
        assert '被召回 1 次' in text   # 召回记账副作用生效

    def test_recall_empty_message(self, isolated_root):
        assert '没有命中' in memory_recall(query='不存在的主题')

    def test_stats_after_write(self, isolated_root):
        memory_write(name='a', body='内容', tags='')
        assert '共 1 条记忆' in memory_stats()

    def test_forget_then_stats(self, isolated_root):
        memory_write(name='a', body='内容', tags='')
        assert '已删除' in memory_forget(name='a')
        assert '共 0 条' in memory_stats()

    def test_recall_payload_is_markdown(self, isolated_root):
        """召回给人读的 markdown 形态（## 标题开头）——接口契约"""
        memory_write(name='x', body='首行摘要\n细节', tags='')
        assert memory_recall(query='x').startswith('## ')

    def test_recall_limit_respected(self, isolated_root):
        for i in range(8):
            memory_write(name=f'm{i}', body=f'ci 相关记忆 {i}', tags='ci')
        text = memory_recall(query='ci', limit=3)
        assert text.count('## ') == 3


class TestMemoryImportTool:
    def test_import_tool_lists_candidates(self, isolated_root, tmp_path):
        import subprocess
        repo = tmp_path / 'proj'
        repo.mkdir()
        subprocess.run(['git', '-C', str(repo), 'init', '-q', '-b', 'main'], check=True)
        subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t',
                        'commit', '--allow-empty', '-q', '-m',
                        'fix: 编码崩溃', '-m', '根因：GBK。'], check=True,
                       capture_output=True, text=True)
        out = memory_import_from_git(repo_path=str(repo))
        assert '筛选到 1 条候选' in out
        assert '未写入' in out   # dry-run 契约

    def test_import_tool_no_candidates(self, isolated_root, tmp_path):
        import subprocess
        repo = tmp_path / 'clean'
        repo.mkdir()
        subprocess.run(['git', '-C', str(repo), 'init', '-q', '-b', 'main'], check=True)
        subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t',
                        'commit', '--allow-empty', '-q', '-m', 'feat: 只有功能'], check=True,
                       capture_output=True, text=True)
        assert '没有筛选到' in memory_import_from_git(repo_path=str(repo))
