# Contributing

Thanks for wanting to help. This project keeps contributions simple on purpose.

## Issues first

**Issues are welcome and appreciated.** They are the best way to help.

AI has made pull requests quick and easy to raise, but each one still takes time
and care to review, so pull requests are now limited to maintainers. This applies
to every kind of change, including docs and tests.

1. **Open an issue.** Describe a real problem you ran into. Include the input,
   what you got, what you expected, and the versions involved.
2. **We take it from there.** If we agree on a change, [Dojo](https://heydojo.ai),
   which maintains this project on behalf of
   [@un33k](https://github.com/un33k), will write it.

**Found a security problem?** Please don't post the details publicly. Open an
issue that only asks for a private contact, and we'll follow up.

## What makes an issue easy to act on

- A short, runnable example that shows the problem.
- The `python-slugify` version, the Python version, and which transliteration
  backend you use (`text-unidecode`, `Unidecode`, or `anyascii`).
- Whether the problem is in the default (`legacy`) behavior or in
  `algorithm='modern'`.
- Whether it affects slugs you have already stored.

## For maintainers

- Branch off `master` and open the pull request against `master`.
- Link the issue, and keep the change as small as the fix allows.
- Never change legacy output. `slugify/_legacy.py` and `tests/test_legacy.py`
  are frozen. Output-changing improvements belong behind the explicit
  `algorithm='modern'` opt-in.
- Add coverage for changed behavior under `tests/`.
- Run the checks before submitting:

  ```sh
  python -m pytest
  python -m mypy
  python tools/check_dist.py
  ```

- Update `CHANGELOG.md` only if asked; the maintainer writes release notes.

## Releases

Releases are made by the maintainer, and only when shipped library behavior
changes. Documentation, test, and CI changes do not get their own release.
