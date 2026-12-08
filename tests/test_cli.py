"""CLI 测试：子命令端到端（argv 注入 + tmp_path 根，零网络零真实家目录）"""
import pytest

from gitmem.cli import main


@pytest.fixture
def root(tmp_path, monkeypatch):
    """隔离的记忆根（不碰真实 ~/.gitmem）"""
    r = tmp_path / 'memroot'
    monkeypatch.setenv('GITMEM_ROOT', str(r))
    return r


@pytest.fixture
def global_root(root):
    """显式 global scope 的根（init 默认 local 后，global 测试用）"""
    return root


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
    def test_init(self, root, monkeypatch, capsys):
        root.mkdir(parents=True, exist_ok=True)
        monkeypatch.chdir(root)
        monkeypatch.setenv('GITMEM_ROOT', str(root / 'memroot'))
        assert main(['init', '--scope', 'global']) == 0
        assert (root / 'memroot' / '.agent-memory' / 'README.md').exists()
        assert main(['init', '--scope', 'local']) == 0
        assert (root / '.agent-memory' / 'README.md').exists()
        assert '记忆库就绪' in capsys.readouterr().out

    def test_list_empty_then_full(self, root, capsys):
        main(['init', '--scope', 'global'])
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


class TestImportFromGit:
    @pytest.fixture
    def history_repo(self, tmp_path):
        import subprocess
        repo = tmp_path / 'proj'
        repo.mkdir()
        for args in (
            ['init', '-q', '-b', 'main'],
            ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
             '--allow-empty', '-q', '-m', 'feat: 普通功能'],
            ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
             '--allow-empty', '-q', '-m', 'fix: EOF 级联死锁',
             '-m', '根因：kill 后未回收子进程。治本：wait() 收尾。'],
        ):
            subprocess.run(['git', '-C', str(repo), *args], check=True,
                           capture_output=True, text=True)
        return repo

    def test_dry_run_lists_without_writing(self, root, history_repo, capsys):
        assert main(['import', str(history_repo)]) == 0
        out = capsys.readouterr().out
        assert '筛选到 1 条候选' in out
        assert 'dry-run 未写入' in out
        assert not (root / '.agent-memory' / 'eof-cascade死锁.md').exists() \
            and list((root / '.agent-memory').glob('*.md')) == []

    def test_yes_writes_and_rebuilds_index(self, root, history_repo, capsys):
        main(['init', '--scope', 'global'])
        assert main(['import', str(history_repo), '--yes']) == 0
        out = capsys.readouterr().out
        assert '已写入 1 条' in out
        names = [p.stem for p in (root / '.agent-memory').glob('*.md')]
        assert any('eof' in n for n in names)
        assert (root / '.agent-memory' / 'INDEX.md').exists()

    def test_not_a_repo_rc1(self, tmp_path):
        assert main(['import', str(tmp_path)]) == 1
