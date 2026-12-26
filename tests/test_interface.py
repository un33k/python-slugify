"""The public interface of 9.2.1, which later releases must keep importable and callable."""
import inspect

import slugify as package
from slugify import slugify, smart_truncate

PUBLIC_NAMES = (
    'slugify', 'smart_truncate', 'Backend', 'ReplacementStage', 'Algorithm',
    'add_uppercase_char', 'CYRILLIC', 'GERMAN', 'GREEK', 'PRE_TRANSLATIONS',
    '__title__', '__author__', '__author_email__', '__description__',
    '__url__', '__license__', '__copyright__', '__version__',
)


def shape(function):
    return [(p.name, p.kind.name, p.default) for p in inspect.signature(function).parameters.values()]


def test_public_names_are_importable():
    assert [name for name in PUBLIC_NAMES if not hasattr(package, name)] == []


def test_slugify_signature():
    positional, keyword = 'POSITIONAL_OR_KEYWORD', 'KEYWORD_ONLY'
    assert shape(slugify) == [
        ('text', positional, inspect.Parameter.empty),
        ('entities', positional, True), ('decimal', positional, True), ('hexadecimal', positional, True),
        ('max_length', positional, 0), ('word_boundary', positional, False), ('separator', positional, '-'),
        ('save_order', positional, False), ('stopwords', positional, ()), ('regex_pattern', positional, None),
        ('lowercase', positional, True), ('replacements', positional, ()), ('allow_unicode', positional, False),
        ('replacement_stage', keyword, 'both'), ('backend', keyword, 'auto'),
        # Accepts the retired 9.x 'algorithm' argument without listing it.
        ('removed', 'VAR_KEYWORD', inspect.Parameter.empty),
    ]


def test_smart_truncate_signature():
    positional = 'POSITIONAL_OR_KEYWORD'
    assert shape(smart_truncate) == [
        ('string', positional, inspect.Parameter.empty), ('max_length', positional, 0),
        ('word_boundary', positional, False), ('separator', positional, ' '), ('save_order', positional, False),
    ]


def test_every_original_argument_still_works_positionally():
    assert slugify('The Fox &amp; Hound', True, True, True, 9, True, '_', True, ('the',),
                   None, True, (('hound', 'dog'),), False) == 'fox_dog'
