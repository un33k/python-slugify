from __future__ import annotations

import re
import unicodedata
import warnings
from collections.abc import Iterable
from html.entities import name2codepoint
from importlib import import_module
from typing import Literal

__all__ = ['slugify', 'smart_truncate', 'Backend', 'ReplacementStage', 'Algorithm']


# HTML 4 names, plus XML's fifth predefined entity, which HTML 4 lacks.
NAMED_ENTITIES = {**name2codepoint, 'apos': ord("'")}
ENTITY_PATTERN = re.compile(
    r'&(?:(?P<name>%s)|#(?P<decimal>\d+)|#[xX](?P<hexadecimal>[\da-fA-F]+));' % '|'.join(NAMED_ENTITIES))
QUOTE_PATTERN = re.compile(r"[']+")
DISALLOWED_CHARS_PATTERN = re.compile(r'[^-a-zA-Z0-9]+')
DISALLOWED_UNICODE_CHARS_PATTERN = re.compile(r'[\W_]+')
DUPLICATE_DASH_PATTERN = re.compile(r'-{2,}')
NUMBERS_PATTERN = re.compile(r'(?<=\d),(?=\d)')
DEFAULT_SEPARATOR = '-'
# Zero-width non-joiner/joiner and Mongolian vowel separator: spelling-significant
# inside words in Indic, Sinhala, Persian and Mongolian text (e.g. Sinhala "ශ්‍රී"),
# invisible noise elsewhere.
WORD_JOINERS = frozenset('\u200c\u200d\u180e')
# Invisible characters that carry no spelling: soft hyphen, direction marks, word
# joiner, BOM, variation selectors, tags. Backends disagree on them (dropped, a
# break, or even visible letters), so drop them up front.
INVISIBLE_PATTERN = re.compile(
    '[\u00ad\u061c\u200e\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff'
    '\U000e0001\U000e0020-\U000e007f\U000e0100-\U000e01ef]+')
# Invisible but meaningful in their scripts: the word joiners above, the combining
# grapheme joiner (it fixes the order of marks) and Mongolian variation selectors.
# Unicode mode keeps them inside words; they have no ASCII equivalent.
SCRIPT_CONTROLS_PATTERN = re.compile('[\u034f\u180b-\u180f\u200c\u200d]+')
# Unlike those, a zero-width space marks a word boundary (e.g. Thai, Khmer).
ZERO_WIDTH_SPACE = '\u200b'
# Python's \w excludes nonspacing/spacing combining marks (Mn/Mc), which split
# Devanagari, Tamil, Bengali, Thai, Arabic, Hebrew, etc. words apart.
COMBINING_MARK_CATEGORIES = frozenset(('Mn', 'Mc'))

Backend = Literal['auto', 'text-unidecode', 'unidecode', 'anyascii']
ReplacementStage = Literal['both', 'pre', 'post']
# Unused since 10.0.0; kept so that 9.x code importing it does not break.
Algorithm = Literal['legacy', 'modern']


def _numeric_reference(match: re.Match[str], digits: str, base: int) -> str:
    """Leave invalid references for ordinary filtering, independently of neighbors."""
    try:
        value = int(digits, base)
        if 0xD800 <= value <= 0xDFFF:
            return match.group(0)
        return chr(value)
    except (ValueError, OverflowError):
        return match.group(0)


def _decode_entities(text: str, entities: bool, decimal: bool, hexadecimal: bool) -> str:
    """Decode the references present in the input, once.

    A single pass keeps escaped references escaped: '&amp;#65;' means the text
    '&#65;', so its decoded ampersand must not start a new reference.
    """
    def decode(match: re.Match[str]) -> str:
        kind = match.lastgroup
        if kind == 'name' and entities:
            return chr(NAMED_ENTITIES[match['name']])
        if kind == 'decimal' and decimal:
            return _numeric_reference(match, match['decimal'], 10)
        if kind == 'hexadecimal' and hexadecimal:
            return _numeric_reference(match, match['hexadecimal'], 16)
        return match.group(0)

    return ENTITY_PATTERN.sub(decode, text)


def _drop_invisible(text: str, allow_unicode: bool) -> str:
    if text.isascii():
        return text
    if not allow_unicode:
        text = SCRIPT_CONTROLS_PATTERN.sub('', text)
    return INVISIBLE_PATTERN.sub('', text).replace(ZERO_WIDTH_SPACE, ' ')


def _transliterate(text: str, backend: Backend) -> str:
    # Every backend maps 7-bit ASCII to itself; skip importing one (text-unidecode's table is ~3 MB).
    if text.isascii():
        return text
    if backend == 'auto':
        try:
            module = import_module('unidecode')
        except ModuleNotFoundError as error:
            if error.name != 'unidecode':
                raise
            module = import_module('text_unidecode')
    else:
        module = import_module(backend.replace('-', '_'))
    # These third-party modules share a string-to-string API; some are untyped.
    result: str = getattr(module, 'anyascii' if backend == 'anyascii' else 'unidecode')(text)
    return result


def _is_combining_mark(char: str) -> bool:
    # Variation selectors are Mn but select emoji/glyph styles, not spelling.
    if '\ufe00' <= char <= '\ufe0f' or '\U000e0100' <= char <= '\U000e01ef':
        return False
    return unicodedata.category(char) in COMBINING_MARK_CATEGORIES


def _replace_disallowed_unicode(text: str) -> str:
    """Unicode-mode filter: [\\W_]+ -> '-', but keep words whole.

    A combining mark is a word character when it continues a word; a word joiner
    (WORD_JOINERS) is kept only between word parts. Identical to the plain [\\W_]+ filter
    for text without combining marks or joiners.
    """
    if text.isascii():  # No marks or joiners possible: keep the fast C regex path.
        return DISALLOWED_UNICODE_CHARS_PATTERN.sub(DEFAULT_SEPARATOR, text)
    chars: list[str] = []
    in_word = False
    last = len(text) - 1
    for index, char in enumerate(text):
        if char.isalnum():  # Same definition as str-pattern \w, minus '_'.
            in_word = True
        elif in_word and _is_combining_mark(char):
            pass
        elif in_word and char in WORD_JOINERS and index < last and (
                text[index + 1].isalnum() or _is_combining_mark(text[index + 1])):
            pass
        else:
            in_word = False
            char = DEFAULT_SEPARATOR
        chars.append(char)
    return ''.join(chars)


def smart_truncate(
    string: str,
    max_length: int = 0,
    word_boundary: bool = False,
    separator: str = " ",
    save_order: bool = False,
) -> str:
    """Public truncation helper, independent of slugify's own length handling.

    separator is stripped as a character set. Zero means unlimited; negative
    limits follow Python slicing. An empty separator raises ValueError only on
    the word-boundary path (word_boundary=True and the string at least
    max_length long); otherwise it is a plain cut.
    """
    string = string.strip(separator)
    if not max_length:
        return string
    if len(string) < max_length:
        return string
    if not word_boundary:
        return string[:max_length].strip(separator)
    if separator not in string:
        return string[:max_length]
    truncated = ''
    for word in string.split(separator):
        if word:
            next_len = len(truncated) + len(word)
            if next_len < max_length:
                truncated += '{}{}'.format(word, separator)
            elif next_len == max_length:
                truncated += '{}'.format(word)
                break
            elif save_order:
                break
    if not truncated:
        truncated = string[:max_length]
    return truncated.strip(separator)


def _truncate(text: str, max_length: int, word_boundary: bool, separator: str, save_order: bool) -> str:
    """Budget internal dash-separated tokens before mapping output delimiters.

    Output delimiters may also occur in words; never strip or split emitted text.
    Post replacements retain the historical global dash-to-separator mapping.
    """
    if max_length <= 0:
        return text.replace(DEFAULT_SEPARATOR, separator)
    output_length = len(text) + text.count(DEFAULT_SEPARATOR) * (len(separator) - 1)
    if output_length <= max_length:
        return text.replace(DEFAULT_SEPARATOR, separator)
    tokens = text.split(DEFAULT_SEPARATOR)
    if word_boundary:
        words: list[str] = []
        length = 0
        previous_index = 0
        first_word = True
        for index, word in enumerate(tokens):
            if not word:
                continue
            # Keep the full delimiter run attached to each retained word.
            # Skipping an oversized first word must not add a leading delimiter.
            delimiter = separator * (index - previous_index) if words or first_word else ''
            previous_index = index
            first_word = False
            next_length = length + len(delimiter) + len(word)
            if next_length <= max_length:
                words.append(delimiter + word)
                length = next_length
            elif save_order:
                break
        if words:
            return ''.join(words)
    # A hard cut may shorten a word but must not emit a partial/trailing delimiter.
    parts: list[str] = []
    length = 0
    previous_index = 0
    for index, word in enumerate(tokens):
        if not word:
            continue
        # Keep repeated delimiters with the next nonempty word until it fits.
        delimiter = separator * (index - previous_index)
        remaining = max_length - length - len(delimiter)
        if remaining <= 0:
            break
        # A cut must not separate a base character from its combining marks
        # (Tamil 'ழ்' without its mark is a different letter), nor leave an
        # invisible joiner dangling. A cluster that does not fit is dropped.
        cut = min(len(word), remaining)
        while 0 < cut < len(word) and _is_combining_mark(word[cut]):
            cut -= 1
        part = word[:cut].rstrip(''.join(WORD_JOINERS))
        if not part:
            break
        parts.append(delimiter + part)
        length += len(delimiter) + len(part)
        previous_index = index
        if len(word) > remaining:
            break
    return ''.join(parts)


def _custom_regex(regex_pattern: re.Pattern[str] | str | None) -> re.Pattern[str] | str | None:
    """Return a caller pattern, or None when the default filter should run.

    None and '' keep the historical default. A compiled pattern is always
    truthy, so an empty string source (``re.compile('')``) is detected from
    its pattern text. Empty-matching sources that are not empty, such as
    ``(?:)``, stay caller patterns. A bytes pattern is not that empty string.
    """
    if not regex_pattern:
        return None
    if isinstance(regex_pattern, re.Pattern) and regex_pattern.pattern == '':
        return None
    return regex_pattern


def slugify(
    text: str | bytes | bytearray,
    entities: bool = True,
    decimal: bool = True,
    hexadecimal: bool = True,
    max_length: int = 0,
    word_boundary: bool = False,
    separator: str = DEFAULT_SEPARATOR,
    save_order: bool = False,
    stopwords: Iterable[str] = (),
    regex_pattern: re.Pattern[str] | str | None = None,
    lowercase: bool = True,
    replacements: Iterable[Iterable[str]] = (),
    allow_unicode: bool = False,
    *,
    replacement_stage: ReplacementStage = 'both',
    backend: Backend = 'auto',
    **removed: object,
) -> str:
    """Make a readable slug from text.

    Bytes and bytearray are decoded as UTF-8, ignoring invalid bytes.
    max_length limits emitted characters, including separators; nonpositive
    means unlimited.
    replacements are ordered literal rules, before and after cleanup by default;
    replacement_stage selects 'pre', 'post' or 'both'. Post rules are unfiltered.
    regex_pattern matches disallowed characters. An empty string or empty
    compiled pattern keeps the default filter. stopwords match internal words.
    allow_unicode uses NFKC without transliteration. backend='auto' prefers
    installed Unidecode, falling back to text-unidecode; explicit choices do not
    fall back.
    """
    # Undocumented on purpose: 9.x calls may still pass 'algorithm', which does
    # nothing. Any other unknown name fails as it would without **removed.
    algorithm = removed.pop('algorithm', None)
    if removed:
        raise TypeError(f"slugify() got an unexpected keyword argument '{next(iter(removed))}'")
    if algorithm is not None:
        # DeprecationWarning is the category Python hides from end users by default.
        warnings.warn(
            "The legacy algorithm was removed in python-slugify 10.0.0; "
            "'algorithm' is a no-op and can be dropped. "
            "For the old output, pin python-slugify<10.",
            DeprecationWarning, stacklevel=2)
    # bool is an int subclass, so max_length=True would silently mean 1.
    if isinstance(max_length, bool) or not isinstance(max_length, int):
        raise TypeError(f"max_length must be an int, not {type(max_length).__name__}")
    if not isinstance(separator, str):
        raise TypeError(f"separator must be str, not {type(separator).__name__}")
    if not isinstance(text, str):
        if not isinstance(text, (bytes, bytearray)):
            raise TypeError(f'text must be str, bytes or bytearray, not {type(text).__name__}')
        text = text.decode('utf-8', 'ignore')
    if replacement_stage not in ('both', 'pre', 'post'):
        raise ValueError("replacement_stage must be 'both', 'pre' or 'post'")
    if backend not in ('auto', 'text-unidecode', 'unidecode', 'anyascii'):
        raise ValueError("backend must be 'auto', 'text-unidecode', 'unidecode' or 'anyascii'")

    # Materialize rules once: consumption of an iterator would affect output.
    rules = tuple((old, new) for old, new in replacements) if replacements else ()
    if rules and replacement_stage in ('both', 'pre'):
        for old, new in rules:
            text = text.replace(old, new)

    text = _decode_entities(text, entities, decimal, hexadecimal)
    pattern = _custom_regex(regex_pattern)
    # A custom Unicode filter decides for itself, e.g. to keep emoji sequences.
    if not (allow_unicode and pattern):
        text = _drop_invisible(text, allow_unicode)
    text = QUOTE_PATTERN.sub(DEFAULT_SEPARATOR, text)
    if allow_unicode:
        text = unicodedata.normalize('NFKC', text)
    else:
        text = _transliterate(unicodedata.normalize('NFKD', text), backend)
    if lowercase:
        text = text.lower()
    # After lowercasing: J + caron has no composed form, but j + caron does.
    text = unicodedata.normalize('NFKC' if allow_unicode else 'NFKD', text)
    text = QUOTE_PATTERN.sub('', text)
    text = NUMBERS_PATTERN.sub('', text)
    if pattern:
        text = re.sub(pattern, DEFAULT_SEPARATOR, text)
    elif allow_unicode:
        text = _replace_disallowed_unicode(text)
    else:
        text = DISALLOWED_CHARS_PATTERN.sub(DEFAULT_SEPARATOR, text)
    text = DUPLICATE_DASH_PATTERN.sub(DEFAULT_SEPARATOR, text).strip(DEFAULT_SEPARATOR)

    if stopwords:
        excluded = {word.lower() if lowercase else word for word in stopwords}
        text = DEFAULT_SEPARATOR.join(word for word in text.split(DEFAULT_SEPARATOR) if word not in excluded)
    if rules and replacement_stage in ('both', 'post'):
        for old, new in rules:
            text = text.replace(old, new)

    return _truncate(text, max_length, word_boundary, separator, save_order)
