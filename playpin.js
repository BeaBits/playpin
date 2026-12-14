/*! Playpin 1.0.0 – pin bugs right where they live. MIT License, (c) 2026 Bea Jakobsson. */
(function () {
  'use strict';

  const FORMAT = 1;
  const PIXEL = 2;
  const UNDO_STEPS = 20;
  // Pins are saved under 'playpin:' + id, so the chosen color has a key that no id can take.
  const COLOR_KEY = 'playpin-color';
  const HEX = /^#[0-9a-f]{6}$/i;
  const COLORS = [['Magenta', '#e23fc8'], ['Turquoise', '#1fc8d6'], ['Yellow', '#ffc531'], ['Red', '#ef4444'], ['White', '#f4f4f8']];
  const PENNANT = ['K......', 'KKK....', 'KAAKK..', 'KLAAAKK', 'KAAAKK.', 'KAKK...', 'KK.....', 'K......', 'K......', 'K......', 'K......', 'KK.....'];

  // --accent is Playpin's magenta. --strong is a deeper magenta behind white text, for contrast.
  const CSS = `
:host { all: initial; --accent: #e23fc8; --strong: #c42aa9; }
* { box-sizing: border-box; font: 14px/1.4 system-ui, -apple-system, 'Segoe UI', sans-serif; }
canvas { position: fixed; pointer-events: none; z-index: 2147483000; }
.bar, .card, .sheet, .toast, .hint { position: fixed; z-index: 2147483001; background: #16161a; color: #f4f4f8; box-shadow: 0 6px 20px #0007; }
button { color: inherit; background: none; border: 0; padding: 0; cursor: pointer; display: grid; place-items: center; touch-action: manipulation; }
button:disabled { opacity: .35; cursor: default; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
svg { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.bar { display: flex; align-items: center; gap: 4px; padding: 4px 6px 4px 14px; border-radius: 999px; }
.switch { display: flex; align-items: center; gap: 10px; padding: 0 8px 0 0; min-height: 44px; }
.track { width: 44px; height: 26px; border-radius: 13px; background: #62626e; position: relative; transition: background .2s; }
.track::after { content: ''; position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: transform .2s; }
[aria-checked="true"] .track { background: var(--accent); }
[aria-checked="true"] .track::after { transform: translateX(18px); }
.icon { width: 44px; height: 44px; border-radius: 50%; position: relative; }
.icon:hover:not(:disabled) { background: #26262e; }
.dot span { width: 22px; height: 22px; border-radius: 50%; background: var(--pin); box-shadow: 0 0 0 2px #16161a, 0 0 0 4px #f4f4f8; }
.badge { position: absolute; top: 3px; right: 1px; min-width: 18px; height: 18px; padding: 0 5px; border-radius: 9px; background: var(--strong); color: #fff; font-size: 11px; line-height: 18px; text-align: center; }
.card { border-radius: 16px; overflow: hidden; }
.swatches { display: flex; gap: 4px; padding: 6px 8px; }
.swatches button { width: 44px; height: 44px; padding: 5px; border: 2px solid transparent; border-radius: 50%; background-clip: content-box; }
.swatches [aria-pressed="true"] { border-color: #f4f4f8; }
ol { list-style: none; margin: 0; padding: 0; max-height: 220px; overflow-y: auto; }
li { display: flex; align-items: center; padding-right: 2px; border-bottom: 1px solid #2a2a33; }
.row { flex: 1; min-width: 0; min-height: 44px; display: flex; align-items: center; gap: 8px; padding: 0 0 0 14px; text-align: left; }
li:hover { background: #1f1f26; }
.chip { width: 10px; height: 10px; border-radius: 50%; flex: none; }
.where { color: #b9b3c2; font: 12px ui-monospace, monospace; white-space: nowrap; }
.text { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.del { width: 44px; height: 44px; color: #8d8794; border-radius: 50%; }
.foot { display: flex; align-items: center; justify-content: space-between; padding: 6px 6px 6px 14px; color: #8d8794; }
.foot div { display: flex; gap: 6px; color: #f4f4f8; }
@media (max-width: 380px) { .count { display: none; } .foot { justify-content: flex-end; } }
.empty { padding: 14px; color: #8d8794; border-bottom: 1px solid #2a2a33; }
.text-btn { display: inline-grid; min-height: 44px; padding: 0 16px; border-radius: 999px; background: #26262e; }
.clear { color: #ff8f8f; }
.sheet.top { top: 14px; bottom: auto; }
.sheet { left: 50%; bottom: 14px; transform: translateX(-50%); width: min(480px, calc(100vw - 24px)); padding: 14px; border-radius: 16px; z-index: 2147483002; }
label { display: block; color: #b9b3c2; font-size: 12px; margin-bottom: 8px; }
textarea { width: 100%; min-height: 64px; resize: vertical; font-size: 16px; background: #0d0d10; color: inherit; border: 1px solid #33333d; border-radius: 10px; padding: 10px; }
.actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 10px; }
.primary { background: var(--strong); color: #fff; }
.toast { left: 50%; top: 16px; transform: translateX(-50%); max-width: calc(100vw - 24px); display: flex; align-items: center; gap: 10px; padding: 4px 4px 4px 16px; min-height: 52px; border-radius: 26px; z-index: 2147483003; }
.hint { padding: 10px 16px; border-radius: 999px; pointer-events: none; z-index: 2147483003; }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 339px) { .bar { padding-left: 8px; } .switch { gap: 6px; padding-right: 4px; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
[hidden] { display: none !important; }`;

  const ICONS = {
    undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
    list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    del: '<path d="M6 6l12 12M18 6 6 18"/>'
  };
  const icon = (name) => '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICONS[name] + '</svg>';

  const HTML = `<canvas aria-hidden="true"></canvas>
<div class="bar" role="toolbar" aria-label="Playpin">
  <button class="switch" role="switch" aria-checked="false"><span class="name">Review mode</span><span class="track"></span></button>
  <button class="icon dot" aria-expanded="false"><span></span></button>
  <button class="icon undo" aria-label="Undo" title="Undo">${icon('undo')}</button>
  <button class="icon open" aria-label="Show list" aria-expanded="false">${icon('list')}<span class="badge"></span></button>
</div>
<div class="card swatches" role="group" aria-label="Pin color" hidden></div>
<section class="card list" aria-label="Pins" hidden>
  <ol></ol>
  <div class="empty">No pins yet. Go find something broken.</div>
  <div class="foot"><span class="count"></span><div><button class="text-btn copy">Copy</button><button class="text-btn export"></button><button class="text-btn clear">Clear all</button></div></div>
</section>
<form class="sheet" hidden>
  <label for="note"></label>
  <textarea id="note" placeholder="What's wrong here?"></textarea>
  <div class="actions"><button type="button" class="text-btn cancel">Cancel</button><button class="text-btn primary">Save</button></div>
</form>
<div class="toast" role="status" hidden></div>
<div class="hint" role="status" hidden></div>
<div class="sr" role="status"></div>`;

  // One Playpin per page, so its state lives here. destroy() resets it.
  let opts, game, host, root, ctx, storageKey, color, policy;
  let pins, next, history, reviewing, draft, editing, drag, blink, drop, changes, drawn, placed;
  let toastTimer, focusTimer, hintTimer, raf, keep, warned, warnPending, listeners, failed, lastCamera, lastScene;
  let hinted, input, cursor;
  const sprites = new Map();
  const $ = (s) => root.querySelector(s);
  const coarse = matchMedia('(pointer: coarse)');
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const touch = () => coarse.matches;
  const plural = (n) => n + (n === 1 ? ' pin' : ' pins');
  const sheetOpen = () => !$('.sheet').hidden;

  function reset() {
    pins = []; next = 1; history = [];
    reviewing = false; draft = editing = drag = null;
    blink = { nr: 0, until: 0 }; drop = { pin: null, at: 0 };
    changes = 0; drawn = placed = '';
    keep = warned = warnPending = hinted = false; input = ''; cursor = null; listeners = []; failed = new Set();
    lastCamera = { x: 0, y: 0, zoom: 1 }; lastScene = '';
  }

  function init(options) {
    if (host) throw new Error('Playpin is already running on this page. Call destroy() first.');
    opts = Object.assign({ color: COLORS[0][1], key: 'F2', id: location.pathname, showPins: 'always' }, options);
    game = opts.canvas;
    if (!game) throw new Error('Playpin: pass the game element as `canvas`.');
    if (!HEX.test(opts.color)) {
      console.warn('Playpin: color must look like #e23fc8, so the default is used.');
      opts.color = COLORS[0][1];
    }
    reset();
    storageKey = 'playpin:' + opts.id;
    load();

    // A shadow root keeps the game's CSS and Playpin's apart.
    host = document.createElement('div');
    try {
      build();
    } catch (e) {
      // A failed start leaves nothing behind, so init() can be called again.
      destroy();
      throw e;
    }
    return {
      get pins() { return pins.map((p) => Object.assign({}, p)); },
      text: asText,
      setReviewing,
      destroy
    };
  }

  function build() {
    host.setAttribute('data-playpin', '');
    root = host.attachShadow({ mode: 'open' });
    styles(CSS);
    setHTML(root, HTML);
    document.body.appendChild(host);
    ctx = $('canvas').getContext('2d');

    for (const [name, hex] of COLORS) {
      const b = document.createElement('button');
      b.dataset.color = hex;
      b.style.backgroundColor = hex;
      b.setAttribute('aria-label', name);
      b.onclick = () => {
        setColor(hex);
        try { localStorage.setItem(COLOR_KEY, hex); } catch (e) { /* not remembered */ }
        openOnly(null);
        $('.dot').focus();
      };
      $('.swatches').appendChild(b);
    }
    let start = opts.color;
    try {
      const saved = localStorage.getItem(COLOR_KEY);
      if (COLORS.some((c) => c[1] === saved)) start = saved;
    } catch (e) { /* use the default */ }
    setColor(start);

    $('.switch').title = 'Review mode (' + opts.key + ')';
    // How the switch was used decides the wording of the hint: a tap, a click, or a key (detail 0).
    $('.switch').onpointerdown = (e) => { input = e.pointerType === 'mouse' ? 'mouse' : 'touch'; };
    $('.switch').onclick = (e) => { setReviewing(!reviewing, e.detail === 0 ? 'key' : input); input = ''; };
    $('.dot').onclick = () => openOnly($('.swatches').hidden ? 'swatches' : null);
    $('.open').onclick = () => openOnly($('.list').hidden ? 'list' : null);
    $('.undo').onclick = undo;
    $('.copy').onclick = copy;
    $('.export').textContent = shares() ? 'Share' : 'Download';
    $('.export').onclick = exportList;
    $('.clear').onclick = clear;
    $('.cancel').onclick = closeSheet;
    $('.sheet').onsubmit = savePin;
    listen();
    render();
    raf = requestAnimationFrame(frame);
  }

  // Takes Playpin off the page: listeners, timers, the drawing loop and the interface.
  // The saved pins stay in storage, and init() can be called again.
  function destroy() {
    if (!host) return;
    for (const [type, fn, options] of listeners) window.removeEventListener(type, fn, options);
    cancelAnimationFrame(raf);
    clearTimeout(toastTimer);
    clearTimeout(focusTimer);
    clearTimeout(hintTimer);
    if (cursor !== null) game.style.cursor = cursor;
    host.remove();
    host = root = ctx = game = null;
    reset();
  }

  // Pages with a strict Content Security Policy block <style> tags, so the styles go in as
  // a constructed stylesheet where the browser has them.
  function styles(css) {
    if (root.adoptedStyleSheets && 'replaceSync' in CSSStyleSheet.prototype) {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(css);
      root.adoptedStyleSheets = [sheet];
    } else {
      const tag = document.createElement('style');
      tag.textContent = css;
      root.appendChild(tag);
    }
  }

  // Pages that require Trusted Types must allow a policy named "playpin". The HTML is
  // Playpin's own; notes are always added as text.
  function setHTML(el, html) {
    if (window.trustedTypes && !policy) policy = trustedTypes.createPolicy('playpin', { createHTML: (h) => h });
    el.innerHTML = policy ? policy.createHTML(html) : html;
  }

  // Saved data is checked before use. Data from another format version is left untouched,
  // and nothing is saved over it.
  function load() {
    pins = []; next = 1; history = [];
    let saved;
    try { saved = JSON.parse(localStorage.getItem(storageKey)); } catch (e) { return; }
    if (!saved) return;
    if (saved.format !== FORMAT) {
      keep = true;
      console.warn('Playpin: saved pins have another format, so they are kept and new pins are not saved.');
      return;
    }
    const valid = (p) => p && Number.isInteger(p.nr) && p.nr > 0 && Number.isFinite(p.x) && Number.isFinite(p.y);
    const str = (v) => typeof v === 'string' ? v : '';
    const clean = (p) => Object.assign({}, p, { scene: str(p.scene), text: str(p.text), color: HEX.test(p.color) ? p.color : opts.color });
    pins = Array.isArray(saved.pins) ? saved.pins.filter(valid).map(clean) : [];
    next = pins.reduce((n, p) => Math.max(n, p.nr + 1), Number.isInteger(saved.next) && saved.next > 0 ? saved.next : 1);
    // Undo steps are checked the same way, so a broken step can't bring back a broken pin.
    history = (Array.isArray(saved.history) ? saved.history : []).map((s) => {
      if (!s) return null;
      if (s.type === 'add') return Number.isInteger(s.nr) ? { type: 'add', nr: s.nr } : null;
      if (s.type === 'edit') return Number.isInteger(s.nr) ? { type: 'edit', nr: s.nr, text: str(s.text) } : null;
      if (s.type === 'delete') return valid(s.pin) ? { type: 'delete', pin: clean(s.pin), index: Number.isInteger(s.index) ? s.index : 0 } : null;
      if (s.type === 'clear' && Array.isArray(s.pins)) return { type: 'clear', pins: s.pins.filter(valid).map(clean), next: Number.isInteger(s.next) ? s.next : 1 };
      return null;
    }).filter(Boolean);
  }

  // If the browser refuses to save, say so once. The pins stay in memory and can still be exported.
  function save() {
    let ok = !keep;
    if (ok) try { localStorage.setItem(storageKey, JSON.stringify({ format: FORMAT, pins, next, history })); } catch (e) { ok = false; }
    // The warning is added to the message the action shows, or shown on its own, so it is never
    // replaced before it is seen.
    if (!ok && !warned) {
      warned = warnPending = true;
      queueMicrotask(() => { if (warnPending && root) showToast(''); });
    }
  }

  // New pins get the chosen color. Pins already placed keep their own.
  // The interface keeps Playpin's own magenta; only the color dot follows the choice.
  function setColor(hex) {
    color = hex;
    host.style.setProperty('--pin', hex);
    $('.dot').setAttribute('aria-label', 'Pin color: ' + colorName(hex));
    for (const b of $('.swatches').children) b.setAttribute('aria-pressed', String(b.dataset.color === hex));
  }

  // Each pennant color is drawn once, at the screen's own pixel size, and then stamped
  // without scaling, so thousands of pins stay cheap.
  function sprite(hex, cell) {
    const id = hex + cell;
    if (sprites.has(id)) return sprites.get(id);
    const edge = lighten(hex);
    const c = document.createElement('canvas');
    c.width = PENNANT[0].length * cell;
    c.height = PENNANT.length * cell;
    const g = c.getContext('2d');
    PENNANT.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch === '.') return;
      g.fillStyle = ch === 'K' ? '#16161a' : ch === 'L' ? edge : hex;
      g.fillRect(x * cell, y * cell, cell, cell);
    }));
    sprites.set(id, c);
    return c;
  }

  function lighten(hex) {
    const n = parseInt(hex.slice(1), 16);
    return 'rgb(' + [n >> 16, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * 0.55)) + ')';
  }

  function colorName(hex) {
    const found = COLORS.find((c) => c[1] === hex);
    return found ? found[0].toLowerCase() : hex;
  }

  // Only one of the two cards is open at a time.
  function openOnly(which) {
    $('.swatches').hidden = which !== 'swatches';
    $('.list').hidden = which !== 'list';
    $('.dot').setAttribute('aria-expanded', String(which === 'swatches'));
    $('.open').setAttribute('aria-expanded', String(which === 'list'));
    $('.open').setAttribute('aria-label', which === 'list' ? 'Hide list' : 'Show list');
    render();
  }

  // The bar stays in place, on and off. Only the switch changes.
  function setReviewing(on, via) {
    if (on !== reviewing) {
      // A crosshair over the game shows that a click places a pin. The game's own cursor comes back after.
      if (on) { cursor = game.style.cursor; game.style.cursor = 'crosshair'; }
      else { game.style.cursor = cursor; cursor = null; }
    }
    reviewing = on;
    $('.switch').setAttribute('aria-checked', String(on));
    if (on) hint(via);
    else {
      hideHint();
      openOnly(null);
      closeSheet();
      // After a click or tap the game gets its keys back at once. Keyboard focus stays put.
      const focused = root.activeElement;
      if (focused && !focused.matches(':focus-visible')) focused.blur();
    }
    render();
  }

  // The first time review mode goes on in a scene without pins, a short hint says what to do.
  // It sits by the bar, lets taps through to the game, takes no focus and goes away by itself
  // or when a pin is placed. Taps and touch get "Tap", a mouse or a key gets "Click".
  function hint(via) {
    if (hinted || pins.some((p) => (p.scene || '') === scene())) return;
    hinted = true;
    const tap = via ? via === 'touch' : touch();
    $('.hint').textContent = (tap ? 'Tap' : 'Click') + ' the game to place a pin.';
    $('.hint').hidden = false;
    clearTimeout(hintTimer);
    hintTimer = setTimeout(hideHint, 4000);
    render();
  }

  function hideHint() {
    clearTimeout(hintTimer);
    if (root) $('.hint').hidden = true;
  }

  // getCamera returns the world position shown at the game canvas's top left corner, in the
  // game's own pixels, and how many canvas pixels one world unit takes up.
  // A getCamera or getScene that throws is reported once, not every frame, and the last
  // value that worked is used meanwhile.
  function report(name, e) {
    if (!failed.has(name)) console.warn('Playpin: ' + name + ' threw an error, so the last value is used.', e);
    failed.add(name);
  }

  function camera() {
    try {
      const c = (opts.getCamera && opts.getCamera()) || {};
      lastCamera = { x: c.x || 0, y: c.y || 0, zoom: c.zoom || 1 };
    } catch (e) { report('getCamera', e); }
    return lastCamera;
  }

  function scene() {
    try {
      lastScene = opts.getScene ? String(opts.getScene() || '') : '';
    } catch (e) { report('getScene', e); }
    return lastScene;
  }

  // The game's own pixel size, which can differ from its size on screen (CSS scaling).
  function view() {
    const rect = game.getBoundingClientRect();
    return { rect, sx: rect.width / (game.width || rect.width), sy: rect.height / (game.height || rect.height) };
  }

  // The list shows the color as a dot, so the color name is only written out in the copied text.
  function describe(pin, withColor) {
    const color = withColor ? ' · ' + colorName(pin.color || opts.color) : '';
    return pin.nr + '. [' + (pin.scene ? pin.scene + ' · ' : '') + 'x ' + pin.x + ' y ' + pin.y + color + ']';
  }

  // Local date and time, as the reviewer sees them on their clock: 2026-12-09 17:07.
  function stamp() {
    const d = new Date();
    const two = (n) => String(n).padStart(2, '0');
    return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()) + ' ' + two(d.getHours()) + ':' + two(d.getMinutes());
  }

  function asText() {
    // One line per pin, also when a note has line breaks, so the list stays easy to read and parse.
    return ['Playpin · ' + opts.id + ' · ' + stamp()].concat(pins.map((p) => describe(p, true) + ' ' + p.text.replace(/\s*\n\s*/g, ' / '))).join('\n');
  }

  function render() {
    changes++;
    // While a note is open, the list can't change under it.
    const busy = sheetOpen();
    // The rows are only built while the list is open, so a long list costs nothing while playing.
    const list = $('ol');
    const rows = document.createDocumentFragment();
    if (!$('.list').hidden) {
      const cross = document.createElement('button');
      cross.className = 'del';
      setHTML(cross, icon('del'));
      for (let i = pins.length - 1; i >= 0; i--) {
        const pin = pins[i];
        const li = document.createElement('li');
        const row = document.createElement('button');
        const chip = document.createElement('span');
        const where = document.createElement('span');
        const text = document.createElement('span');
        const del = cross.cloneNode(true);
        chip.className = 'chip';
        chip.style.backgroundColor = pin.color || opts.color;
        chip.title = colorName(pin.color || opts.color);
        where.className = 'where';
        where.textContent = describe(pin);
        text.className = 'text';
        text.textContent = pin.text;
        del.setAttribute('aria-label', 'Delete pin ' + pin.nr);
        del.disabled = busy;
        del.onclick = () => remove(pin);
        row.className = 'row';
        row.title = 'Show in the game and edit the note';
        row.disabled = busy;
        row.onclick = () => {
          blink = { nr: pin.nr, until: performance.now() + 1800 };
          openSheet(pin, true);
        };
        row.append(chip, where, text);
        li.append(row, del);
        rows.appendChild(li);
      }
    }
    list.replaceChildren(rows);
    $('.count').textContent = plural(pins.length);
    $('.badge').textContent = pins.length;
    $('.badge').hidden = pins.length === 0;
    $('.empty').hidden = pins.length > 0;
    $('.copy').disabled = $('.export').disabled = pins.length === 0;
    $('.clear').disabled = busy || pins.length === 0;
    $('.undo').disabled = busy || history.length === 0;
  }

  function showToast(message, withUndo, ms) {
    if (!root) return;
    if (warnPending) {
      message = (message ? message + ' ' : '') + 'Pins are not being saved in this browser. Copy or download them before you leave.';
      warnPending = false;
      ms = 8000;
    }
    const toast = $('.toast');
    clearTimeout(toastTimer);
    toast.textContent = message;
    if (withUndo) {
      const b = document.createElement('button');
      b.textContent = 'Undo';
      b.className = 'text-btn';
      b.onclick = undo;
      toast.appendChild(b);
    }
    toast.hidden = false;
    toastTimer = setTimeout(() => { toast.hidden = true; }, ms || (withUndo ? 6000 : 1800));
  }

  // A new pin can be dragged into place before it is saved. A saved pin's note can be edited.
  function openSheet(pin, existing) {
    draft = existing ? null : pin;
    editing = existing ? pin : null;
    label();
    $('textarea').value = existing && pin.text !== '(no note)' ? pin.text : '';
    $('.sheet').hidden = false;
    placeSheet();
    render();
    // On phones the keyboard would push the game out of view, so it opens only when the note field is tapped.
    if (!touch() || existing) focusTimer = setTimeout(() => $('textarea').focus(), 0);
  }

  // The note sits at the bottom of the screen, unless it would cover the pin there and not at
  // the top. Checked when it opens, while the pin is dragged and when the window changes.
  function placeSheet() {
    const pin = draft || editing;
    if (!pin || $('.sheet').hidden) return;
    const { rect, sy } = view();
    const cam = camera();
    const y = rect.top + (pin.y - cam.y) * cam.zoom * sy;
    const h = $('.sheet').offsetHeight;
    const covers = (top) => y + 12 > top && y - 36 < top + h;
    $('.sheet').classList.toggle('top', covers(innerHeight - 14 - h) && !covers(14));
  }

  function label() {
    const pin = draft || editing;
    $('label').textContent = (editing ? 'Edit pin ' : 'Pin ') + describe(pin).replace(/\. \[(.*)\]$/, ' · $1') + (draft ? ' · drag to adjust' : '');
  }

  function closeSheet() {
    const inside = $('.sheet').contains(root.activeElement);
    const fromList = !!editing;
    draft = editing = drag = null;
    $('.sheet').hidden = true;
    render();
    // After a new pin, the keys go back to the game, so the player can walk on right away.
    // After editing from the list, focus goes back to the list.
    if (inside) {
      if (fromList && !$('.list').hidden) $('.open').focus();
      else root.activeElement.blur();
    }
  }

  function savePin(e) {
    e.preventDefault();
    const text = $('textarea').value.trim() || '(no note)';
    if (editing) {
      // Another tab may have saved meanwhile, so the edit goes to the pin as it is now.
      const pin = pins.find((p) => p.nr === editing.nr);
      if (!pin) {
        const nr = editing.nr;
        closeSheet();
        showToast('Pin ' + nr + ' was deleted in another tab.');
        return;
      }
      if (text !== pin.text) {
        record({ type: 'edit', nr: pin.nr, text: pin.text });
        pin.text = text;
      }
      $('.sr').textContent = 'Pin ' + pin.nr + ' updated.';
    } else if (draft) {
      draft.nr = Math.max(draft.nr, next);
      draft.text = text;
      draft.time = Date.now();
      pins.push(draft);
      record({ type: 'add', nr: draft.nr });
      next = draft.nr + 1;
      $('.sr').textContent = 'Pin ' + draft.nr + ' saved.';
    } else return;
    closeSheet();
    save();
  }

  function remove(pin) {
    record({ type: 'delete', pin, index: pins.indexOf(pin) });
    pins = pins.filter((p) => p !== pin);
    save();
    render();
    showToast('Pin ' + pin.nr + ' deleted.', true);
  }

  function clear() {
    const count = pins.length;
    record({ type: 'clear', pins, next });
    pins = [];
    next = 1;
    save();
    render();
    showToast('Cleared ' + plural(count) + '.', true);
  }

  // Every change can be undone, also after a reload: the last steps are saved with the pins.
  // A new step hides the toast, so its Undo button always undoes what the toast describes.
  function record(step) {
    history.push(step);
    if (history.length > UNDO_STEPS) history.shift();
    $('.toast').hidden = true;
  }

  function undo() {
    if (sheetOpen()) return;
    const step = history.pop();
    $('.toast').hidden = true;
    if (!step) return;
    if (step.type === 'add') {
      pins = pins.filter((p) => p.nr !== step.nr);
      if (next === step.nr + 1) next = step.nr;
    } else if (step.type === 'delete') {
      pins.splice(Math.min(step.index, pins.length), 0, step.pin);
    } else if (step.type === 'edit') {
      const pin = pins.find((p) => p.nr === step.nr);
      if (pin) pin.text = step.text;
    } else {
      pins = step.pins.concat(pins);
      next = Math.max(next, step.next);
    }
    save();
    render();
  }

  // The clipboard API is often blocked (local files, embedded previews), so fall back to execCommand.
  // "Copied" is only shown when the browser confirms it. Every other outcome, also a clipboard
  // that never answers, gets a message that points to the other way out.
  // Messages count the pins in the copied text, and an answer that arrives after destroy() is
  // ignored, also when a new Playpin has started since.
  function copy() {
    const text = asText();
    const count = pins.length;
    const mine = root;
    let settled = false;
    const done = () => { settled = true; if (root === mine) showToast('Copied ' + plural(count)); };
    const blocked = (why) => { settled = true; if (root === mine) showToast(why + ' Use ' + $('.export').textContent + ' instead.', false, 6000); };
    const byHand = () => {
      if (root !== mine) return;
      const area = document.createElement('textarea');
      area.value = text;
      area.readOnly = true;
      root.appendChild(area);
      area.select();
      area.setSelectionRange(0, text.length);
      let ok = false;
      try { ok = area.selectionEnd - area.selectionStart === text.length && document.execCommand('copy'); } catch (e) { /* blocked */ }
      area.remove();
      if (ok) done(); else blocked('The browser blocked copying.');
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, byHand);
      setTimeout(() => { if (!settled) blocked('Copying did not finish.'); }, 2000);
    } else byHand();
  }

  // Phones get the share menu, where the file can also be saved. Computers download it.
  function shares() {
    return !!navigator.canShare && touch();
  }

  function exportList() {
    const slug = opts.id.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'pins';
    const file = new File([asText()], 'playpin-' + slug + '-' + stamp().slice(0, 10) + '.txt', { type: 'text/plain' });
    const count = pins.length;
    const mine = root;
    if (shares() && navigator.canShare({ files: [file] })) {
      // The share promise only resolves when the file was handed on, so that is confirmed.
      navigator.share({ files: [file] }).then(
        () => { if (root === mine) showToast('Shared ' + plural(count)); },
        (e) => { if (e.name !== 'AbortError' && root === mine) download(file); });
    } else download(file);
  }

  function download(file) {
    if (!root) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(file);
    a.download = file.name;
    root.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    // A browser never confirms a download, so the message says what to do if nothing came.
    showToast('Download requested. If no file appears, use Copy.', false, 6000);
  }

  // A text field of the game's own, where Ctrl+Z belongs to the field.
  const typing = (el) => el instanceof Element && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

  function on(type, fn, options) {
    window.addEventListener(type, fn, options);
    listeners.push([type, fn, options]);
  }

  function listen() {
    const capture = { capture: true, passive: false };

    // These run before the interception below, which stops the game's own listeners.
    // Only the pointer that started a drag moves the pin, and letting go ends the drag.
    on('pointermove', (e) => {
      if (!drag || !draft || e.pointerId !== drag.id) return;
      const { sx, sy } = view();
      const zoom = camera().zoom;
      draft.x = Math.round(drag.x + (e.clientX - drag.cx) / sx / zoom);
      draft.y = Math.round(drag.y + (e.clientY - drag.cy) / sy / zoom);
      label();
      placeSheet();
    }, capture);
    for (const type of ['pointerup', 'pointercancel']) on(type, (e) => { if (drag && e.pointerId === drag.id) drag = null; }, true);

    // While reviewing, pointer, mouse and touch input on the game is Playpin's. Listening on
    // window in the capture phase keeps it from the game's own listeners, unless the game
    // registered capture listeners on window before Playpin.
    for (const type of ['pointerdown', 'pointermove', 'pointerup', 'mousedown', 'mousemove', 'mouseup', 'click', 'dblclick', 'auxclick', 'contextmenu', 'touchstart', 'touchmove', 'touchend']) {
      on(type, (e) => {
        if (!reviewing || !(e.target instanceof Node) || !game.contains(e.target)) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        // Only a plain click or the first finger places or drags a pin.
        if (type !== 'pointerdown' || !e.isPrimary || e.button !== 0 || editing) return;
        if (!draft) {
          const { rect, sx, sy } = view();
          const cam = camera();
          const pin = {
            nr: next,
            scene: scene(),
            x: Math.round((e.clientX - rect.left) / sx / cam.zoom + cam.x),
            y: Math.round((e.clientY - rect.top) / sy / cam.zoom + cam.y),
            color,
            text: ''
          };
          drop = { pin, at: performance.now() };
          hideHint();
          openSheet(pin);
        }
        // Dragging anywhere in the game moves the new pin by the same distance,
        // so the finger never has to cover the spot it is marking.
        drag = { id: e.pointerId, cx: e.clientX, cy: e.clientY, x: draft.x, y: draft.y };
      }, capture);
    }

    // Another tab with the same game saved: take over its list, so neither tab overwrites the other.
    on('storage', (e) => {
      if (e.key !== storageKey) return;
      load();
      render();
    });

    // Games often listen for keys on window. Keys typed into Playpin stop here, and
    // Playpin's own shortcuts are handled in the same place.
    for (const type of ['keydown', 'keyup', 'keypress']) {
      on(type, (e) => {
        const path = e.composedPath();
        const inside = path.includes(host);
        if (type === 'keydown') {
          let handled = true;
          if (inside && e.key === 'Escape' && sheetOpen()) closeSheet();
          else if (inside && e.key === 'Escape' && !($('.list').hidden && $('.swatches').hidden)) {
            $($('.list').hidden ? '.dot' : '.open').focus();
            openOnly(null);
          }
          else if (inside && e.key === 'Enter' && !e.shiftKey && path[0] === $('textarea')) $('.sheet').requestSubmit();
          else if ((e.ctrlKey || e.metaKey) && e.key === 'z' && reviewing && !sheetOpen() && !typing(path[0])) undo();
          else if (!inside && e.key === opts.key) setReviewing(!reviewing, 'key');
          else handled = false;
          if (handled) { e.preventDefault(); e.stopPropagation(); return; }
        }
        if (inside) e.stopPropagation();
      }, true);
    }
  }

  // The bar sits below the game when there is room, otherwise inside its lower edge.
  // Everything stays on screen.
  function place(rect) {
    const clampX = (x, width) => Math.max(8, Math.min(x, innerWidth - width - 8));
    const bar = $('.bar');
    const below = innerHeight - rect.bottom;
    const docked = below >= bar.offsetHeight + 20;
    const left = clampX(rect.left + (docked ? 0 : 10), bar.offsetWidth);
    bar.style.left = left + 'px';
    bar.style.top = docked ? rect.bottom + 10 + 'px' : '';
    bar.style.bottom = docked ? '' : Math.max(8, below + 10) + 'px';

    // Cards open below the bar when they fit there, so they don't cover the game.
    // Otherwise they open on the side with the most room.
    const b = bar.getBoundingClientRect();
    const tip = $('.hint');
    if (!tip.hidden) {
      const above = b.top - tip.offsetHeight - 8 >= 8;
      tip.style.left = clampX(left, tip.offsetWidth) + 'px';
      tip.style.top = above ? b.top - tip.offsetHeight - 8 + 'px' : b.bottom + 8 + 'px';
    }
    for (const card of [$('.swatches'), $('.list')]) {
      const room = innerHeight - b.bottom - 16;
      const downward = room >= card.offsetHeight || room > b.top;
      const width = card.classList.contains('list') ? Math.min(rect.width - (docked ? 0 : 20), 520, innerWidth - 16) : card.offsetWidth;
      card.style.width = card.classList.contains('list') ? width + 'px' : '';
      card.style.left = clampX(left, width) + 'px';
      card.style.top = downward ? b.bottom + 8 + 'px' : '';
      card.style.bottom = downward ? '' : innerHeight - b.top + 8 + 'px';
    }
    placeSheet();
  }

  function frame(now) {
    raf = requestAnimationFrame(frame);
    const { rect, sx, sy } = view();
    const dpr = devicePixelRatio || 1;

    // The interface is only moved when the game, the window or Playpin's state changed.
    const where = [rect.left, rect.top, rect.width, rect.height, innerWidth, innerHeight, changes].join();
    if (where !== placed) { place(rect); placed = where; }

    // The pins are only redrawn when the camera, the game's size or place, the pins or the
    // screen's pixel density changed, or while a pin is dropping or blinking.
    const cam = camera();
    const here = scene();
    const animating = now < blink.until || now - drop.at < 400;
    const hidden = !reviewing && opts.showPins === 'reviewing';
    const key = hidden ? 'hidden' + where : [where, cam.x, cam.y, cam.zoom, here, dpr, game.width, game.height, draft && draft.x, draft && draft.y].join();
    if (key === drawn && !animating) return;
    drawn = animating ? '' : key;

    const overlay = $('canvas');
    const w = Math.round(rect.width * dpr);
    const h = Math.round(rect.height * dpr);
    if (overlay.width !== w || overlay.height !== h) Object.assign(overlay, { width: w, height: h });
    Object.assign(overlay.style, { left: rect.left + 'px', top: rect.top + 'px', width: rect.width + 'px', height: rect.height + 'px' });
    ctx.clearRect(0, 0, w, h);
    if (hidden) return;

    // Positions are worked out in device pixels, so the sprites are stamped 1:1.
    const cell = Math.max(1, Math.round(PIXEL * dpr));
    const kx = cam.zoom * sx * dpr;
    const ky = cam.zoom * sy * dpr;
    const draw = (pin) => {
      if ((pin.scene || '') !== here) return;
      const x = Math.round((pin.x - cam.x) * kx);
      const y = Math.round((pin.y - cam.y) * ky);
      if (x < -cell * 8 || y < 0 || x > w + cell || y > h + cell * 12) return;
      // Two blinks a second, under the three-flash limit for safe flashing, and none with reduced motion.
      if (pin.nr === blink.nr && now < blink.until && !calm.matches && Math.floor(now / 250) % 2) return;
      const age = pin === drop.pin && !calm.matches ? now - drop.at : 1e9;
      const lift = age < 400 ? Math.round(Math.sin(age / 400 * Math.PI) * 6 * dpr) : 0;
      const img = sprite(pin.color || opts.color, cell);
      ctx.drawImage(img, x - cell, y - img.height - lift);
    };
    pins.forEach(draw);
    if (draft) draw(draft);
  }

  window.Playpin = { init, version: '1.0.0' };
})();
