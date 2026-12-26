"""Prove that the retired ``algorithm`` argument is a silent no-op.

Each call is compared with the same call without the argument: same slug, or
same exception type and message. Options are built by factories because
iterators must be fresh for every call.
"""
import importlib
import inspect
import itertools
import re
import subprocess
import sys
import warnings

import pytest

from slugify import slugify
from slugify.__main__ import main, parse_args, slugify_params


class Hostile:
    """Raises if slugify compares, hashes, formats, tests or inspects it."""

    def _fail(self, *args):  # pragma: no cover - runs only if the no-op breaks
        raise AssertionError('slugify looked at the algorithm value')

    __eq__ = __ne__ = __hash__ = __bool__ = __str__ = __repr__ = _fail
    __len__ = __iter__ = __format__ = __call__ = _fail

    def __getattr__(self, name):  # pragma: no cover - runs only if the no-op breaks
        self._fail()


# Falsy values matter: a truthiness check would treat them differently.
VALUES = {
    'legacy': 'legacy', 'modern': 'modern', 'unknown': 'anything', 'uppercase': 'LEGACY',
    'empty': '', 'zero': 0, 'false': False, 'true': True, 'bytes': b'legacy',
    'none': None, 'list': [], 'nan': float('nan'), 'object': object(), 'hostile': Hostile(),
}

# The first group is where 9.x legacy and modern output differed.
TEXTS = (
    'a&#39;b', 'a&eacute;b', 'a&#20320;b', '&#X41;', '&#65; &#99999999999999999999; &#66;',
    'नमस्ते दुनिया', 'தமிழ் மொழி', 'می\u200cخواهم',
    '', '   ', 'Hello World', "C'est déjà l'été", '影師嗎', 'Компьютер', 'xylophone x',
    'oversized a b', 'foo_bar--baz', '1,234 I ♥ 🚀', b'caf\xc3\xa9\xff', bytearray(b'a b'),
)

OPTIONS = {
    'replacement iterator': lambda: dict(replacements=iter([('a', 'aa')])),
    'nested iterators': lambda: dict(replacements=iter([iter(('a', 'aa'))])),
    'pre replacements': lambda: dict(replacements=[('a', 'b c')], replacement_stage='pre'),
    'post replacements': lambda: dict(replacements=[('a', '--!')], replacement_stage='post'),
    'stopword iterator': lambda: dict(stopwords=iter(['A', 'b']), lowercase=False),
    'custom regex': lambda: dict(regex_pattern=r'[^-a-z_]+'),
    'empty compiled regex': lambda: dict(regex_pattern=re.compile('')),
    'no entities': lambda: dict(entities=False, decimal=False, hexadecimal=False),
}

INVALID = {
    'text type': lambda: dict(text=None),
    'max_length bool': lambda: dict(text='a b', max_length=True),
    'max_length float': lambda: dict(text='a b', max_length=1.5),
    'separator type': lambda: dict(text='a b', separator=None),
    'replacement stage': lambda: dict(text='a b', replacement_stage='nope'),
    'backend': lambda: dict(text='a b', backend='nope'),
    'replacement shape': lambda: dict(text='a b', replacements=[('a', 'b', 'c')]),
    'bytes regex': lambda: dict(text='a b', regex_pattern=re.compile(b'x')),
    'broken regex': lambda: dict(text='a b', regex_pattern='['),
}

each_value = pytest.mark.parametrize('value', VALUES.values(), ids=VALUES.keys())


def outcome(**kwargs):
    """Return (result, warnings); a result is a slug or an exception's identity."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        try:
            result = slugify(**kwargs)
        except Exception as error:
            result = (type(error), str(error))
    return result, caught


def assert_noop(value, make):
    expected, silent = outcome(**make())
    actual, caught = outcome(**make(), algorithm=value)
    assert actual == expected
    assert silent == caught == []
    return actual


def assert_same_slug(value, make):
    # Two identical exceptions must not pass for two identical slugs.
    assert isinstance(assert_noop(value, make), str)


@each_value
def test_same_slug_across_the_option_matrix(value):
    for text, separator, limit, boundary, order, unicode, lowercase in itertools.product(
            TEXTS, ('-', '', '::'), (0, 3, 8), (False, True), (False, True), (False, True), (False, True)):
        assert_same_slug(value, lambda: dict(
            text=text, separator=separator, max_length=limit, word_boundary=boundary,
            save_order=order, allow_unicode=unicode, lowercase=lowercase))


@each_value
@pytest.mark.parametrize('make', OPTIONS.values(), ids=OPTIONS.keys())
def test_same_slug_with_rules_and_iterators(value, make):
    for text in TEXTS:
        assert_same_slug(value, lambda: dict(make(), text=text))


@each_value
@pytest.mark.parametrize('make', INVALID.values(), ids=INVALID.keys())
def test_same_error_for_invalid_arguments(value, make):
    error, _ = assert_noop(value, make)
    assert issubclass(error, Exception)


@pytest.mark.parametrize('backend', ('auto', 'text-unidecode', 'unidecode', 'anyascii'))
def test_same_slug_for_every_installed_backend(backend):
    if backend != 'auto':
        pytest.importorskip(backend.replace('-', '_'))
    for value, text in itertools.product(VALUES.values(), TEXTS):
        assert_same_slug(value, lambda: dict(text=text, backend=backend))


@pytest.mark.parametrize('value', ('legacy', 'modern', None, '', ' ', 'foobar', 'MODERN', 0, 42, False, True, [], {}))
def test_whatever_is_passed_is_silently_ignored(value):
    with warnings.catch_warnings():
        warnings.simplefilter('error')  # Any warning would fail the test.
        assert slugify('Tom&apos;s Diner', algorithm=value) == 'tom-s-diner'
        assert slugify('नमस्ते दुनिया', allow_unicode=True, algorithm=value) == 'नमस्ते-दुनिया'
        assert slugify('one two three', max_length=7, separator='_', algorithm=value) == 'one_two'


def test_legacy_no_longer_selects_legacy_output():
    # 9.x legacy gave 'ab', 'ae-b', 'x41' and split the Hindi word at its marks.
    for text, options, expected in (
            ('a&#39;b', {}, 'a-b'), ('a&eacute;b', {}, 'aeb'), ('&#X41;', {}, 'a'),
            ('नमस्ते', {'allow_unicode': True}, 'नमस्ते')):
        assert outcome(text=text, algorithm='legacy', **options)[0] == expected


def test_argument_is_not_advertised(capsys):
    assert 'algorithm' not in inspect.signature(slugify).parameters
    assert 'algorithm' not in slugify.__doc__
    with pytest.raises(SystemExit) as raised:
        parse_args(['slugify', '--help'])
    assert raised.value.code == 0
    assert 'algorithm' not in capsys.readouterr().out


@pytest.mark.parametrize('extra', ({}, {'algorithm': 'legacy'}))
def test_other_unknown_arguments_still_fail(extra):
    with pytest.raises(TypeError, match=r"^slugify\(\) got an unexpected keyword argument 'seperator'$"):
        slugify('a b', seperator='_', **extra)


def test_first_unknown_argument_is_reported_before_values_are_checked():
    with pytest.raises(TypeError, match=r"^slugify\(\) got an unexpected keyword argument 'seperator'$"):
        slugify('a b', algorithm='legacy', seperator='_', stopword=(), max_length='bad')


def test_legacy_code_is_gone():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module('slugify._legacy')


CLI_CASES = (
    ['a&#39;b'], ['--allow-unicode', 'नमस्ते दुनिया'], ['--separator', '::', '--max-length', '3', 'a b c'],
    ['--replacements', 'a->aa', '--', 'a'], ['--stopwords', 'the', '--', 'the fox'], [],
)


@pytest.mark.parametrize('value', ('legacy', 'modern', 'None', '', ' ', 'foobar', '42'))
@pytest.mark.parametrize('args', CLI_CASES, ids=' '.join)
def test_cli_flag_changes_nothing(args, value, capsys):
    flag = ['--algorithm', value]
    assert slugify_params(parse_args(['slugify', *flag, *args])) == slugify_params(parse_args(['slugify', *args]))
    main(['slugify', *args])
    plain = capsys.readouterr()
    main(['slugify', *flag, *args])
    flagged = capsys.readouterr()
    assert flagged == plain
    assert plain.err == ''


def test_cli_flag_accepts_a_value_that_looks_like_an_option(capsys):
    main(['slugify', '--algorithm=--anything', 'a b'])
    assert capsys.readouterr() == ('a-b\n', '')


def test_cli_flag_without_a_value_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as raised:
        main(['slugify', '--algorithm'])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    usage, error = captured.err.split('error:')
    assert 'algorithm' not in usage
    assert '--algorithm' in error


def test_cli_process_is_identical_with_the_flag():
    def run(*args):
        return subprocess.run([sys.executable, '-m', 'slugify', *args, 'a&#39;b'],
                              capture_output=True, text=True)

    plain, flagged = run(), run('--algorithm', 'legacy')
    assert (plain.returncode, plain.stdout, plain.stderr) == (0, 'a-b\n', '')
    assert (flagged.returncode, flagged.stdout, flagged.stderr) == (0, 'a-b\n', '')
