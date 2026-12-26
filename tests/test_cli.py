"""Command line version and error reporting, run as a real process."""
import subprocess
import sys

import pytest

from slugify import __version__
from slugify.__main__ import parse_args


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


def test_valid_and_empty_regex_still_work():
    assert run('--regex-pattern', '[^-a-z_]+', 'a_b c').stdout == 'a_b-c\n'
    assert run('--regex-pattern', '', 'a_b c').stdout == 'a-b-c\n'
