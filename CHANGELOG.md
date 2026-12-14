# Changelog

## 1.0.0

First version. Not yet published as a release or on npm.

- Pins in world coordinates, with an optional scene name, through `getCamera` and `getScene`.
- Drag a new pin into place before saving it. Dragging anywhere in the game moves it, so a finger never covers the spot.
- Notes that can be edited later from the list.
- Five pin colors: magenta, turquoise, yellow, red and white. Each pin keeps its own.
- Undo for adding, editing, deleting and clearing, for the last 20 steps, also after a reload.
- Copy the list, download it as a text file, or share it from a phone. One line per pin, in local time.
- A compact bar with a Review mode switch, color, undo and list. The bar stays in place: the switch is pink when on and grey when off.
- A short hint the first time review mode goes on in a scene without pins, and a crosshair over the game while reviewing.
- Pins are saved in local storage per game, tabs with the same game share one list, and storage that fails or holds broken data is handled.
- While reviewing, pointer, mouse, touch and key input meant for Playpin does not reach the game.
- Works with mouse and touch, with keyboard shortcuts, and on pages with a strict Content Security Policy.
- `showPins`, `destroy()` and `Playpin.version`.
- Pins are drawn once per color and only redrawn when something changes. Measured in headless Chromium with 2000 pins and the camera moving every frame: about 60 frames per second on desktop, and about 40 with the CPU slowed down 4 times.
- One file, 20.5 KB minified and 8.2 KB gzipped, with no dependencies and no network requests.
- A demo with a small meadow and four bugs to find, a logo and a GIF.
