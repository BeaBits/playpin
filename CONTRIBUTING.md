# Contributing

Thank you for helping. Playpin is finished and maintained: bugs are fixed, and new features are not planned.

## Bugs

Open a [bug report](https://github.com/BeaBits/playpin/issues/new?template=bug_report.md) with the steps to reproduce it, the browser and the Playpin version (`Playpin.version`).

## Pull requests

- Keep `playpin.js` one file, with no dependencies and no network requests.
- Add a test in `test/run.py` for every fix or change.
- Run `npm run build` and commit `playpin.min.js` together with `playpin.js`.
- Run `python3 test/run.py`. It needs Playwright with Chromium (set `PLAYPIN_BROWSER` to `firefox` or `webkit` for the other engines), and esbuild for the build and size checks. All tests must pass, and the minified file must stay under 21 KB, and under 9 KB gzipped.
- Add a line to `CHANGELOG.md`.

By contributing, you agree that your contribution is released under the MIT License.
