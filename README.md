<h1><picture><source media="(prefers-color-scheme: dark)" srcset="media/logo-dark.svg"><img src="media/logo.svg" alt="playpin" height="56"></picture></h1>

Pin bugs right where they live.

![Placing pins in the demo: a note on a floating rock, the camera moves, a second pin in turquoise, then the list is copied and Review mode is switched off](media/demo.gif)

Playpin is a small review tool for web games. Turn on review mode, click anywhere in your game world, and leave a note. Each pin stays at its position in the world, also when the camera moves. Copy or download the list when you are done.

> **Status:** in development. Not yet released.

**[Try the demo](https://beabits.github.io/playpin/demo/)**: a small meadow with four bugs to find.

## Features

- Pins in world coordinates, with an optional scene name
- Drag a new pin into place before saving, and edit notes later
- Five pin colors; each pin keeps its own
- Undo for the last 20 steps, also after a reload
- Copy the list, download it as a text file, or share it from a phone
- Mouse and touch, with keyboard shortcuts
- One JavaScript file, under 9 KB minified and gzipped, with no dependencies, no build step and no network requests

## Install

Download [`playpin.min.js`](playpin.min.js) and add it to your page. Once Playpin is published on npm, it can also be loaded from a CDN:

```html
<script src="https://cdn.jsdelivr.net/npm/playpin@1/playpin.min.js"></script>
```

After the npm release: `npm install playpin`. `playpin.js` is the same code, readable.

## Usage

```html
<script src="playpin.min.js"></script>
<script>
  Playpin.init({ canvas: document.querySelector('canvas') });
</script>
```

Turn on Review mode with the switch, or F2, to start reviewing. Turn it off to play again; the bar stays where it is. Leave Playpin out of the build you ship to players.

The list you copy or download is plain text, one line per pin:

```
Playpin · my-game · 2026-12-09 17:07
1. [meadow · x 340 y 362 · magenta] Rock floats above its shadow
2. [meadow · x 430 y 117 · turquoise] Flower growing in the pond
```

For games with a moving camera, tell Playpin where the camera is:

```js
const playpin = Playpin.init({
  canvas,
  getCamera: () => ({ x: camera.x, y: camera.y, zoom: camera.zoom }),
  getScene: () => currentScene.name
});
```

### With an AI assistant

Give Claude, ChatGPT or another assistant your game's code and this request:

> Add Playpin to my game with one script tag (playpin.min.js). Call `Playpin.init` with the game's canvas, a `getCamera` that returns `{ x, y, zoom }`, where `x` and `y` are the world position shown at the canvas's top left corner and `zoom` is canvas pixels per world unit, and a `getScene` that returns the current level or scene name. Load it only in development builds.

### Options

| Option | Default | |
|---|---|---|
| `canvas` | required | The game's canvas or element. |
| `getCamera` | none | Returns `{ x, y, zoom }`, see Coordinates. |
| `getScene` | none | Returns the current scene or level name. Pins only show in their own scene. |
| `id` | the page path | Name for this game's saved pins and file names. |
| `key` | `'F2'` | Key that turns review mode on and off. |
| `showPins` | `'always'` | `'reviewing'` hides pins while review mode is off. |
| `color` | `'#e23fc8'` | First pin color as a hex color, until the user picks one. |

`init` returns `pins` (a copy of the list), `text()` (the list as text), `setReviewing(on)` and `destroy()`, which removes Playpin from the page. The saved pins stay, and `init` can be called again. `Playpin.version` is the version number.

### Coordinates

A pin's position is `x = canvasX / zoom + camera.x`, where `canvasX` is measured in the canvas's own pixels from its top left corner, so CSS scaling and screen pixel density do not matter. `camera.x` and `camera.y` are the world position shown at that corner, and `zoom` is how many canvas pixels one world unit takes up. Positions are rounded to whole units. Without `getCamera`, pins use canvas pixels. Cameras that rotate are not supported.

### Keyboard

| Key | |
|---|---|
| F2 | Review mode on and off |
| Enter | Save a note (Shift+Enter for a new line) |
| Escape | Close the note or the open card |
| Ctrl+Z / Cmd+Z | Undo, while reviewing |

Pins themselves are placed with a mouse or a finger.

## Storage

Pins are saved in the browser's local storage, per `id`, and tabs with the same game share the list. If the browser refuses (private browsing, full storage), Playpin says so once, keeps the pins in memory and still lets you copy or download them. Each browser and device has its own list.

Review each game in one tab at a time. Tabs with the same game share the list, but two tabs saving in the same moment can lose a pin.

## Strict pages

Playpin works with a strict Content Security Policy. If the page requires Trusted Types, allow a policy named `playpin`:

```
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types playpin
```

## Limitations

- While reviewing, Playpin stops pointer, mouse and touch input on the game. A game that listens in the capture phase on `window` before Playpin is loaded still sees it, so load Playpin before the game.
- If the game canvas itself goes fullscreen, Playpin is hidden. Make the page or a container fullscreen instead.
- Tabs with the same game share one list. If two tabs save in the very same moment, before either has seen the other's save, the last save wins. Use one tab per game.
- On a screen too short for the note to fit above or below a pin, the note can cover it.
- On phones, pins can trail the game by a frame while the page scrolls. Where a pin is saved is not affected.
- In Brave on iPhone, Copy and Share do not work. Use Safari on iPhone.

## Compatibility

Tested by hand on real devices, with a pre-release version from before the last fixes:

- iPhone: Safari
- Android: Chrome and Brave
- macOS, in one browser

Tested automatically, with this version: Chromium, Firefox and WebKit (the engine behind Safari), on desktop and with phone-sized screens. The automated tests do not cover a real share menu or real phones.

Not tested yet: tablets, and the screen readers VoiceOver and TalkBack.

## Development

```
pip install playwright && playwright install chromium
python3 test/run.py
```

The tests run in Chromium. To run them in Firefox or WebKit, install that browser with Playwright and set `PLAYPIN_BROWSER=firefox` or `PLAYPIN_BROWSER=webkit`. GitHub Actions runs all three.

`npm run build` makes `playpin.min.js` from `playpin.js` with [esbuild](https://esbuild.github.io). The tests check that the two match, and that the minified file stays under 21 KB, and under 9 KB gzipped. `python3 media/record.py` records `media/demo.gif` from the demo again (needs ffmpeg).

## Feedback

[Report a bug](https://github.com/BeaBits/playpin/issues/new?template=bug_report.md). Playpin is finished and maintained: bugs are fixed, and new features are not planned. See [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) for security problems.

## Privacy

Playpin makes no network requests and collects no data. Notes stay in your browser unless you export them.

## License

The code is released under the [MIT License](LICENSE).

The Playpin name, logo and artwork are not covered by the license. If you publish a modified version, please give it a different name.
