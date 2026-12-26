# Migrating to 10.0.0

Version 10 has one algorithm: the one 9.x called `modern`. The legacy pipeline, which was the
9.x default, has been removed. This reverses the 9.x documentation, which described legacy as the
permanent default.

## Do I need to do anything?

- **You already pass `algorithm='modern'`:** drop the argument. The rules are those of 9.2.1 plus
  the [fixes below](#fixes-that-also-change-modern-output).
- **You call `slugify()` without `algorithm`, or pass `'legacy'`:** some slugs can change. See below.
- **You need the old output:** stay on 9.x with `python-slugify<10`.

`algorithm` and `--algorithm` are no-ops: any value is accepted and does nothing. In Python, any value
other than `None` emits a `DeprecationWarning`, which Python hides by default outside directly run code
and test runners. The argument is still keyword-only; its default is now `None` instead of `'legacy'`,
which only code that inspects the signature will notice.
The command line prints a one-line warning to stderr; the slug on stdout is unaffected.
If your tests turn warnings into errors, remove the argument.
**Passing `algorithm='legacy'` no longer gives legacy output.**

Do not regenerate slugs you have already stored. Keep them, and use the new output for new records.

## What changes from the old default

| Input or option | 9.x default | 10.0.0 |
| --- | --- | --- |
| `a&#39;b` | `ab` | `a-b` |
| `a&eacute;b` | `ae-b` | `aeb` |
| `a&#20320;b` | `a-b` | `ani-b` |
| `&#X41;` | `x41` | `a` |
| `नमस्ते दुनिया`, allow_unicode | `नमस-त-द-न-य` | `नमस्ते-दुनिया` |
| `a b c`, separator `::`, max_length 3 | `a::b` | `a` |
| Replacement iterator `[('a', 'aa')]`, input `a` | `aa` | `aaaa` |
| Stopword iterator `['A', 'b']`, lowercase false, input `a b a b` | `a-b-a-b` | `a-a` |
| `max_length=True` | treated as 1 | `TypeError` |
| `regex_pattern=re.compile('')` | applied as given | default filter |

In short: HTML entities are decoded before transliteration, `max_length` counts the whole separator,
Unicode mode keeps combining marks inside words, and iterators are read once.

## Fixes that also change modern output

| Input or option | 9.2.1 modern | 10.0.0 |
| --- | --- | --- |
| `Tom&apos;s Diner` | `tom-apos-s-diner` | `tom-s-diner` |
| `&amp;#65;` (escaped, so it means the text `&#65;`) | `a` | `65` |
| `தமிழ்`, allow_unicode, max_length 4 | `தமிழ` (a different letter) | `தமி` |
| `a x bb`, post replacement of `x` with a zero-width joiner, max_length 3 | `a-` | `a` |
| `foobar` with a hidden word joiner (U+2060) after `foo`, text-unidecode or allow_unicode | `foo-bar` | `foobar` |
| `foobar` with a zero-width space (U+200B) after `foo`, AnyASCII | `foobar` | `foo-bar` |
| Mongolian word with a vowel separator (U+180E), allow_unicode | split in two | kept whole |
| `J` + combining caron, allow_unicode | `j` + combining caron | composed `ǰ` |

## Also removed

- The private `slugify._legacy` module.

Every public name from 9.2.1 can still be imported. The `Algorithm` type is kept only for that reason.
`smart_truncate` is still public and behaves as it did in 9.x.
