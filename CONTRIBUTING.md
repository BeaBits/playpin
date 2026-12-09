# Contributing

Thank you for helping. Playpin is a small tool on purpose, so the bar for new features is high and the bar for fixes is low.

## Bugs

Open a [bug report](https://github.com/BeaBits/playpin/issues/new?template=bug_report.md) with the steps to reproduce it, the browser and the Playpin version (`Playpin.version`).

## Ideas

Open a [feature request](https://github.com/BeaBits/playpin/issues/new?template=feature_request.md) before writing code, so we can agree on it first.

## Pull requests

- Keep `playpin.js` one file, with no dependencies and no network requests.
- Add a test in `test/run.py` for every fix or change.
- Run `npm run build` and commit `playpin.min.js` together with `playpin.js`.
- Run `python3 test/run.py`. It needs Playwright with Chromium, and esbuild for the build and size checks. All tests must pass, and the minified file must stay under 21 KB, and under 9 KB gzipped.
- Add a line to `CHANGELOG.md`.

By contributing, you agree that your contribution is released under the MIT License.
