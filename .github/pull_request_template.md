Pull requests are limited to maintainers. Everyone else: issues are welcome and
appreciated, see [CONTRIBUTING](https://github.com/un33k/python-slugify/blob/master/CONTRIBUTING.md).

- Which issue does it close?
- What changed, and how was it verified?
- Does it touch `slugify/_legacy.py` or `tests/test_legacy.py`? Those are frozen:
  any change to legacy output is rejected. New behavior belongs behind
  `algorithm='modern'`.
- Were `python -m pytest`, `python -m mypy`, and the style checks run?
