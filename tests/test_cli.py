"""Command line version and error reporting, run as a real process."""
import io
import os
import subprocess
import sys

import pytest

from slugify import __version__
from slugify.__main__ import main, parse_args


def run(*args):
    return subprocess.run([sys.executable, '-m', 'slugify', *args], capture_output=True, text=True)


def test_version():
    result = run('--version')
    assert (result.returncode, result.stdout, result.stderr) == (0, f'python-slugify {__version__}\n', '')


@pytest.mark.parametrize('pattern', (
    '[', '(', '*a', '(?P<x',
    'a{4294967296}',  # OverflowError
    'a{' + '9' * 5000 + '}',  # ValueError where integer strings are limited
    '(' * 5000 + 'a' + ')' * 5000,  # RecursionError
), ids=('set', 'group', 'repeat', 'name', 'overflow', 'digits', 'nesting'))
def test_invalid_regex_is_a_usage_error(pattern):
    result = run('--regex-pattern', pattern, 'a b')
    assert (result.returncode, result.stdout) == (2, '')
    assert 'slugify: error: argument --regex-pattern: invalid regular expression' in result.stderr
    assert 'Traceback' not in result.stderr


def test_invalid_regex_exits_before_slugifying(capsys):
    with pytest.raises(SystemExit) as raised:
        parse_args(['slugify', '--regex-pattern', '[', 'a b'])
    assert raised.value.code == 2
    assert 'invalid regular expression' in capsys.readouterr().err


def test_stdin_ignores_undecodable_bytes():
    result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'slugify', '--stdin'],
                            input=b'caf\xff\xc3\xa9 bar', capture_output=True)
    assert (result.returncode, result.stdout.split(), result.stderr) == (0, [b'cafe-bar'], b'')


def test_stdin_respects_the_environment_encoding():
    env = dict(os.environ, PYTHONIOENCODING='latin-1')
    result = subprocess.run([sys.executable, '-m', 'slugify', '--stdin'], env=env,
                            input='café'.encode('latin-1'), capture_output=True)
    assert (result.returncode, result.stdout.split(), result.stderr) == (0, [b'cafe'], b'')


def test_stdin_already_being_read(monkeypatch, capsys):
    stream = io.TextIOWrapper(io.BytesIO(b'first\nsecond line\n'), encoding='utf-8')
    assert stream.readline() == 'first\n'
    monkeypatch.setattr(sys, 'stdin', stream)
    main(['slugify', '--stdin'])
    assert capsys.readouterr() == ('second-line\n', '')


def test_interrupt_while_reading_stdin_has_no_traceback(monkeypatch, capsys):
    class Interrupted:
        def read(self):
            raise KeyboardInterrupt

    monkeypatch.setattr(sys, 'stdin', Interrupted())
    with pytest.raises(SystemExit) as raised:
        main(['slugify', '--stdin'])
    assert raised.value.code == -1
    assert capsys.readouterr() == ('', '')


def test_valid_and_empty_regex_still_work():
    assert run('--regex-pattern', '[^-a-z_]+', 'a_b c').stdout == 'a_b-c\n'
    assert run('--regex-pattern', '', 'a_b c').stdout == 'a-b-c\n'
