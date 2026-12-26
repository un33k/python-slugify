"""Expected properties with default rules, sampled on reproducible random input (not a proof)."""
import random
import re

import pytest

from slugify import slugify

ALPHABETS = (
    'abcXYZ019', " -_.,;:!?'\"&#/\\\t\n", 'éüßøñÅİıſ', 'абвЁЩ', 'αβγΣς', '影師嗎日本語', 'かなカナ한국어',
    'नमस्तेक्षि', 'தமிழ்மொ', 'ภาษาไทยที่', 'مرحباًَّ٣', 'שָׁלוֹם', '🚀❤👩🏽', '①²½ﬁＡ',
    '\u200b\u200c\u200d\u2060\u00ad\ufeff\ufe0f\u202e\u034f\U000e0100',
)
FRAGMENTS = ('&amp;', '&apos;', '&#65;', '&#x41;', '&#xD800;', '&#99999999999;', '&shy;', '&bogus;', '1,234', '--')
INVISIBLE = ('\u00ad', '\u2060', '\ufeff', '\u200e', '\ufe0f')


def random_texts(seed, count=1500):
    source = random.Random(seed)
    for _ in range(count):
        parts = []
        for _ in range(source.randint(0, 12)):
            if source.random() < 0.15:
                parts.append(source.choice(FRAGMENTS))
            else:
                parts.append(source.choice(source.choice(ALPHABETS)))
        yield ''.join(parts)


def test_default_output_is_clean_ascii():
    for text in random_texts(1):
        assert re.fullmatch(r'(?:[a-z0-9]+(?:-[a-z0-9]+)*)?', slugify(text)), ascii(text)


@pytest.mark.parametrize('unicode', (False, True))
def test_slugifying_a_slug_changes_nothing(unicode):
    for text in random_texts(2):
        slug = slugify(text, allow_unicode=unicode)
        assert slugify(slug, allow_unicode=unicode) == slug, ascii(text)


def test_lowercase_letters_are_composed_with_their_marks():
    # 'J' + caron has no composed form, 'j' + caron does.
    assert slugify('J\u030c', allow_unicode=True) == '\u01f0'
    assert slugify('J\u030c', allow_unicode=True, lowercase=False) == 'J\u030c'


@pytest.mark.parametrize('unicode', (False, True))
def test_limits_and_edges(unicode):
    source = random.Random(3)
    for text in random_texts(4):
        limit, separator = source.randint(1, 15), source.choice(('-', '_', '::'))
        slug = slugify(text, allow_unicode=unicode, max_length=limit, separator=separator,
                       word_boundary=source.random() < 0.5, save_order=source.random() < 0.5)
        assert len(slug) <= limit, ascii(text)
        assert not slug.startswith(separator) and not slug.endswith(separator), ascii(text)


@pytest.mark.parametrize('unicode', (False, True))
def test_an_invisible_character_never_matters(unicode):
    source = random.Random(5)
    for text in random_texts(6):
        if '&' in text:
            continue  # Inside a reference it would change what the text says.
        position = source.randint(0, len(text))
        hidden = text[:position] + source.choice(INVISIBLE) + text[position:]
        assert slugify(hidden, allow_unicode=unicode) == slugify(text, allow_unicode=unicode), ascii(hidden)


def test_bytes_match_text():
    for text in random_texts(7, 300):
        assert slugify(text.encode('utf-8')) == slugify(text)
