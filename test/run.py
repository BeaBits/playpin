import gzip, json, os, pathlib, re, shutil, subprocess, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'test' / 'page.html').as_uri()
fails = []
# The browser engine to test in: chromium (default), firefox or webkit. Checks that need
# Chromium's DevTools protocol (raw touch points, CPU throttling) run only in Chromium.
ENGINE = os.environ.get('PLAYPIN_BROWSER', 'chromium')
CHROMIUM = ENGINE == 'chromium'
print('engine: %s' % ENGINE)
def launch(p):
    b = getattr(p, ENGINE).launch()
    if ENGINE == 'firefox':  # Firefox has no mobile emulation, only touch and screen size
        plain = lambda kw: {k: v for k, v in kw.items() if k != 'is_mobile'}
        new_context, new_page = b.new_context, b.new_page
        b.new_context = lambda **kw: new_context(**plain(kw))
        b.new_page = lambda **kw: new_page(**plain(kw))
    return b
# WebKit on Linux turns a simulated tap into touch events but not pointer events, which real
# iPhones do send. There, a tap on the game is stood in for by a mouse click. Touch itself is
# covered in Chromium and by hand on real phones.
def tap_at(page, x, y):
    if ENGINE == 'webkit': page.mouse.click(x, y)
    else: page.touchscreen.tap(x, y)
# In WebKit's iPhone emulation, a tap on a fixed element can hit the page behind it, so
# buttons are pressed with a click there.
def press(loc):
    if ENGINE == 'webkit': loc.click()
    else: loc.tap()
def check(name, ok):
    print(('ok   ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name)

# Words that must not appear in the published files can be listed in .leftovers, one per line.
# The file stays out of the repository, so the check runs only where it exists.
leftovers = ROOT / '.leftovers'
if leftovers.exists():
    words = [w.strip() for w in leftovers.read_text().splitlines() if w.strip()]
    for name in ['playpin.js', 'demo/index.html', 'README.md', 'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md', 'test/page.html', 'test/run.py', 'media/record.py']:
        src = (ROOT / name).read_text()
        check('no listed leftovers in %s' % name, not any(re.search(re.escape(w), src, re.I) for w in words))
else:
    print('skip leftover scan: no .leftovers file')

# The release files agree: one version everywhere, and playpin.min.js is the minified playpin.js.
version = json.loads((ROOT / 'package.json').read_text())['version']
minified = (ROOT / 'playpin.min.js').read_bytes()
source = (ROOT / 'playpin.js').read_text()
check('release: playpin.js says version %s' % version, "version: '%s'" % version in source and source.startswith('/*! Playpin %s ' % version))
check('release: playpin.min.js has the license line with the version', minified.startswith(('/*! Playpin %s ' % version).encode()) and b'MIT License' in minified[:200])
check('release: CHANGELOG has the version', ('## %s' % version) in (ROOT / 'CHANGELOG.md').read_text())

# Size budget for the minified file that ships: 21 KB, and 9 KB gzipped.
packed = len(gzip.compress(minified, 9))
print('     playpin.min.js %d bytes, gzipped %d bytes' % (len(minified), packed))
check('size: minified file is under 21 KB', len(minified) < 21 * 1024)
check('size: gzipped file is under 9 KB', packed < 9 * 1024)
esbuild = os.environ.get('ESBUILD') or shutil.which('esbuild')
if esbuild:
    fresh = subprocess.run([esbuild, str(ROOT / 'playpin.js'), '--minify', '--legal-comments=inline'], capture_output=True, check=True).stdout
    check('release: playpin.min.js is up to date with playpin.js', fresh.strip() == minified.strip())
else:
    print('skip freshness check of playpin.min.js: esbuild not found (install it, or set ESBUILD to its path)')

with sync_playwright() as p:
    for name, kw in [('desktop', dict(viewport={'width': 1024, 'height': 800})),
                     ('mobile', dict(**p.devices['iPhone 13']))]:
        browser = launch(p)
        ctx = browser.new_context(**kw)
        requests = []
        if name == 'mobile':  # headless Chromium has no share menu, so stand in for it
            ctx.add_init_script("navigator.canShare = () => true; navigator.share = (d) => { window.shared = d.files[0]; return Promise.resolve(); };")
        page = ctx.new_page()
        page.on('request', lambda r: requests.append(r.url) if not r.url.startswith('file:') else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(PAGE)
        page.wait_for_timeout(200)
        s = lambda sel: page.locator('[data-playpin]').locator(sel)

        s('.switch').click()
        box = page.locator('#game').bounding_box()
        # click 40% / 50% into the canvas: game px (128,120) -> world (100+64, 50+60)
        tap = (lambda x, y: tap_at(page, x, y)) if name == 'mobile' else page.mouse.click
        tap(box['x'] + box['width'] * 0.4, box['y'] + box['height'] * 0.5)
        page.wait_for_timeout(100)
        check(name + ': note sheet opens', s('.sheet').is_visible())
        page.wait_for_timeout(50)
        focused = page.evaluate("document.querySelector('[data-playpin]').shadowRoot.activeElement?.tagName || ''")
        check(name + (': keyboard waits until the note is tapped' if name == 'mobile' else ': note field gets focus'), (focused == 'TEXTAREA') == (name == 'desktop'))
        # Drag before saving: 40 screen px is 10 world px (canvas scale 2, zoom 2).
        sx, sy = box['x'] + box['width'] * 0.4, box['y'] + box['height'] * 0.5
        if name == 'mobile' and not CHROMIUM:
            print('skip mobile drag: raw touch points need Chromium')
        elif name == 'mobile':
            cdp = ctx.new_cdp_session(page)
            for t, dx in [('touchStart', 0), ('touchMove', 20), ('touchMove', 40), ('touchEnd', 40)]:
                cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [] if t == 'touchEnd' else [{'x': sx + dx, 'y': sy}]})
        else:
            page.mouse.move(sx, sy); page.mouse.down(); page.mouse.move(sx + 20, sy); page.mouse.move(sx + 40, sy); page.mouse.up()
        if CHROMIUM or name != 'mobile': check(name + ': dragging moves the new pin', 'x 174 y 110' in s('label').inner_text())
        # Drag it back, so the checks below can use the original spot.
        if name == 'mobile' and not CHROMIUM: pass
        elif name == 'mobile':
            for t, dx in [('touchStart', 40), ('touchMove', 0), ('touchEnd', 0)]:
                cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [] if t == 'touchEnd' else [{'x': sx + dx, 'y': sy}]})
        else:
            page.mouse.move(sx + 40, sy); page.mouse.down(); page.mouse.move(sx, sy); page.mouse.up()
        check(name + ': sheet stays open while dragging', s('.sheet').is_visible())
        page.mouse.move(sx + 200, sy + 100)
        check(name + ': the pin stays put after letting go', 'x 164 y 110' in s('label').inner_text())
        s('textarea').fill('rock blocks the path')
        s('textarea').press('Enter')
        pins = page.evaluate('pp.pins')
        check(name + ': pin saved in world coordinates', len(pins) == 1 and pins[0]['x'] == 164 and pins[0]['y'] == 110 and pins[0]['scene'] == 'forest')
        check(name + ': game did not receive the click', page.evaluate('gameClicks') == 0)
        check(name + ': typing did not reach the game', page.evaluate('gameKeys') == 0)
        page.keyboard.press('ArrowUp')
        check(name + ': after saving, keys reach the game again', page.evaluate('gameKeys') > 0)
        page.evaluate('gameKeys = 0')
        s('.open').click()
        check(name + ': list shows the pin', '1. [forest · x 164 y 110]' in s('ol').inner_text())
        check(name + ': copy text format', page.evaluate('pp.text()').endswith('1. [forest · x 164 y 110 · magenta] rock blocks the path'))

        if name == 'desktop':
            with page.expect_download() as d: s('.export').click()
            f = d.value
            check('desktop: download file name', f.suggested_filename.startswith('playpin-test-') and f.suggested_filename.endswith('.txt'))
            check('desktop: download holds the list', open(f.path()).read() == page.evaluate('pp.text()'))
            check('desktop: the list uses local time', page.evaluate("pp.text().split('\\n')[0].endsWith(new Date().toLocaleString('sv-SE').slice(0, 16))"))
        else:
            check('mobile: phones get Share', s('.export').inner_text() == 'Share')
            s('.export').click(); page.wait_for_timeout(100)
            check('mobile: share sends the file', page.evaluate("window.shared ? window.shared.text() : ''") == page.evaluate('pp.text()'))
        s('.clear').click()
        check(name + ': clear empties the list', page.evaluate('pp.pins.length') == 0)
        s('.toast button').click()
        check(name + ': undo restores the pins', page.evaluate('pp.pins.length') == 1)

        page.reload(); page.wait_for_timeout(200)
        check(name + ': pins survive a reload', page.evaluate('pp.pins.length') == 1)

        page.evaluate('pp.setReviewing(true)')
        s('.open').click()
        s('.clear').click()
        page.reload(); page.wait_for_timeout(200)
        s('.switch').click()
        s('.undo').click()
        check(name + ': undo works after clear and reload', page.evaluate('pp.pins.length') == 1)
        s('.open').click()
        s('li button[aria-label^="Delete"]').click()
        check(name + ': delete removes the pin', page.evaluate('pp.pins.length') == 0)
        s('.undo').click()
        check(name + ': undo brings a deleted pin back', page.evaluate('pp.pins.length') == 1)
        tap(box['x'] + 30, box['y'] + 30)
        s('textarea').fill('wrong spot'); s('textarea').press('Enter')
        s('.undo').click()
        check(name + ': undo removes a misplaced pin', page.evaluate('pp.pins.length') == 1)

        tap(box['x'] + 10, box['y'] + 10)
        s('.cancel').click()
        check(name + ': cancel adds nothing', page.evaluate('pp.pins.length') == 1)

        page.evaluate("document.head.insertAdjacentHTML('beforeend', '<style>button{display:none!important}</style>')")
        check(name + ': page CSS does not reach Playpin', s('.switch').is_visible())

        s('.dot').click()
        s('.swatches button[aria-label="Turquoise"]').click()
        page.evaluate('pp.setReviewing(true)')
        tap(box['x'] + 60, box['y'] + 60)
        s('textarea').fill('second color'); s('textarea').press('Enter')
        page.evaluate('pp.setReviewing(false)')
        cols = [p['color'] for p in page.evaluate('pp.pins')]
        check(name + ': each pin keeps its own color', cols == ['#e23fc8', '#1fc8d6'])
        check(name + ': color is in the copied text', '· turquoise] second color' in page.evaluate('pp.text()'))
        check(name + ': color picker changes the color', s('.dot span').evaluate("e => getComputedStyle(e).backgroundColor") == 'rgb(31, 200, 214)')
        page.reload(); page.wait_for_timeout(200)
        check(name + ': chosen color is remembered', s('.dot span').evaluate("e => getComputedStyle(e).backgroundColor") == 'rgb(31, 200, 214)')

        page.evaluate('pp.setReviewing(true)')
        s('.open').click()
        check(name + ': list opens', s('ol').is_visible())
        s('.open').click()
        check(name + ': list closes', not s('ol').is_visible())
        before = s('.switch').bounding_box()
        s('.switch').click()
        after = s('.switch').bounding_box()
        check(name + ': switch off keeps the bar, the switch stays in place and turns off', s('.bar').is_visible() and before == after and s('.switch').get_attribute('aria-checked') == 'false')

        # A long session: 2000 pins load, draw and list without errors.
        page.evaluate("localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 2001, history: [], pins: Array.from({length: 2000}, (_, i) => ({nr: i + 1, scene: 'forest', x: 100 + i % 160, y: 50 + i % 120, color: '#e23fc8', text: 'note ' + (i + 1)}))}))")
        page.reload(); page.wait_for_timeout(300)
        page.evaluate('pp.setReviewing(true)')
        s('.open').click()
        check(name + ': 2000 pins load and list', s('li').count() == 2000 and s('.badge').inner_text() == '2000')
        if name == 'desktop':
            # Keyboard: the switch, the list and Escape.
            page.evaluate('pp.setReviewing(false)')
            active = lambda: page.evaluate("document.querySelector('[data-playpin]').shadowRoot.activeElement?.className || ''")
            s('.switch').focus(); page.keyboard.press('Enter')
            check('desktop: Enter on the switch starts reviewing, focus stays on the switch', s('.switch').get_attribute('aria-checked') == 'true' and 'switch' in active())
            for _ in range(4):
                if 'open' in active(): break
                page.keyboard.press('Tab')
            check('desktop: Tab reaches the list button', 'open' in active())
            page.keyboard.press('Enter'); page.keyboard.press('Tab')
            # Firefox makes a scrolling list a tab stop of its own, before its rows.
            if ENGINE == 'firefox' and active() == '': page.keyboard.press('Tab')
            check('desktop: list rows are reachable by keyboard', 'row' in active())
            page.keyboard.press('Escape')
            check('desktop: Escape closes the list and returns focus', not s('ol').is_visible() and 'open' in active())
            check('desktop: color button names the color', s('.dot').get_attribute('aria-label').startswith('Pin color: '))
            s('.switch').focus(); page.keyboard.press('Space')
            check('desktop: Space switches off, keyboard focus stays on the switch', s('.switch').get_attribute('aria-checked') == 'false' and 'switch' in active())
        check(name + ': no network requests', requests == [])
        check(name + ': no JS errors', errors == [])
        browser.close()

    # Notes and undo while a note is open, toasts, editing, input reaching the game, showPins,
    # destroy(), redrawing, contrast and button sizes.
    def fresh(extra_ctx=None, init_script=None, viewport=(1024, 800)):
        browser = launch(p)
        ctx = browser.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, **(extra_ctx or {}))
        if init_script: ctx.add_init_script(init_script)
        page = ctx.new_page()
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(PAGE); page.wait_for_timeout(200)
        page.evaluate('pp.setReviewing(true)')
        return browser, page, errs, lambda sel: page.locator('[data-playpin]').locator(sel), page.locator('#game').bounding_box()
    def add(page, s, box, x, y, note='n'):
        page.mouse.click(box['x'] + x, box['y'] + y); s('textarea').fill(note); s('textarea').press('Enter')
    # Bounding box of drawn pixels on Playpin's overlay, or None.
    INK = """() => { const c = document.querySelector('[data-playpin]').shadowRoot.querySelector('canvas');
        const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let x0 = 1e9, x1 = -1;
        for (let i = 3; i < d.length; i += 4) if (d[i]) { const x = (i >> 2) % c.width; x0 = Math.min(x0, x); x1 = Math.max(x1, x); }
        return x1 < 0 ? null : [x0, x1]; }"""

    browser, page, errs, s, box = fresh()
    page.mouse.click(box['x'] + 100, box['y'] + 100)
    check('undo and clear are off while a note is open', s('.undo').is_disabled() and s('.clear').is_disabled())
    page.keyboard.press('Escape')
    add(page, s, box, 100, 100)
    page.mouse.click(box['x'] + 200, box['y'] + 100)
    page.keyboard.press('Control+z')
    check('Ctrl+Z does nothing while a note is open', page.evaluate('pp.pins.length') == 1)
    page.keyboard.press('Escape')
    s('.open').click(); s('.clear').click()
    add(page, s, box, 120, 100)
    check('numbering restarts after Clear all', [x['nr'] for x in page.evaluate('pp.pins')] == [1])

    page.evaluate('pp.setReviewing(true)')
    s('.open').click() if not s('ol').is_visible() else None
    add(page, s, box, 140, 100, 'two')
    s('li button[aria-label="Delete pin 2"]').click()
    check('deleting shows a toast with Undo', s('.toast button').is_visible())
    add(page, s, box, 160, 100, 'three')
    check('a new step hides the old toast', not s('.toast').is_visible())

    s('.row').first.click()
    check('edit: tapping a row opens its note', s('.sheet').is_visible() and s('textarea').input_value() == 'three' and 'Edit pin' in s('label').inner_text())
    s('textarea').fill('a much longer note about the broken fence')
    s('textarea').press('Enter')
    check('edit: the note is updated', page.evaluate('pp.pins.find(p => p.nr === 3).text') == 'a much longer note about the broken fence')
    s('.undo').click()
    check('edit: undo brings the old note back', page.evaluate('pp.pins.find(p => p.nr === 3).text') == 'three')
    page.reload(); page.wait_for_timeout(200)
    check('edit: pins and numbering survive a reload', [x['nr'] for x in page.evaluate('pp.pins')] == [1, 3])

    page.evaluate('pp.setReviewing(true)')
    page.evaluate("window.moves = 0; document.getElementById('game').addEventListener('pointermove', () => moves++)")
    page.mouse.move(box['x'] + 50, box['y'] + 50); page.mouse.move(box['x'] + 90, box['y'] + 60)
    check('the game gets no pointer moves while reviewing', page.evaluate('moves') == 0)
    page.mouse.click(box['x'] + 200, box['y'] + 150, button='right')
    check('right-click does not place a pin', not s('.sheet').is_visible())

    page.evaluate('pp.setReviewing(false)')
    shown = page.evaluate(INK)
    page.evaluate("pp.destroy()")
    check('destroy() removes Playpin', page.evaluate("document.querySelector('[data-playpin]')") is None)
    page.evaluate("window.gameClicks = 0")
    page.mouse.click(box['x'] + 30, box['y'] + 30)
    check('destroy() gives the game its clicks back', page.evaluate('gameClicks') == 1)
    page.evaluate("window.pp = Playpin.init({ canvas: c, id: 'test', getCamera: () => window.camera, getScene: () => 'forest', showPins: 'reviewing' })")
    page.wait_for_timeout(100)
    check('init() works again after destroy(), with the saved pins', page.evaluate('pp.pins.length') == 2)
    check('showPins: pins show while playing by default', shown is not None)
    check('showPins "reviewing": pins hide while playing', page.evaluate(INK) is None)
    page.evaluate('pp.setReviewing(true)'); page.wait_for_timeout(50)
    check('showPins "reviewing": pins show while reviewing', page.evaluate(INK) is not None)
    before = page.evaluate(INK)
    page.evaluate("c.width = 640; c.height = 480"); page.wait_for_timeout(50)
    check('pins are redrawn when the game resolution changes', page.evaluate(INK) != before)
    check('contrast: Save uses the deeper magenta', s('.primary').evaluate('e => getComputedStyle(e).backgroundColor') == 'rgb(196, 42, 169)')
    small = [b.evaluate('e => Math.min(e.offsetWidth, e.offsetHeight)') for b in s('.bar button').all()]
    check('bar buttons are at least 44 px', min(small) >= 44)
    check('review 01: no JS errors', errs == [])
    browser.close()

    # Two tabs with the same game share one list instead of overwriting each other.
    browser = launch(p); ctx = browser.new_context(viewport={'width': 1024, 'height': 800})
    tabs = [ctx.new_page(), ctx.new_page()]
    for t in tabs: t.goto(PAGE); t.wait_for_timeout(200); t.evaluate('pp.setReviewing(true)')
    for i, t in enumerate(tabs):
        ts = lambda sel, t=t: t.locator('[data-playpin]').locator(sel); tb = t.locator('#game').bounding_box()
        add(t, ts, tb, 100 + i * 50, 100, 'tab %d' % (i + 1)); t.wait_for_timeout(100)
    texts = [x['text'] for x in tabs[0].evaluate('pp.pins')]
    check('Two tabs: both pins are kept, with their own numbers', texts == ['tab 1', 'tab 2'] and [x['nr'] for x in tabs[1].evaluate('pp.pins')] == [1, 2])
    t0s = lambda sel: tabs[0].locator('[data-playpin]').locator(sel)
    t0s('.open').click(); t0s('.row').last.click()
    t1s = lambda sel: tabs[1].locator('[data-playpin]').locator(sel)
    add(tabs[1], t1s, tabs[1].locator('#game').bounding_box(), 200, 150, 'tab 2 again'); tabs[0].wait_for_timeout(100)
    t0s('textarea').fill('tab 1, edited'); t0s('textarea').press('Enter'); tabs[1].wait_for_timeout(100)
    check('Two tabs: an edit made while the other tab saved is kept', [x['text'] for x in tabs[1].evaluate('pp.pins')] == ['tab 1, edited', 'tab 2', 'tab 2 again'])
    browser.close()

    # Line breaks, the game's own text fields, bad colors in storage.
    bad = "localStorage.setItem('playpin-color', 'url(x)'); localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 2, history: [], pins: [{nr: 1, x: 1, y: 2, text: 'ok', color: 5}]}))"
    browser, page, errs, s, box = fresh(init_script=bad)
    check('a bad saved color is not used', s('.dot').get_attribute('aria-label') == 'Pin color: magenta')
    check('a pin with a bad color gets the default', page.evaluate('pp.pins[0].color') == '#e23fc8' and errs == [])
    page.mouse.click(box['x'] + 100, box['y'] + 100)
    s('textarea').fill('first line'); s('textarea').press('Shift+Enter'); s('textarea').type('second line'); s('textarea').press('Enter')
    check('a note with line breaks stays on one line in the text', page.evaluate('pp.text()').split('\n')[-1].endswith('first line / second line'))
    page.evaluate("document.body.insertAdjacentHTML('beforeend', '<input id=chat>')")
    page.focus('#chat'); page.keyboard.press('Control+z')
    check("Ctrl+Z in the game's own text field leaves the pins alone", page.evaluate('pp.pins.length') == 2)
    browser.close()

    # The note never covers its pin, destroy() right after opening a note,
    # a getCamera that throws, and the switch's tooltip.
    browser = launch(p); page = browser.new_page(viewport={'width': 640, 'height': 480})
    errors, warnings = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: warnings.append(m.text) if m.type == 'warning' else None)
    page.goto(PAGE); page.wait_for_timeout(200)
    page.evaluate("document.body.style.margin = 0; c.style.cssText = 'width: 640px; height: 480px; margin: 0'")
    s = lambda sel: page.locator('[data-playpin]').locator(sel)
    check('the switch says what it does', s('.switch').get_attribute('title') == 'Review mode (F2)')
    page.evaluate('pp.setReviewing(true)')
    for y in (395, 60):
        page.mouse.click(320, y); page.wait_for_timeout(50)
        b = s('.sheet').bounding_box()
        check('a pin at y %d is not covered by the note' % y, not (b['y'] <= y <= b['y'] + b['height']))
        page.keyboard.press('Escape')
    page.mouse.click(320, 300); page.evaluate('pp.destroy()'); page.wait_for_timeout(100)
    check('destroy() right after opening a note gives no error', errors == [])
    page.evaluate("window.pp = Playpin.init({ canvas: c, id: 'cam', getCamera: () => { throw new Error('not ready') } })"); page.wait_for_timeout(300)
    check('a getCamera that throws is reported once', errors == [] and sum('getCamera threw' in w for w in warnings) == 1)
    browser.close()

    # Storage that refuses to save, broken data, and data from another format.
    browser, page, errs, s, box = fresh(init_script="Storage.prototype.setItem = () => { throw new Error('full') }")
    add(page, s, box, 100, 100)
    check('a failed save is shown', 'not being saved' in s('.toast').inner_text())
    check('pins stay in memory and can be exported', page.evaluate('pp.pins.length') == 1 and 'n' in page.evaluate('pp.text()'))
    browser.close()
    bad = "localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 2, history: [{type: 'clear'}, {type: 'nope'}], pins: [{nr: 5, x: 1, y: 2, text: 'ok'}, {nr: 'x'}, null, {nr: 6, x: 'a', y: 1}]}))"
    browser, page, errs, s, box = fresh(init_script=bad)
    check('broken pins are left out when loading', [x['nr'] for x in page.evaluate('pp.pins')] == [5])
    add(page, s, box, 100, 100)
    check('numbering continues after the highest pin', [x['nr'] for x in page.evaluate('pp.pins')] == [5, 6])
    check('broken undo steps are left out', s('.undo').is_enabled() and errs == [])
    browser.close()
    other = "if (!sessionStorage.done) { sessionStorage.done = 1; localStorage.setItem('playpin:test', JSON.stringify({format: 2, pins: [1]})) }"
    browser, page, errs, s, box = fresh(init_script=other)
    add(page, s, box, 100, 100)
    check('data from another format is not overwritten', page.evaluate("JSON.parse(localStorage.getItem('playpin:test')).format") == 2 and 'not being saved' in s('.toast').inner_text())
    browser.close()

    # A second finger does not move a pin that the first finger is dragging.
    if not CHROMIUM: print('skip second finger: raw touch points need Chromium')
    else:
      browser = launch(p); ctx = browser.new_context(**p.devices['iPhone 13']); page = ctx.new_page()
      page.goto(PAGE); page.wait_for_timeout(200); page.evaluate('pp.setReviewing(true)')
      s = lambda sel: page.locator('[data-playpin]').locator(sel); box = page.locator('#game').bounding_box()
      cdp = ctx.new_cdp_session(page); x0, y0 = box['x'] + 100, box['y'] + 100
      touches = lambda t, pts: cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': [{'x': x, 'y': y, 'id': i} for i, x, y in pts]})
      touches('touchStart', [(1, x0, y0)]); first = s('label').inner_text()
      touches('touchStart', [(1, x0, y0), (2, x0 + 60, y0)]); touches('touchMove', [(1, x0, y0), (2, x0 + 120, y0 + 40)])
      touches('touchEnd', [])
      check('a second finger does not move the pin', s('label').inner_text() == first)
      browser.close()

    # Narrow phones and landscape keep every control on screen.
    for w, h in [(320, 568), (844, 390), (1024, 500)]:
        browser = launch(p); page = browser.new_page(viewport={'width': w, 'height': h}, has_touch=True)
        page.goto(PAGE); page.wait_for_timeout(200)
        page.evaluate("document.getElementById('game').style.cssText = 'width: 100%; height: auto'")
        page.evaluate('pp.setReviewing(true)'); page.wait_for_timeout(50)
        s = lambda sel: page.locator('[data-playpin]').locator(sel)
        s('.open').click(); page.wait_for_timeout(50)
        inside = lambda sel: s(sel).evaluate('e => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight }')
        check('%dx%d bar and list stay on screen' % (w, h), inside('.bar') and inside('.list'))
        s('.dot').click(); page.wait_for_timeout(50)
        check('%dx%d color card stays on screen' % (w, h), inside('.swatches'))
        browser.close()

    # With reduced motion, nothing animates.
    browser = launch(p); page = browser.new_page(reduced_motion='reduce')
    page.goto(PAGE); page.wait_for_timeout(200)
    check('reduced motion turns off transitions', page.locator('[data-playpin]').locator('.track').evaluate('e => getComputedStyle(e).transitionDuration') == '0s')
    browser.close()

    # 2000 pins on screen with the camera moving every frame, measured.
    many = "localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 2001, history: [], pins: Array.from({length: 2000}, (_, i) => ({nr: i + 1, scene: 'forest', x: 100 + (i * 37) % 160, y: 50 + (i * 53) % 120, color: '#1fc8d6', text: 'n'}))}))"
    for name, cpu in [('desktop', 1), ('phone, CPU 4x slower', 4)] if CHROMIUM else [('desktop', 1)]:
        browser = launch(p); ctx = browser.new_context(); ctx.add_init_script(many); page = ctx.new_page()
        if cpu > 1: ctx.new_cdp_session(page).send('Emulation.setCPUThrottlingRate', {'rate': cpu})
        page.goto(PAGE); page.wait_for_timeout(300)
        fps = page.evaluate("new Promise(r => { let n = 0; const t0 = performance.now(); (function f() { n++; camera.x += 0.5; if (performance.now() - t0 < 2000) requestAnimationFrame(f); else r(n / 2); })(); })")
        print('     %s: %.0f frames per second with 2000 pins and a moving camera' % (name, fps))
        if CHROMIUM:
            check('%s keeps at least %d fps' % (name, 50 if cpu == 1 else 10), fps >= (50 if cpu == 1 else 10))
        else:
            # Headless Firefox and WebKit on a runner draw in software, and WebKit's rate with
            # 2000 pins varied from 26 to 48 fps between runs. Chromium's check above is the
            # performance gate; here the rate is reported next to the same page without Playpin,
            # and must stay above the floor used for a slowed-down phone in Chromium.
            page.evaluate('pp.destroy()'); page.wait_for_timeout(300)
            base = page.evaluate("new Promise(r => { let n = 0; const t0 = performance.now(); (function f() { n++; camera.x += 0.5; if (performance.now() - t0 < 2000) requestAnimationFrame(f); else r(n / 2); })(); })")
            print('     %s: %.0f frames per second without Playpin' % (name, base))
            check('%s keeps at least 10 fps' % name, fps >= 10)
        browser.close()

    # The demo: loads without errors or network requests, and a pin lands at the world spot under the pointer.
    browser = launch(p); page = browser.new_page(viewport={'width': 760, 'height': 1000})
    requests, errors = [], []
    page.on('request', lambda r: requests.append(r.url) if not r.url.startswith('file:') else None)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto((ROOT / 'demo' / 'index.html').as_uri()); page.wait_for_timeout(300)
    page.keyboard.down('ArrowRight'); page.wait_for_timeout(1200); page.keyboard.up('ArrowRight')
    cam = page.evaluate('camera'); s = lambda sel: page.locator('[data-playpin]').locator(sel)
    s('.switch').click(); box = page.locator('#game').bounding_box()
    page.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    s('textarea').fill('floating rock'); s('textarea').press('Enter')
    stored = page.evaluate("JSON.parse(localStorage.getItem('playpin:playpin-demo')).pins[0]")
    check('demo: the camera follows the player', cam['x'] > 0)
    check('demo: a pin lands at the world spot under the pointer', abs(stored['x'] - (cam['x'] + 160)) <= 1 and abs(stored['y'] - (cam['y'] + 120)) <= 1 and stored['scene'] == 'meadow')
    check('demo: no errors or network requests', errors == [] and requests == [])
    browser.close()

    # The minified file works on its own: a pin can be placed and listed.
    browser = launch(p); page = browser.new_page(viewport={'width': 800, 'height': 700})
    errors = []; page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content('<canvas id="c" width="320" height="240" style="width:640px;height:480px;display:block"></canvas>')
    page.add_script_tag(content=minified.decode())
    page.evaluate("window.pp = Playpin.init({ canvas: c, id: 'min' }); pp.setReviewing(true)")
    page.mouse.click(100, 100); page.locator('[data-playpin]').locator('textarea').fill('minified'); page.keyboard.press('Enter')
    check('release: playpin.min.js works on its own', page.evaluate('Playpin.version') == version and page.evaluate('pp.pins[0].text') == 'minified' and errors == [])
    browser.close()

    # A strict page: no inline styles, and Trusted Types for HTML.
    CSP = "default-src 'none'; script-src 'self'; style-src 'self'; require-trusted-types-for 'script'; trusted-types playpin"
    browser = launch(p)
    page = browser.new_page()
    def serve(route):
        name = route.request.url.split('/')[-1]
        body = (ROOT / 'playpin.js').read_text() if name == 'playpin.js' else (ROOT / 'test' / 'page.html').read_text().replace('../playpin.js', 'playpin.js')
        if name == 'page.html':  # move the inline test scripts into a file, as such a site would
            body = re.sub(r'<style>.*?</style>', '', body, flags=re.S)
            body = re.sub(r'<script>(.*?)</script>', lambda m: '<script src="inline%d.js"></script>' % serve.n.__next__(), body, flags=re.S)
        if name.startswith('inline'):
            body = re.findall(r'<script>(.*?)</script>', (ROOT / 'test' / 'page.html').read_text(), re.S)[int(name[6])]
        route.fulfill(body=body, headers={'content-type': 'text/javascript' if name.endswith('.js') else 'text/html', 'content-security-policy': CSP})
    serve.n = iter(range(9))
    page.route('http://strict.test/**', serve)
    violations = []
    page.on('console', lambda m: violations.append(m.text) if 'Content Security Policy' in m.text or 'Trusted' in m.text else None)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto('http://strict.test/page.html'); page.wait_for_timeout(300)
    s = lambda sel: page.locator('[data-playpin]').locator(sel)
    s('.switch').click()
    check('strict CSP: Playpin is styled', s('.bar').evaluate('e => getComputedStyle(e).borderRadius') == '999px')
    box = page.locator('#game').bounding_box()
    page.mouse.click(box['x'] + 100, box['y'] + 100)
    s('textarea').fill('strict'); s('textarea').press('Enter')
    s('.open').click()
    check('strict CSP: pins work', page.evaluate('pp.pins.length') == 1 and s('li').count() == 1)
    check('strict CSP: no violations or errors', violations == [] and errors == [])
    if violations or errors: print(violations[:5], errors[:5])
    browser.close()

def start(p, init=None, vp=(1024, 800), ctx=None):
    b = launch(p); c = ctx or b.new_context(viewport={'width': vp[0], 'height': vp[1]})
    if init: c.add_init_script(init)
    page = c.new_page(); errs = []; warns = []
    page.on('pageerror', lambda e: errs.append(str(e))); page.on('console', lambda m: warns.append(m.text) if m.type == 'warning' else None)
    page.goto(PAGE); page.wait_for_timeout(200)
    return b, page, errs, warns, (lambda s: page.locator('[data-playpin]').locator(s)), page.locator('#game').bounding_box()
def add(page, s, box, x, y, t):
    page.mouse.click(box['x'] + x, box['y'] + y); s('textarea').fill(t); s('textarea').press('Enter')

# Edge cases: tabs, broken undo history, storage warnings, game hooks that throw, async work
# after destroy(), a failed init, the note's place, and reduced motion.
with sync_playwright() as p:
    # Edit a pin that another tab deletes meanwhile.
    b = launch(p); ctx = b.new_context(viewport={'width': 1024, 'height': 800})
    tabs = [ctx.new_page(), ctx.new_page()]
    for t in tabs: t.goto(PAGE); t.wait_for_timeout(200); t.evaluate('pp.setReviewing(true)')
    S = [lambda q, t=t: t.locator('[data-playpin]').locator(q) for t in tabs]
    add(tabs[0], S[0], tabs[0].locator('#game').bounding_box(), 100, 100, 'one'); tabs[1].wait_for_timeout(150)
    S[0]('.open').click(); S[0]('.row').first.click()
    S[1]('.open').click(); S[1]('.del').first.click(); tabs[0].wait_for_timeout(150)
    S[0]('textarea').fill('edited'); S[0]('textarea').press('Enter'); tabs[0].wait_for_timeout(100)
    msg = S[0]('.toast').inner_text() if S[0]('.toast').is_visible() else ''
    check('the user is told when the pin was deleted in another tab', 'deleted' in msg.lower())
    b.close()

    # Invalid pins inside saved undo steps.
    bad = "localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 3, pins: [{nr: 1, x: 1, y: 1, text: 'a'}], history: [{type: 'clear', pins: [null, {nr: 'x'}, {nr: 2, x: 5, y: 5, text: 'ok', color: 7}], next: 3}, {type: 'edit', nr: 1, text: {}}, {type: 'delete', index: 0, pin: {nr: 4, x: 1, y: 1, color: 'red'}}]}))"
    b, page, errs, warns, s, box = start(p, bad); page.evaluate('pp.setReviewing(true)')
    for _ in range(3): s('.undo').click(); page.wait_for_timeout(50)
    page.wait_for_timeout(200)
    pins = page.evaluate('pp.pins')
    try: text = page.evaluate('pp.text()')
    except Exception as e: text = '[object Object]'; errs.append('text(): ' + str(e).splitlines()[0])
    check('bad pins in undo history are not restored and break nothing', errs == [] and all(x and isinstance(x.get('nr'), int) for x in pins) and '[object Object]' not in text)
    b.close()

    # The storage warning must stay visible, not be replaced at once by another message.
    b, page, errs, warns, s, box = start(p, "localStorage.setItem('playpin:test', JSON.stringify({format: 1, next: 2, history: [], pins: [{nr: 1, x: 1, y: 1, text: 'a'}]})); Storage.prototype.setItem = () => { throw new Error('full') }")
    page.evaluate('pp.setReviewing(true)'); s('.open').click(); s('.del').first.click(); page.wait_for_timeout(100)
    seen = s('.toast').inner_text() if s('.toast').is_visible() else ''
    page.wait_for_timeout(6500); later = s('.toast').inner_text() if s('.toast').is_visible() else ''
    check('the storage warning is shown even when another message comes at the same time', 'not being saved' in seen or 'not being saved' in later)
    b.close()

    # A getScene that throws.
    b, page, errs, warns, s, box = start(p)
    page.evaluate("pp.destroy(); window.pp = Playpin.init({ canvas: c, id: 'sc', getScene: () => { throw new Error('no scene') } }); pp.setReviewing(true)"); page.wait_for_timeout(300)
    page.mouse.click(box['x'] + 100, box['y'] + 100); opened = s('.sheet').is_visible()
    check('a getScene that throws is reported once and pins can still be placed', len(errs) == 0 and opened and sum('getScene' in w for w in warns) == 1)
    b.close()

    # Two tabs that save right after each other.
    b = launch(p); ctx = b.new_context(viewport={'width': 1024, 'height': 800})
    tabs = [ctx.new_page(), ctx.new_page()]
    for t in tabs: t.goto(PAGE); t.wait_for_timeout(200); t.evaluate('pp.setReviewing(true)')
    for i, t in enumerate(tabs):
        bx = t.locator('#game').bounding_box(); t.mouse.click(bx['x'] + 100 + 50 * i, bx['y'] + 100); t.locator('[data-playpin]').locator('textarea').fill('tab %d' % (i + 1))
    # Both notes are open at once, and saved 100 ms apart.
    for t in tabs: t.evaluate("document.querySelector('[data-playpin]').shadowRoot.querySelector('.sheet').requestSubmit()"); t.wait_for_timeout(100)
    tabs[0].wait_for_timeout(200)
    stored = json.loads(tabs[0].evaluate("localStorage.getItem('playpin:test')"))['pins']
    check('two tabs saving right after each other keep both pins', len(stored) == 2)
    b.close()
    # Async copy and share that finish after destroy().
    b, page, errs, warns, s, box = start(p, "navigator.clipboard.writeText = () => new Promise(r => setTimeout(r, 100));")
    page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); page.evaluate('pp.setReviewing(true)'); s('.open').click()
    page.evaluate("document.querySelector('[data-playpin]').shadowRoot.querySelector('.copy').click(); pp.destroy()"); page.wait_for_timeout(300)
    check('copy that finishes after destroy() gives no error', errs == [])
    b.close()
    b = launch(p); ctx = b.new_context(viewport={'width': 1024, 'height': 800}, has_touch=True, is_mobile=True)
    ctx.add_init_script("navigator.canShare = () => true; navigator.share = () => new Promise((_, no) => setTimeout(() => no(new Error('failed')), 100));")
    b, page, errs, warns, s, box = start(p, ctx=ctx)
    page.evaluate('pp.setReviewing(true)'); tap_at(page, box['x'] + 100, box['y'] + 100); s('textarea').fill('x'); s('.primary').click(); s('.open').click()
    page.evaluate("document.querySelector('[data-playpin]').shadowRoot.querySelector('.export').click(); pp.destroy()"); page.wait_for_timeout(300)
    check('share that fails after destroy() gives no error', errs == [])
    b.close()

    # A failed init followed by a new init().
    b, page, errs, warns, s, box = start(p)
    r = page.evaluate("""() => { pp.destroy(); const real = ShadowRoot.prototype; let first = '';
      const orig = Element.prototype.attachShadow; Element.prototype.attachShadow = function () { throw new Error('blocked') };
      try { Playpin.init({ canvas: c, id: 'f' }) } catch (e) { first = e.message }
      Element.prototype.attachShadow = orig;
      try { window.pp = Playpin.init({ canvas: c, id: 'f' }); return [first, 'ok'] } catch (e) { return [first, e.message] } }""")
    check('a new init() works after a failed one', r[1] == 'ok')
    b.close()

    # The note's place after a drag, a rotation and a phone keyboard.
    b = launch(p); ctx = b.new_context(viewport={'width': 640, 'height': 480}); page = ctx.new_page(); page.goto(PAGE); page.wait_for_timeout(200)
    page.evaluate("document.body.style.margin = 0; c.style.cssText = 'width: 640px; height: 480px; margin: 0'; pp.setReviewing(true)")
    s = lambda q: page.locator('[data-playpin]').locator(q)
    covered = lambda y: (lambda r: r['y'] - 30 <= y <= r['y'] + r['height'] + 30)(s('.sheet').bounding_box())
    page.mouse.move(320, 120); page.mouse.down(); page.mouse.move(320, 300, steps=5); page.mouse.move(320, 400, steps=5); page.mouse.up()
    pin_y = 120 + (400 - 120)
    check('a pin dragged under the note is not covered', not covered(pin_y))
    page.keyboard.press('Escape')
    page.mouse.click(320, 250); before = s('.sheet').bounding_box()
    page.set_viewport_size({'width': 640, 'height': 330}); page.wait_for_timeout(100)
    check('after the window gets shorter (rotation or keyboard), the pin is not covered', not covered(250))
    b.close()

    # Reduced motion and blinking pins.
    b = launch(p); page = b.new_page(viewport={'width': 1024, 'height': 800}, reduced_motion='reduce'); page.goto(PAGE); page.wait_for_timeout(200)
    s = lambda q: page.locator('[data-playpin]').locator(q); box = page.locator('#game').bounding_box()
    page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); page.evaluate('pp.setReviewing(true)'); s('.open').click(); s('.row').first.click()
    ink = "(() => { const c = document.querySelector('[data-playpin]').shadowRoot.querySelector('canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) n += d[i] > 0; return n; })()"
    samples = []
    for _ in range(12): samples.append(page.evaluate(ink)); page.wait_for_timeout(110)
    check('with reduced motion the pin does not blink', min(samples) > 0)
    b.close()

    # The switch on phones and in landscape: the label shows at every width, the bar stays on
    # screen and in place, pink when on and grey when off, and the game gets its input back
    # at once when review mode is switched off.
    demo = (ROOT / 'demo' / 'index.html').as_uri()
    track = "e => getComputedStyle(e.querySelector('.track')).backgroundColor"
    for w, h in [(320, 568), (360, 740), (375, 667), (390, 844), (412, 915), (568, 320), (667, 375), (844, 390), (915, 412)]:
        b = launch(p); ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=3, is_mobile=True, has_touch=True)
        page = ctx.new_page(); errors = []; page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(demo); page.locator('#game').scroll_into_view_if_needed(); page.wait_for_timeout(300)
        s = lambda q: page.locator('[data-playpin]').locator(q); size = '%dx%d' % (w, h)
        name = s('.switch .name').bounding_box(); sw = s('.switch').bounding_box()
        check(size + ': "Review mode" is shown in full', s('.switch .name').is_visible() and s('.switch .name').evaluate('e => e.scrollWidth <= e.clientWidth') and name['height'] > 10 and s('.switch').inner_text().strip() == 'Review mode')
        check(size + ': the switch and the buttons keep 44 px', sw['height'] >= 44 and all(s(q).bounding_box()['width'] >= 44 and s(q).bounding_box()['height'] >= 44 for q in ['.dot', '.undo', '.open']))
        boxes = [sw] + [s(q).bounding_box() for q in ['.dot', '.undo', '.open']]
        check(size + ': the controls do not overlap', all(boxes[i]['x'] + boxes[i]['width'] <= boxes[i + 1]['x'] for i in range(3)))
        off = s('.switch').bounding_box(); bar = s('.bar').bounding_box()
        check(size + ': the bar is visible and fits on screen', s('.bar').is_visible() and bar['x'] >= 0 and bar['x'] + bar['width'] <= w and bar['y'] >= 0 and bar['y'] + bar['height'] <= h)
        check(size + ': grey when off', s('.switch').evaluate(track) == 'rgb(98, 98, 110)')
        s('.switch').tap(); page.wait_for_timeout(250)
        on = s('.switch').bounding_box()
        check(size + ': pink when on, same place and size', s('.switch').evaluate(track) == 'rgb(226, 63, 200)' and on == off and s('.bar').is_visible())
        s('.switch').tap(); page.wait_for_timeout(250)
        check(size + ': off again, bar and switch stay put', s('.switch').get_attribute('aria-checked') == 'false' and s('.switch').bounding_box() == off and s('.bar').is_visible())
        game = page.locator('#game').bounding_box(); before = page.evaluate('JSON.stringify(camera)')
        tap_at(page, game['x'] + game['width'] * 0.15, max(game['y'], 0) + 40); page.wait_for_timeout(700)
        check(size + ': after switching off, a tap in the game moves the player at once', page.evaluate('JSON.stringify(camera)') != before)
        check(size + ': no JS errors', errors == [])
        b.close()

    # Desktop: after the switch is clicked off, the arrow keys reach the game at once.
    b = launch(p); page = b.new_page(viewport={'width': 1024, 'height': 800}); page.goto(demo); page.wait_for_timeout(300)
    s = lambda q: page.locator('[data-playpin]').locator(q)
    s('.switch').click(); s('.switch').click()
    before = page.evaluate('JSON.stringify(camera)')
    page.keyboard.down('ArrowLeft'); page.wait_for_timeout(600); page.keyboard.up('ArrowLeft')
    check('desktop: after clicking the switch off, the arrow keys move the player at once', s('.switch').get_attribute('aria-checked') == 'false' and page.evaluate('JSON.stringify(camera)') != before)
    b.close()

# The fixes of 14 December: the hint after switching on, the crosshair, the 16 px note field,
# honest messages from Copy, Share and Download, the track's contrast and the demo's code at 360 px.
def lum(rgb):
    c = [v / 255 for v in rgb]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)
with sync_playwright() as p:
    check('the grey track has 3:1 contrast against the bar', ratio((0x62, 0x62, 0x6e), (0x16, 0x16, 0x1a)) >= 3)

    # Hint: a click gets "Click", it goes away by itself, the crosshair comes and goes.
    b, page, errs, warns, s, box = start(p)
    s('.switch').click(); page.wait_for_timeout(50)
    check('hint: a click on the switch says "Click the game to place a pin."', s('.hint').is_visible() and s('.hint').inner_text() == 'Click the game to place a pin.')
    check('hint: it does not take focus', page.evaluate("document.querySelector('[data-playpin]').shadowRoot.activeElement?.className || ''") != 'hint')
    check('hint: it is announced to screen readers', s('.hint').get_attribute('role') == 'status')
    hb = s('.hint').bounding_box(); bb = s('.bar').bounding_box()
    check('hint: it sits by the bar', abs(hb['y'] + hb['height'] - bb['y']) <= 12 or abs(hb['y'] - (bb['y'] + bb['height'])) <= 12)
    check('crosshair over the game while reviewing', page.evaluate("getComputedStyle(document.querySelector('#game')).cursor") == 'crosshair')
    page.wait_for_timeout(4200)
    check('hint: it goes away by itself', s('.hint').is_hidden())
    s('.switch').click(); page.wait_for_timeout(50)
    check('crosshair gone when review mode is off', page.evaluate("getComputedStyle(document.querySelector('#game')).cursor") != 'crosshair')
    s('.switch').click(); page.wait_for_timeout(50)
    check('hint: it is not repeated', s('.hint').is_hidden())
    b.close()

    # Hint: a key gets "Click"; a pin placed through the hint's own spot closes it at once.
    b, page, errs, warns, s, box = start(p)
    page.keyboard.press('F2'); page.wait_for_timeout(50)
    check('hint: F2 says "Click"', s('.hint').inner_text() == 'Click the game to place a pin.')
    hb = s('.hint').bounding_box()
    inside = hb['y'] + hb['height'] / 2 > box['y'] and hb['y'] + hb['height'] / 2 < box['y'] + box['height']
    tx, ty = (hb['x'] + 20, hb['y'] + hb['height'] / 2) if inside else (box['x'] + 100, box['y'] + 100)
    page.mouse.click(tx, ty); page.wait_for_timeout(50)
    check('hint: a click goes through it and places a pin', s('.sheet').is_visible())
    check('hint: it goes away when a pin is placed', s('.hint').is_hidden())
    s('textarea').fill('x'); s('textarea').press('Enter')
    page.evaluate('pp.destroy()')
    check('destroy() gives the game its own cursor back', page.evaluate("document.querySelector('#game').style.cursor") == '')
    check('hint: no errors', errs == [])
    b.close()

    # Hint: a tap gets "Tap"; no hint when the scene already has pins.
    b = launch(p); ctx = b.new_context(**p.devices['iPhone 13']); page = ctx.new_page(); page.goto(PAGE); page.wait_for_timeout(200)
    s = lambda q: page.locator('[data-playpin]').locator(q)
    press(s('.switch')); page.wait_for_timeout(50)
    if ENGINE != 'webkit': check('hint: a tap on the switch says "Tap the game to place a pin."', s('.hint').inner_text() == 'Tap the game to place a pin.')
    else: print('skip hint after a tap: WebKit sends no pointer events for a simulated tap')
    check('note field is 16 px, so iPhones do not zoom in', s('textarea').evaluate('e => getComputedStyle(e).fontSize') == '16px')
    check('buttons do not zoom on a double tap', s('.switch').evaluate('e => getComputedStyle(e).touchAction') == 'manipulation')
    box = page.locator('#game').bounding_box(); tap_at(page, box['x'] + 60, box['y'] + 60); s('textarea').fill('x'); press(s('.primary'))
    page.reload(); page.wait_for_timeout(200); press(s('.switch')); page.wait_for_timeout(50)
    check('hint: not shown when the scene already has pins', s('.hint').is_hidden())
    b.close()

    # Copy: "Copied" only when the browser confirms it; a message in every other case.
    for name, init, expect, wait in [
        ('confirmed by the clipboard', "navigator.clipboard.writeText = () => Promise.resolve();", 'Copied 1 pin', 200),
        ('a clipboard that never answers', "navigator.clipboard.writeText = () => new Promise(() => {});", 'Copying did not finish. Use Download instead.', 2300),
        ('a refused clipboard and a refused fallback', "navigator.clipboard.writeText = () => Promise.reject(new Error('no')); document.execCommand = () => false;", 'The browser blocked copying. Use Download instead.', 200),
    ]:
        b, page, errs, warns, s, box = start(p, init)
        page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); s('.open').click()
        s('.copy').click(); page.wait_for_timeout(wait)
        msg = s('.toast').inner_text() if s('.toast').is_visible() else ''
        check('copy, %s: %s' % (name, expect), msg == expect)
        b.close()

    # Share and download.
    b = launch(p); ctx = b.new_context(**p.devices['iPhone 13'])
    ctx.add_init_script("navigator.canShare = () => true; navigator.share = () => Promise.resolve();")
    page = ctx.new_page(); page.goto(PAGE); page.wait_for_timeout(200); s = lambda q: page.locator('[data-playpin]').locator(q)
    page.evaluate('pp.setReviewing(true)'); box = page.locator('#game').bounding_box(); tap_at(page, box['x'] + 60, box['y'] + 60); s('textarea').fill('x'); press(s('.primary')); press(s('.open'))
    press(s('.export')); page.wait_for_timeout(100)
    check('share: a finished share says "Shared 1 pin"', s('.toast').inner_text() == 'Shared 1 pin')
    b.close()
    b, page, errs, warns, s, box = start(p)
    page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); s('.open').click()
    with page.expect_download(): s('.export').click()
    msg = s('.toast').inner_text()
    check('download: the message does not claim success', msg == 'Download requested. If no file appears, use Copy.')
    b.close()

    # K-01: a game with id 'color' keeps its pins when the pin color is changed.
    b, page, errs, warns, s, box = start(p)
    page.evaluate("pp.destroy(); window.pp = Playpin.init({ canvas: c, id: 'color', getCamera: () => window.camera, getScene: () => 'forest' }); pp.setReviewing(true)")
    add(page, s, box, 100, 100, 'keep me'); s('.dot').click(); s('.swatches button[aria-label="Yellow"]').click()
    page.evaluate("pp.destroy(); window.pp = Playpin.init({ canvas: c, id: 'color', getCamera: () => window.camera, getScene: () => 'forest' })")
    check("a game with id 'color' keeps its pins after a color change", page.evaluate('pp.pins.length') == 1 and page.evaluate("localStorage.getItem('playpin-color')") == '#ffc531')
    b.close()

    # Messages count the pins in the exported report, also when the list changes before the browser answers.
    b, page, errs, warns, s, box = start(p, "navigator.clipboard.writeText = () => new Promise(r => setTimeout(r, 300));")
    page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); s('.open').click()
    s('.copy').click(); s('li button[aria-label^="Delete"]').click(); page.wait_for_timeout(400)
    check('copy: the message counts the pins that were copied', s('.toast').inner_text() == 'Copied 1 pin' and page.evaluate('pp.pins.length') == 0)
    b.close()
    b = launch(p); ctx = b.new_context(**p.devices['iPhone 13'])
    ctx.add_init_script("navigator.canShare = () => true; navigator.share = () => new Promise(r => setTimeout(r, 300));")
    page = ctx.new_page(); page.goto(PAGE); page.wait_for_timeout(200); s = lambda q: page.locator('[data-playpin]').locator(q)
    page.evaluate('pp.setReviewing(true)'); box = page.locator('#game').bounding_box(); tap_at(page, box['x'] + 60, box['y'] + 60); s('textarea').fill('x'); press(s('.primary')); press(s('.open'))
    press(s('.export')); press(s('li button[aria-label^="Delete"]')); page.wait_for_timeout(400)
    check('share: the message counts the pins that were shared', s('.toast').inner_text() == 'Shared 1 pin')
    b.close()

    # A copy or share that answers after destroy() and a new init() leaves the new Playpin alone.
    reinit = "pp.destroy(); window.pp = Playpin.init({ canvas: c, id: 'test', getCamera: () => window.camera, getScene: () => 'forest' })"
    for name, init, wait in [('a copy that finishes', "navigator.clipboard.writeText = () => new Promise(r => setTimeout(r, 300));", 500),
                             ('a copy that never finishes', "navigator.clipboard.writeText = () => new Promise(() => {});", 2300)]:
        b, page, errs, warns, s, box = start(p, init)
        page.evaluate('pp.setReviewing(true)'); add(page, s, box, 100, 100, 'x'); s('.open').click()
        page.evaluate("document.querySelector('[data-playpin]').shadowRoot.querySelector('.copy').click(); " + reinit); page.wait_for_timeout(wait)
        check('%s after destroy() and init() shows nothing in the new Playpin' % name, s('.toast').is_hidden() and errs == [])
        b.close()
    b = launch(p); ctx = b.new_context(**p.devices['iPhone 13'])
    ctx.add_init_script("navigator.canShare = () => true; navigator.share = () => new Promise((_, no) => setTimeout(() => no(new Error('failed')), 300));")
    page = ctx.new_page(); errs = []; page.on('pageerror', lambda e: errs.append(str(e))); downloads = []; page.on('download', lambda d: downloads.append(d))
    page.goto(PAGE); page.wait_for_timeout(200); s = lambda q: page.locator('[data-playpin]').locator(q)
    page.evaluate('pp.setReviewing(true)'); box = page.locator('#game').bounding_box(); tap_at(page, box['x'] + 60, box['y'] + 60); s('textarea').fill('x'); press(s('.primary')); press(s('.open'))
    page.evaluate("document.querySelector('[data-playpin]').shadowRoot.querySelector('.export').click(); " + reinit); page.wait_for_timeout(600)
    check('a share that fails after destroy() and init() does not download in the new Playpin', downloads == [] and s('.toast').is_hidden() and errs == [])
    b.close()

    # The demo's code fits a 360 px phone without scrolling sideways.
    b = launch(p); page = b.new_page(viewport={'width': 360, 'height': 740}, is_mobile=True); page.goto((ROOT / 'demo' / 'index.html').as_uri()); page.wait_for_timeout(200)
    check('demo: the code fits at 360 px', page.evaluate("[...document.querySelectorAll('pre')].every(e => e.scrollWidth <= e.clientWidth)") and page.evaluate('document.documentElement.scrollWidth <= 360'))
    b.close()

print('\n%d failed' % len(fails))
sys.exit(1 if fails else 0)
