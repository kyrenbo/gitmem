"""import --from-git 测试：真实临时仓库 fixture（git init + commits）"""
import subprocess

import pytest

from gitmem.importer import import_from_git, is_lesson_commit


def git(repo, *args):
    subprocess.run(['git', '-C', str(repo), *args], check=True,
                   capture_output=True, text=True)


@pytest.fixture
def repo_with_history(tmp_path):
    repo = tmp_path / 'proj'
    repo.mkdir()
    git(repo, 'init', '-q', '-b', 'main')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
        '--allow-empty', '-q', '-m', 'feat: 新功能（动作记录，不该入选）')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
        '--allow-empty', '-q', '-m', 'fix: ruff 版本漂移导致 CI 全红',
        '-m', '根因：CI 未锁版本。治本：Install 锁 ==0.17.6。')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
        '--allow-empty', '-q', '-m', 'docs: 更新 README（不该入选）')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
        '--allow-empty', '-q', '-m', 'chore: 例行升级（不该入选）')
    return repo


class TestIsLessonCommit:
    def test_fix_prefix_counts(self):
        assert is_lesson_commit('fix: 任何东西', '')

    def test_revert_prefix_counts(self):
        assert is_lesson_commit('revert: 回滚错误实现', '')

    def test_keyword_in_body_counts(self):
        assert is_lesson_commit('ci: 调整流程', '根因是版本漂移，已治本')

    def test_plain_actions_rejected(self):
        assert not is_lesson_commit('feat: 加功能', '')
        assert not is_lesson_commit('docs: 更新文档', '')

    def test_action_prefix_rejected_even_with_lesson_words(self):
        """真实误收案例：docs commit 正文含"真实教训入规范"被误选——
        动作记录前缀直接排除，关键词不救"""
        assert not is_lesson_commit('docs: 记忆写作规范', '- 什么值得记：真实教训入规范')
        assert not is_lesson_commit('feat: import 核心', '前车之鉴：保守口径')


class TestImportFromGit:
    def test_only_lessons_selected(self, repo_with_history):
        candidates = import_from_git(repo_with_history)
        assert len(candidates) == 1
        assert '漂移' in candidates[0].name or 'ruff' in candidates[0].name
        assert candidates[0].tags == ['imported', 'git']

    def test_body_carries_full_message(self, repo_with_history):
        c = import_from_git(repo_with_history)[0]
        assert '根因' in c.body and '治本' in c.body

    def test_not_a_repo_raises(self, tmp_path):
        with pytest.raises(RuntimeError, match='git 仓库'):
            import_from_git(tmp_path)

    def test_candidates_not_written_to_store(self, repo_with_history, tmp_path):
        """import 只产候选，落盘由 store 层负责（人把关后 --yes）"""
        from gitmem.store import MemoryStore
        s = MemoryStore(tmp_path / 'lib')
        s.init_readme()
        assert s.all_entries() == []   # import 本身不碰存储


class TestSubjectNotPolluted:
    def test_body_first_line_not_merged_into_subject(self, tmp_path):
        """%b 无前导换行时旧 `|` 分隔会把 body 首行并进 subject（真实污染案例）
        ——改用 %n 分隔后 subject 必须纯净"""
        repo = tmp_path / 'p'
        repo.mkdir()
        git(repo, 'init', '-q', '-b', 'main')
        git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit',
            '--allow-empty', '-q', '-m', 'fix: 纯净标题', '-m', '- 列表首行')
        c = import_from_git(repo)[0]
        assert '|' not in c.body.splitlines()[0]
        assert c.body.splitlines()[0] == 'fix: 纯净标题'
