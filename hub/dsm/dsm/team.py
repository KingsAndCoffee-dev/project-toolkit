"""Standard-library helpers for a project's shared TEAM.md board.

Completion requires an independent reviewer via set_status(..., reviewer=...).
Commands are argument lists; callers must execute them without a shell.
"""
from contextlib import contextmanager
from datetime import date
import os
import tempfile
import time
import ntpath
from pathlib import Path
import re

_STATUSES = {'to do', 'working', 'review', 'done', 'failed'}
_FINISHED = {'done', 'failed'}
_HEADER = '| id | job | owner | files | status |'


def _field(value):
    if not isinstance(value, str) or not value.strip() or any(c in value for c in '|\x00\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029'):
        raise ValueError('Fields must be nonempty single-line strings without pipes')
    return value.strip()


def _files(files):
    if isinstance(files, str):
        files = [files]
    result = []
    for item in files:
        item = _field(item).replace('\\', '/')
        if ntpath.splitdrive(item)[0] or item.startswith('/') or '..' in item.split('/') or ',' in item:
            raise ValueError('Files must be relative project paths without parent traversal or commas')
        item = '/'.join(part for part in item.split('/') if part and part != '.')
        if not item:
            raise ValueError('Empty file path')
        result.append(item)
    if not result:
        raise ValueError('At least one file is required')
    return result


def _read(folder):
    path = Path(folder) / 'TEAM.md'
    content = path.read_text(encoding='utf-8-sig') if path.exists() else (
        '# Team\n\n' + _HEADER + '\n|---|---|---|---|---|\n\n## Notes\n')
    lines = content.splitlines()
    headers = [i for i, line in enumerate(lines) if line.strip() == _HEADER]
    if not headers:
        raise ValueError('TEAM.md is missing the expected table header')
    rows = []
    for index in range(headers[0] + 1, len(lines)):
        line = lines[index]
        if not line.lstrip().startswith('|'):
            break
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if len(cells) == 5 and all(re.fullmatch(r':?-+:?', c) for c in cells):
            continue
        if len(cells) != 5:
            raise ValueError('Malformed TEAM.md table row')
        cells[4] = cells[4].casefold()
        if cells[4] not in _STATUSES:
            raise ValueError('Unknown TEAM.md status: ' + cells[4])
        rows.append((index, cells))
    return path, content, rows


def _words(job):
    return set(re.findall(r'\w+', job.casefold()))


def _conflict(job, files, rows, exclude=None):
    for _, row in rows:
        if row[0] == exclude or row[4] in _FINISHED:
            continue
        previous = _files([p.strip() for p in row[3].split(',')])
        overlap = any(a.casefold() == b.casefold() or
                      a.casefold().startswith(b.casefold() + '/') or
                      b.casefold().startswith(a.casefold() + '/')
                      for a in files for b in previous)
        if overlap or _words(job) == _words(row[1]):
            raise ValueError('Job conflicts with unfinished job ' + row[0])


@contextmanager
def _lock(folder):
    """Serialize cooperating writers; abandoned locks time out, never get stolen."""
    path = Path(folder) / 'TEAM.md.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 10
    while True:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            break
        except (FileExistsError, PermissionError):  # Windows: a lock just being removed refuses with the latter
            if time.monotonic() >= deadline:
                raise TimeoutError('TEAM.md is locked: ' + str(path))
            time.sleep(0.01)
    try:
        os.close(descriptor)
        yield
    finally:
        path.unlink()


def _write(path, content, note):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = content.rstrip()
    if not any(line.strip() == '## Notes' for line in content.splitlines()):
        content += '\n\n## Notes'
    content += '\n- ' + date.today().isoformat() + ': ' + note + '\n'
    descriptor, name = tempfile.mkstemp(prefix='.TEAM-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        for left in range(100, -1, -1):  # Windows refuses while someone is reading the board
            try:
                os.replace(name, path)
                break
            except PermissionError:
                if not left:
                    raise
                time.sleep(0.01)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def add(folder, job, owner, files):
    """Register work, rejecting matching job words or overlapping open paths."""
    job, owner, files = _field(job), _field(owner), _files(files)
    with _lock(folder):
        path, content, rows = _read(folder)
        _conflict(job, files, rows)
        existing = {row[0] for _, row in rows}
        number = 1
        while str(number) in existing:
            number += 1
        ident = str(number)
        lines = content.splitlines()
        index = next(i for i, line in enumerate(lines) if line.strip() == _HEADER) + 1
        while index < len(lines) and lines[index].lstrip().startswith('|'):
            index += 1
        lines.insert(index, '| ' + ' | '.join([ident, job, owner, ', '.join(files), 'to do']) + ' |')
        _write(path, '\n'.join(lines), 'Added job ' + ident + ' for ' + owner + '.')
        return ident


def _find(rows, ident):
    for index, row in rows:
        if row[0] == str(ident):
            return index, row
    raise KeyError(ident)


def set_status(folder, id, status, reviewer=None):
    """Update status; done requires a named reviewer other than the owner."""
    if status not in _STATUSES:
        raise ValueError('Unknown status')
    with _lock(folder):
        path, content, rows = _read(folder)
        index, row = _find(rows, id)
        if reviewer is not None:
            reviewer = _field(reviewer)
            if reviewer.casefold() == row[2].casefold():
                raise ValueError('Reviewer must differ from owner')
        if status == 'done' and reviewer is None:
            raise ValueError('Completion requires an independent reviewer')
        if status not in _FINISHED:
            _conflict(row[1], _files(row[3].split(',')), rows, exclude=row[0])
        row[4] = status
        lines = content.splitlines()
        lines[index] = '| ' + ' | '.join(row) + ' |'
        note = 'Job ' + row[0] + ': ' + status + '.'
        if reviewer:
            note += ' Reviewer: ' + reviewer + '.'
        _write(path, '\n'.join(lines), note)


def brief(folder, id):
    """Return a bounded assignment for another helper."""
    _, _, rows = _read(folder)
    _, row = _find(rows, id)
    return (f'Project: {Path(folder).resolve()}\nRead TEAM.md first.\n'
            f'Job {row[0]}: {row[1]}\nOwner: {row[2]}\n'
            f'Touch only these files: {row[3]}.\n'
            'Respect other owners and add a dated note to TEAM.md after the work.\n'
            'Report what changed and what remains unverified; request an independent reviewer.')


def command(program, exe, brief, model=None):
    """Return (argv, stdin) without running a program or constructing a shell string."""
    exe = _field(exe)
    if not isinstance(brief, str) or not brief.strip() or '\x00' in brief:
        raise ValueError('Brief must be a nonempty string without NUL bytes')
    if model is not None:
        model = _field(model)
        if model.startswith('-'):
            raise ValueError('Model must not start with a hyphen')
    if program == 'codex':
        argv = [exe, 'exec', '--json', '--sandbox', 'workspace-write', '--skip-git-repo-check']
        if model is not None:
            argv.extend(['-m', _field(model)])
        return argv + ['-'], brief
    if program == 'antigravity':
        if model is not None:
            raise ValueError('Model selection is unsupported for antigravity')
        return [exe, '--mode', 'accept-edits', '--sandbox', '--output-format', 'stream-json', '--print', brief], None  # agy wants the brief as --print's value, not on stdin
    raise ValueError('Unsupported program: ' + str(program))
