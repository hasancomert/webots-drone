"""World kopyasını ve maç başına kurulan geçici Webots projesini sınar."""

import difflib
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL_TEST = Path(__file__).resolve().parents[1]
REPO = LOCAL_TEST.parent
sys.path.insert(0, str(LOCAL_TEST))

from harness.project import assemble_project, patch_world  # noqa: E402
from harness.specs import resolve_spec  # noqa: E402

OFFICIAL_WORLD = REPO / 'worlds' / 'wrestling.wbt'
LOCAL_WORLD = LOCAL_TEST / 'worlds' / 'wrestling_local.wbt'
TWO_ROBOTS = 'A {\n  synchronization FALSE\n}\nB {\n  synchronization FALSE\n}\n'


class TestWorldCopy(unittest.TestCase):
    def test_local_world_differs_from_official_only_by_referee_controller(self):
        official = OFFICIAL_WORLD.read_text(encoding='utf-8').splitlines()
        local = LOCAL_WORLD.read_text(encoding='utf-8').splitlines()
        changes = [line for line in difflib.ndiff(official, local) if line.startswith(('+ ', '- '))]
        self.assertEqual(changes, ['+   controller "referee_local"'])


class TestPatchWorld(unittest.TestCase):
    def test_sync_makes_both_robots_synchronous(self):
        self.assertEqual(patch_world(TWO_ROBOTS, sync=True), TWO_ROBOTS.replace('FALSE', 'TRUE'))

    def test_async_leaves_world_unchanged(self):
        self.assertEqual(patch_world(TWO_ROBOTS, sync=False), TWO_ROBOTS)

    def test_world_without_two_async_robots_is_rejected(self):
        with self.assertRaises(ValueError):
            patch_world('A {\n  synchronization FALSE\n}\n', sync=True)


class TestAssembleProject(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.dest = root / 'project'
        self.participant = resolve_spec('alice', REPO, root / 'cache')
        self.opponent = resolve_spec('charlie', REPO, root / 'cache')

    def tearDown(self):
        self.tmp.cleanup()

    def test_local_referee_project_has_everything_webots_needs(self):
        world = assemble_project(self.dest, REPO, self.participant, self.opponent, sync=False, referee='local')
        self.assertEqual(world, self.dest / 'worlds' / 'wrestling_local.wbt')
        for relative in ['protos/Nao.proto',
                         'plugins/robot_windows/competition_description/competition_description.html',
                         'controllers/utils/motion_library.py', 'controllers/motions/Stand.motion',
                         'controllers/participant/participant.py', 'controllers/opponent/opponent.py',
                         'controllers/opponent/Shove.motion', 'controllers/referee_local/referee_local.py']:
            self.assertTrue((self.dest / relative).is_file(), relative)
        self.assertFalse((self.dest / 'controllers' / 'opponent' / 'participant.py').exists())
        self.assertEqual((self.dest / 'controllers' / 'opponent' / 'opponent.py').read_bytes(),
                         (self.opponent.path / 'participant.py').read_bytes())
        self.assertEqual(world.read_bytes(), LOCAL_WORLD.read_bytes())

    def test_sync_flag_reaches_the_world_file(self):
        world = assemble_project(self.dest, REPO, self.participant, self.opponent, sync=True, referee='local')
        self.assertEqual(world.read_text(encoding='utf-8').count('synchronization TRUE'), 2)

    def test_official_referee_project_uses_untouched_official_world(self):
        world = assemble_project(self.dest, REPO, self.participant, self.opponent, sync=False, referee='official')
        self.assertEqual(world.read_bytes(), OFFICIAL_WORLD.read_bytes())
        self.assertTrue((self.dest / 'controllers' / 'referee' / 'referee.py').is_file())
        self.assertFalse((self.dest / 'controllers' / 'referee_local').exists())


if __name__ == '__main__':
    unittest.main()
