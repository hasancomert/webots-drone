"""Controller tanımlarının (rakip adı, working, ref:, klasör) çözümlenmesini sınar."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL_TEST = Path(__file__).resolve().parents[1]
REPO = LOCAL_TEST.parent
sys.path.insert(0, str(LOCAL_TEST))

from harness.specs import resolve_spec, working_tree_version  # noqa: E402

TEMPLATE_IMPORT = 'e47d680'  # şablonun bu depoya alındığı commit


def git(cwd, *args):
    return subprocess.check_output(['git', '-C', str(cwd), *args], text=True).strip()


class TestResolveSpec(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_demo_name_points_to_opponent_copy_with_recorded_commit(self):
        source = resolve_spec('charlie', REPO, self.cache)
        self.assertEqual(source.name, 'charlie')
        self.assertEqual(source.path, REPO / 'local_test' / 'opponents' / 'charlie')
        self.assertEqual(source.version, '62832e9')

    def test_working_is_the_participant_folder_of_this_checkout(self):
        source = resolve_spec('working', REPO, self.cache)
        self.assertEqual(source.path, REPO / 'controllers' / 'participant')
        self.assertTrue(source.version.startswith(git(REPO, 'rev-parse', '--short=7', 'HEAD')))

    def test_git_ref_is_extracted_with_identical_content(self):
        source = resolve_spec(f'ref:{TEMPLATE_IMPORT}', REPO, self.cache)
        expected = subprocess.check_output(
            ['git', '-C', str(REPO), 'show', f'{TEMPLATE_IMPORT}:controllers/participant/participant.py'])
        self.assertEqual((source.path / 'participant.py').read_bytes(), expected)
        self.assertEqual((source.name, source.version), (f'ref:{TEMPLATE_IMPORT}', TEMPLATE_IMPORT))

    def test_unknown_git_ref_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'no-such-ref'):
            resolve_spec('ref:no-such-ref', REPO, self.cache)

    def test_directory_with_participant_py_is_accepted(self):
        folder = self.cache / 'my_controller'
        folder.mkdir()
        (folder / 'participant.py').write_text('pass\n', encoding='utf-8')
        source = resolve_spec(str(folder), REPO, self.cache)
        self.assertEqual((source.name, source.path, source.version), ('my_controller', folder, 'path'))

    def test_unknown_name_is_rejected_with_the_valid_forms(self):
        with self.assertRaisesRegex(ValueError, 'alice'):
            resolve_spec('zorro', REPO, self.cache)


class TestWorkingTreeVersion(unittest.TestCase):
    def test_uncommitted_controller_change_is_marked_dirty(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            controller = repo / 'controllers' / 'participant' / 'participant.py'
            controller.parent.mkdir(parents=True)
            controller.write_text('v1\n', encoding='utf-8')
            git(repo, 'init', '-q')
            git(repo, 'add', '.')
            git(repo, '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'v1')
            head = git(repo, 'rev-parse', '--short=7', 'HEAD')
            self.assertEqual(working_tree_version(repo), head)
            controller.write_text('v2\n', encoding='utf-8')
            self.assertEqual(working_tree_version(repo), head + '-dirty')


if __name__ == '__main__':
    unittest.main()
