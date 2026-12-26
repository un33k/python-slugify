"""HTML reference decoding: every name, one pass, independent flags."""
from html import unescape
from html.entities import name2codepoint
import itertools

import pytest

from slugify import slugify


@pytest.mark.parametrize('reference', ('&apos;', '&#39;', '&#x27;', '&#X27;', "'"))
def test_every_apostrophe_spelling_gives_the_same_slug(reference):
    # Issue #229: &apos; is predefined in XML but missing from HTML 4.
    assert slugify(f'Tom{reference}s Diner') == 'tom-s-diner'


def test_apos_follows_the_entities_flag():
    assert slugify('Tom&apos;s', entities=False) == 'tom-apos-s'


@pytest.mark.parametrize('text, expected', (
    ('&#65;', 'a'),
    ('&amp;#65;', '65'), ('&#38;#65;', '65'), ('&#x26;#65;', '65'),
    ('&amp;#x41;', 'x41'), ('&#38;#x41;', 'x41'), ('&#x26;#x41;', 'x41'),
    ('&amp;eacute;', 'eacute'), ('&#38;eacute;', 'eacute'), ('&#x26;eacute;', 'eacute'),
    ('&amp;amp;', 'amp'),
))
def test_escaped_references_are_decoded_once(text, expected):
    # Issue #223: the result must not depend on how the ampersand was escaped.
    assert slugify(text) == expected
    literal = unescape(text)
    assert slugify(literal, entities=False, decimal=False, hexadecimal=False) == expected


@pytest.mark.parametrize('unicode', (False, True))
def test_every_named_entity_matches_its_character(unicode):
    for name, codepoint in {**name2codepoint, 'apos': 39}.items():
        assert slugify(f'a&{name};b', allow_unicode=unicode) == slugify(
            f'a{chr(codepoint)}b', allow_unicode=unicode), name


def test_flags_decode_only_their_own_kind():
    encoded = {'entities': '&eacute;', 'decimal': '&#233;', 'hexadecimal': '&#xE9;'}
    filtered = {'entities': 'eacute', 'decimal': '233', 'hexadecimal': 'xe9'}
    for values in itertools.product((False, True), repeat=3):
        flags = dict(zip(encoded, values))
        expected = '-'.join('e' if flags[kind] else filtered[kind] for kind in encoded)
        assert slugify(' '.join(encoded.values()), **flags) == expected


@pytest.mark.parametrize('text, expected', (
    ('a & b', 'a-b'), ('&bogus;', 'bogus'), ('&eacute', 'eacute'), ('&#;', ''), ('&#xZZ;', 'xzz'),
    ('&EACUTE;', 'eacute'),
))
def test_text_that_is_not_a_known_reference_is_left_alone(text, expected):
    assert slugify(text) == expected
