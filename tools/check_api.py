"""Reusable API checks, also run against installed release artifacts."""
import inspect
import warnings

from slugify import slugify


def check_goldens():
    cases = (
        ('a&#39;b', {}, 'a-b'),
        ('a&eacute;b', {}, 'aeb'),
        ('Tom&apos;s', {}, 'tom-s'),
        ('&amp;#65;', {}, '65'),
        ('foo\u2060bar', {}, 'foobar'),
        ('தமிழ்', {'allow_unicode': True, 'max_length': 4}, 'தமி'),
        ('a&#20320;b', {}, 'ani-b'),
        ('xylophone x', {'separator': 'x', 'max_length': 100}, 'xylophonexx'),
        ('a b c', {'separator': '::', 'max_length': 3}, 'a'),
        ('a', {'replacements': [('a', 'aa')]}, 'aaaa'),
    )
    for text, options, expected in cases:
        assert slugify(text, **options) == expected, (text, options)
        # Calls written for 9.x keep running; the value has no effect.
        for algorithm in ('legacy', 'modern', 'anything'):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                assert slugify(text, algorithm=algorithm, **options) == expected, (text, options, algorithm)
            assert [w.category for w in caught] == [DeprecationWarning]
    assert slugify('a', replacements=iter([('a', 'aa')])) == 'aaaa'
    assert slugify('a b a b', stopwords=iter(['A', 'b']), lowercase=False) == 'a-a'
    parameter = inspect.signature(slugify).parameters['algorithm']
    assert parameter.kind == inspect.Parameter.KEYWORD_ONLY and parameter.default is None


if __name__ == '__main__':
    check_goldens()
    print('PASS: installed API goldens')
