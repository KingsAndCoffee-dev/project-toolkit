import concurrent.futures
import subprocess
import sys
import tempfile
from unittest import mock
import unittest
from pathlib import Path

from dsm import team


class TeamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def add(self, job='Build menu', owner='Codex', files=None):
        return team.add(self.folder, job, owner, files or ['ui/menu.js'])

    def test_creates_board_and_unique_ids(self):
        first = self.add()
        second = self.add('Write tests', files=['tests/menu.py'])
        self.assertNotEqual(first, second)
        self.assertIn('| id | job | owner | files | status |', (self.folder / 'TEAM.md').read_text())

    def test_file_overlap(self):
        self.add()
        for files in [['ui/menu.js'], ['ui'], ['ui/menu.js/child'], ['ui\\menu.js']]:
            with self.subTest(files=files), self.assertRaises(ValueError):
                self.add('Other task', files=files)

    def test_matching_words(self):
        self.add()
        with self.assertRaises(ValueError):
            self.add('MENU, build!', files=['other.py'])

    def test_different_jobs_can_share_a_word(self):
        self.add()
        self.add('Build parser', files=['parser.py'])

    def test_done_requires_independent_reviewer(self):
        ident = self.add()
        for reviewer in [None, 'Codex', ' codex ']:
            with self.subTest(reviewer=reviewer), self.assertRaises(ValueError):
                team.set_status(self.folder, ident, 'done', reviewer=reviewer)
        team.set_status(self.folder, ident, 'done', reviewer='Antigravity')
        self.add()

    def test_failed_releases_work(self):
        ident = self.add()
        team.set_status(self.folder, ident, 'failed')
        self.add()

    def test_statuses_and_preserves_notes(self):
        ident = self.add()
        board = self.folder / 'TEAM.md'
        with board.open('a') as stream:
            stream.write('\n- Existing note.\n')
        for status in ['to do', 'working', 'review']:
            team.set_status(self.folder, ident, status)
            self.assertIn('| ' + status + ' |', board.read_text())
        self.assertIn('- Existing note.', board.read_text())
        with self.assertRaises(ValueError):
            team.set_status(self.folder, ident, 'approved')
        with self.assertRaises(KeyError):
            team.set_status(self.folder, 'missing', 'working')

    def test_reopening_checks_conflicts(self):
        ident = self.add()
        team.set_status(self.folder, ident, 'failed')
        self.add()
        with self.assertRaises(ValueError):
            team.set_status(self.folder, ident, 'working')

    def test_brief(self):
        ident = self.add()
        brief = team.brief(self.folder, ident)
        for text in ['TEAM.md', 'only', 'ui/menu.js', 'Build menu', 'note']:
            self.assertIn(text, brief)
        with self.assertRaises(KeyError):
            team.brief(self.folder, 'missing')

    def test_codex_command(self):
        self.assertEqual(team.command('codex', 'codex.exe', 'Do this'),
                         (['codex.exe', 'exec', '--json', '--sandbox', 'workspace-write', '--skip-git-repo-check', '-'], 'Do this'))
        argv, stdin = team.command('codex', 'C:/Program Files/codex.exe', 'brief', 'gpt-example')
        self.assertEqual(argv[-3:], ['-m', 'gpt-example', '-'])
        self.assertEqual(stdin, 'brief')

    def test_antigravity_command(self):
        self.assertEqual(team.command('antigravity', 'agy', 'a; $(x)'),
                         (['agy', '--mode', 'accept-edits', '--sandbox', '--output-format', 'stream-json', '--print', 'a; $(x)'], None))
        with self.assertRaises(ValueError):
            team.command('unknown', 'exe', 'brief')

    def test_concurrent_adds_keep_rows_and_notes(self):
        def register(i):
            return self.add('Task ' + str(i), files=[str(i) + '.py'])
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(register, range(20)))
        self.assertEqual(len(set(ids)), 20)
        content = (self.folder / 'TEAM.md').read_text()
        self.assertEqual(content.count('Added job '), 20)
        for ident in ids:
            team.brief(self.folder, ident)

    def test_process_writers_keep_unique_ids(self):
        code = ("from dsm import team; import sys; "
                "[team.add(sys.argv[1], 'Task_' + sys.argv[2] + '_' + str(i), "
                "'worker', [sys.argv[2] + '/' + str(i)]) for i in range(5)]")
        workers = [subprocess.Popen([sys.executable, '-B', '-c', code, str(self.folder), str(i)],
                                    cwd=Path(__file__).resolve().parents[1],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                   for i in range(4)]
        def reap(worker):
            if worker.poll() is None:
                worker.kill()
            worker.communicate()
        for worker in workers:
            self.addCleanup(reap, worker)
        for worker in workers:
            _, error = worker.communicate(timeout=30)
            self.assertEqual(worker.returncode, 0, error.decode())
        _, content, rows = team._read(self.folder)
        self.assertEqual(len({row[0] for _, row in rows}), 20)
        self.assertEqual(content.count('Added job '), 20)

    def test_concurrent_overlap_has_only_one_winner(self):
        def register(i):
            try:
                return self.add('Task ' + str(i), files=['shared.py'])
            except ValueError:
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(register, range(12)))
        self.assertEqual(sum(result is not None for result in results), 1)

    def test_existing_lock_times_out_without_removing_it(self):
        lock = self.folder / 'TEAM.md.lock'
        lock.write_text('another writer')
        with mock.patch.object(team.time, 'monotonic', side_effect=[0, 11]):
            with self.assertRaises(TimeoutError):
                self.add()
        self.assertEqual(lock.read_text(), 'another writer')
        self.assertFalse((self.folder / 'TEAM.md').exists())

    def test_atomic_replace_failure_preserves_board(self):
        ident = self.add()
        board = self.folder / 'TEAM.md'
        before = board.read_bytes()
        with mock.patch.object(team.os, 'replace', side_effect=OSError('replace failed')):
            with self.assertRaises(OSError):
                team.set_status(self.folder, ident, 'working')
        self.assertEqual(board.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [board])
        team.set_status(self.folder, ident, 'working')

    def test_existing_status_and_comma_handling(self):
        ident = self.add(files=['a.py', 'b.py'])
        board = self.folder / 'TEAM.md'
        board.write_text(board.read_text().replace('to do', 'Working').replace('a.py, b.py', 'a.py,b.py'))
        with self.assertRaises(ValueError):
            self.add('Other job', files=['a.py'])
        team.set_status(self.folder, ident, 'review')
        board.write_text(board.read_text().replace('| review |', '| WIP |'))
        with self.assertRaises(ValueError):
            self.add('Other job', files=['different.py'])
        with self.assertRaises(ValueError):
            team.brief(self.folder, ident)

    def test_header_must_be_a_whole_line(self):
        board = self.folder / 'TEAM.md'
        board.write_text('Note: ' + team._HEADER + ' extra')
        with self.assertRaises(ValueError):
            self.add()

    def test_command_validation(self):
        for program in ['codex', 'antigravity']:
            for value in [None, 12, '', 'bad\x00brief']:
                with self.subTest(program=program, value=value), self.assertRaises(ValueError):
                    team.command(program, 'exe', value)
        for model in ['--help', '-m', 'bad\x00model']:
            with self.subTest(model=model), self.assertRaises(ValueError):
                team.command('codex', 'exe', 'brief', model)
        with self.assertRaises(ValueError):
            team.command('antigravity', 'exe', 'brief', 'some-model')
        argv, stdin = team.command('antigravity', 'agy', '--help\nsecond line')
        self.assertEqual(argv[-2:], ['--print', '--help\nsecond line'])
        self.assertIsNone(stdin)

    def test_all_line_separators_rejected(self):
        for separator in ['\v', '\f', '\x1c', '\x1d', '\x1e', '\x85', '\u2028', '\u2029']:
            with self.subTest(separator=separator), self.assertRaises(ValueError):
                self.add(job='bad' + separator + 'job')

    def test_missing_notes_section_gets_heading(self):
        ident = self.add()
        board = self.folder / 'TEAM.md'
        board.write_text(board.read_text().split('## Notes')[0].rstrip())
        team.set_status(self.folder, ident, 'working')
        self.assertIn('\n\n## Notes\n', board.read_text())

    def test_invalid_fields_do_not_create_board(self):
        for job, owner, files in [('', 'Codex', ['a']), ('bad|job', 'Codex', ['a']), ('job', '', ['a']), ('job', 'Codex', []), ('job', 'Codex', ['../escape']), ('job', 'Codex', ['/absolute'])]:
            with self.subTest(job=job, files=files), self.assertRaises(ValueError):
                team.add(self.folder, job, owner, files)
        self.assertFalse((self.folder / 'TEAM.md').exists())


if __name__ == '__main__':
    unittest.main()
