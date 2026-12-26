"""max_length must never leave a damaged character or exceed its budget."""
import itertools
import unicodedata

import pytest

from slugify import slugify

WORDS = (
    'தமிழ்', 'माता', 'नमस्ते', 'বাংলা', 'ශ්\u200dරී', 'ภาษาไทย', 'ភាសាខ្មែរ', 'မြန်မာ',
    'مُحَمَّد', 'שָׁלוֹם', 'می\u200cخواهم', 'hello',
)


def continues_character(char):
    return unicodedata.category(char) in ('Mn', 'Mc')


@pytest.mark.parametrize('text, limit, expected', (
    ('தமிழ்', 3, 'தமி'), ('தமிழ்', 4, 'தமி'), ('தமிழ்', 5, 'தமிழ்'),
    ('माता', 1, ''), ('माता', 2, 'मा'), ('माता', 3, 'मा'), ('नमस्ते', 4, 'नमस्'),
    ('a க்', 3, 'a'), ('a க்', 4, 'a-க்'),
))
def test_cut_drops_a_character_whose_marks_do_not_fit(text, limit, expected):
    # Issues #222 and #224: 'ழ்' cut to 'ழ' spells a different letter.
    assert slugify(text, allow_unicode=True, max_length=limit) == expected


@pytest.mark.parametrize('joiner', ('\u200c', '\u200d'))
def test_cut_at_a_joiner_only_word_leaves_no_trailing_separator(joiner):
    # 9.2.1 emitted 'a-': the delimiter was kept although the word became empty.
    assert slugify('a x bb', replacements=[('x', joiner)], replacement_stage='post', max_length=3) == 'a'


@pytest.mark.parametrize('word', WORDS)
def test_single_word_cut_is_the_longest_undamaged_prefix(word):
    whole = slugify(word, allow_unicode=True)
    for limit in range(1, len(whole) + 1):
        # Every prefix that ends between characters and not on a joiner.
        whole_letters = [end for end in range(limit + 1)
                         if end == len(whole) or not continues_character(whole[end])]
        safe = [whole[:end] for end in whole_letters if not whole[:end].endswith(('\u200c', '\u200d'))]
        for boundary in (False, True):
            assert slugify(word, allow_unicode=True, max_length=limit, word_boundary=boundary) == safe[-1]


def test_budget_and_clean_edges_hold_for_every_option():
    for first, second in itertools.permutations(WORDS, 2):
        text = f'{first} {second}'
        for separator, boundary, order, limit in itertools.product(
                ('-', '::', ''), (False, True), (False, True), range(1, 14)):
            result = slugify(text, allow_unicode=True, separator=separator, max_length=limit,
                             word_boundary=boundary, save_order=order)
            assert len(result) <= limit
            assert not result.endswith(('\u200c', '\u200d'))
            if separator:
                assert not result.startswith(separator) and not result.endswith(separator)
            if result:
                assert not continues_character(result[0])
