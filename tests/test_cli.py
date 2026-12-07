"""CLI 测试：子命令端到端（argv 注入 + tmp_path 根，零网络零真实家目录）"""
import pytest

from gitmem.cli import main


@pytest.fixture
def root(tmp_path, monkeypatch):
    """隔离的记忆根（不碰真实 ~/.gitmem）"""
    r = tmp_path / 'memroot'
    monkeypatch.setenv('GITMEM_ROOT', str(r))
    return r


class TestWriteAndRecall:
    def test_write_then_recall(self, root, capsys):
        assert main(['write', '--name', 'ruff-drift',
                     '--body', 'CI ruff 版本漂移红叉，锁版本治本。',
                     '--tags', 'ci,ruff']) == 0
        out = capsys.readouterr().out
        assert '新建' in out

        rc = main(['recall', 'ruff'])
        assert rc == 0
        assert 'ruff-drift' in capsys.readouterr().out

    def test_write_upsert(self, root, capsys):
        main(['write', '--name', 'x', '--body', 'v1'])
        rc = main(['write', '--name', 'x', '--body', 'v2'])
        assert rc == 0
        assert '更新' in capsys.readouterr().out

    def test_write_creates_index(self, root):
        main(['write', '--name', 'a', '--body', '摘要'])
        assert (root / '.agent-memory' / 'INDEX.md').exists()

    def test_recall_no_hit_rc1(self, root):
        main(['write', '--name', 'a', '--body', 'ci 内容'])
        assert main(['recall', '量子力学']) == 1


class TestLifecycle:
    def test_init(self, root, capsys):
        assert main(['init']) == 0
        assert (root / '.agent-memory' / 'README.md').exists()
        assert '记忆库就绪' in capsys.readouterr().out

    def test_list_empty_then_full(self, root, capsys):
        main(['init'])
        assert main(['list']) == 0
        assert '空的' in capsys.readouterr().out
        main(['write', '--name', 'a', '--body', '首行摘要'])
        main(['list'])
        assert '首行摘要' in capsys.readouterr().out

    def test_forget_existing_and_missing(self, root, capsys):
        main(['write', '--name', 'a', '--body', '内容'])
        assert main(['forget', 'a']) == 0
        assert main(['forget', 'a']) == 1   # 不存在 rc=1


class TestDoctor:
    def test_doctor_reports(self, root, capsys):
        main(['write', '--name', 'a', '--body', '见 [[ghost]]'])
        assert main(['doctor']) == 0
        out = capsys.readouterr().out
        assert '断链（1）' in out

    def test_stats_counts(self, root, capsys):
        main(['write', '--name', 'a', '--body', '内容'])
        main(['stats'])
        assert '总数：1' in capsys.readouterr().out
