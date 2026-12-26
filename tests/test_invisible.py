"""Issue #221: characters nobody can see must not change a slug."""
import pytest

from slugify import slugify

BACKENDS = {'text-unidecode': 'text_unidecode', 'unidecode': 'unidecode', 'anyascii': 'anyascii'}
RANGES = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x180E, 0x180E), (0x200E, 0x200F),
    (0x202A, 0x202E), (0x2060, 0x206F), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xE0001, 0xE0001), (0xE0020, 0xE007F), (0xE0100, 0xE01EF),
)
INVISIBLE = [chr(code) for start, end in RANGES for code in range(start, end + 1)]


@pytest.mark.parametrize('backend', BACKENDS)
def test_invisible_characters_are_dropped_by_every_backend(backend):
    pytest.importorskip(BACKENDS[backend])
    for char in INVISIBLE:
        assert slugify(f'{char}foo{char}bar b{char}az{char}', backend=backend) == 'foobar-baz', ascii(char)


def test_invisible_characters_are_dropped_in_unicode_mode():
    for char in INVISIBLE:
        assert slugify(f'{char}foo{char}bar é{char}t{char}', allow_unicode=True) == 'foobar-ét', ascii(char)
    # A variation selector picks a glyph of the same Han character.
    assert slugify('\u845b\U000e0100\u57ce', allow_unicode=True) == '\u845b\u57ce'


@pytest.mark.parametrize('unicode', (False, True))
def test_invisible_characters_written_as_references_are_dropped(unicode):
    assert slugify('foo&shy;bar &#8288;b&#xFEFF;az&lrm;', allow_unicode=unicode) == 'foobar-baz'


@pytest.mark.parametrize('backend', BACKENDS)
def test_zero_width_space_separates_words_for_every_backend(backend):
    pytest.importorskip(BACKENDS[backend])
    assert slugify('foo\u200bbar', backend=backend) == 'foo-bar'


def test_zero_width_space_separates_words_in_unicode_mode():
    assert slugify('ภาษา\u200bไทย', allow_unicode=True) == 'ภาษา-ไทย'


def test_joiners_that_affect_spelling_are_kept_in_unicode_mode():
    assert slugify('می\u200cخواهم', allow_unicode=True) == 'می\u200cخواهم'
    assert slugify('ශ්\u200dරී', allow_unicode=True) == 'ශ්\u200dරී'


def test_custom_unicode_filter_keeps_control_of_invisible_characters():
    heart = '\u2764\ufe0f'
    assert slugify(f'a {heart}', allow_unicode=True, regex_pattern=r'\s+') == f'a-{heart}'
