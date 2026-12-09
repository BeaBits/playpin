# Records media/demo.gif from the real demo. Frames are screenshots, timed as they happened.
# Needs Playwright and ffmpeg: python3 media/record.py
import pathlib, time, subprocess, tempfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(tempfile.mkdtemp())

# A ring where the pointer goes down, so the viewer sees each tap. Registered before the page's
# own scripts, so Playpin can't stop it.
RING = """
addEventListener('pointerdown', (e) => {
  const r = document.createElement('div');
  r.style.cssText = 'position:fixed;left:' + (e.clientX - 18) + 'px;top:' + (e.clientY - 18) + 'px;width:36px;height:36px;border-radius:50%;border:3px solid #fff;box-shadow:0 0 0 2px #0006;pointer-events:none;z-index:2147483647;transition:transform .45s,opacity .45s';
  document.documentElement.appendChild(r);
  requestAnimationFrame(() => requestAnimationFrame(() => { r.style.transform = 'scale(1.6)'; r.style.opacity = '0'; }));
  setTimeout(() => r.remove(), 600);
}, true);
"""
# Only the game and Playpin: the page's text is hidden for the recording. A phone-sized
# window at double density, so pins and the bar keep the same size next to the game as on a phone.
CLEAN = "main > :not(#game) { display: none !important } main { padding: 16px !important; max-width: 400px !important } body { overflow: hidden }"

frames = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 400, 'height': 560}, device_scale_factor=2)
    ctx.add_init_script(RING)
    page = ctx.new_page()
    page.goto((ROOT / 'demo' / 'index.html').as_uri())
    page.add_style_tag(content=CLEAN)
    page.wait_for_timeout(400)
    s = lambda sel: page.locator('[data-playpin]').locator(sel)
    box = page.locator('#game').bounding_box()
    k = box['width'] / 320

    t0 = time.time()
    def snap(seconds=0.0):
        end = time.time() + seconds
        while True:
            frames.append((page.screenshot(), time.time()))
            if time.time() >= end: break
    def tap(x, y, after=0.5):
        page.mouse.click(x, y); snap(after)
    def world(wx, wy):
        cam = page.evaluate('camera')
        return box['x'] + (wx - cam['x']) * k, box['y'] + (wy - cam['y']) * k
    def center(sel):
        r = s(sel).bounding_box(); return r['x'] + r['width'] / 2, r['y'] + r['height'] / 2
    def hold(key, seconds):
        page.keyboard.down(key); snap(seconds); page.keyboard.up(key); snap(0.15)
    def write(text):
        for ch in text: page.keyboard.type(ch); snap()

    snap(0.8)
    hold('ArrowRight', 0.9)
    tap(*center('.switch'), 0.6)
    tap(*world(340, 362), 0.7)                    # the floating rock
    write('Rock floats above its shadow')
    snap(0.3); tap(*center('.primary'), 0.6)
    hold('ArrowUp', 1.3)                          # the camera moves, the pin stays on the rock
    snap(0.4)
    tap(*center('.dot'), 0.5)
    tap(*center('.swatches button[aria-label="Turquoise"]'), 0.4)
    tap(*world(430, 117), 0.7)                    # the flower in the pond
    write('Flower growing in the pond')
    snap(0.3); tap(*center('.primary'), 0.6)
    tap(*center('.open'), 1.0)
    tap(*center('.copy'), 2.2)
    tap(*center('.switch'), 0.6)                  # off again: the bar stays, the player walks on
    hold('ArrowLeft', 0.9)
    snap(0.6)
    b.close()

# Write the frames with the time each one was on screen, then build the GIF with its own palette.
lst = []
for i, (png, t) in enumerate(frames):
    (OUT / ('%04d.png' % i)).write_bytes(png)
    nxt = frames[i + 1][1] if i + 1 < len(frames) else t + 1.5
    lst.append("file '%04d.png'\nduration %.3f" % (i, nxt - t))
lst.append("file '%04d.png'" % (len(frames) - 1))
(OUT / 'list.txt').write_text('\n'.join(lst) + '\n')
subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(OUT / 'list.txt'),
                '-vf', 'fps=15,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle',
                str(ROOT / 'media' / 'demo.gif')], check=True)
print('media/demo.gif: %d frames, %.1f s' % (len(frames), frames[-1][1] - frames[0][1] + 1.5))
