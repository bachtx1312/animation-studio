"""Render a CHARACTER SHEET for review before a storybook film is built (references/characters.md section 6).

Serves the project, opens its sheet page (the template's sheet.html + sheet.js + your characters.js), and renders
every cell window.__sheet lists: each character's neutral pose, its silhouette, its expressions and actions, its
motion cycles (as GIFs) and the line-up of the whole cast. Writes:
    <out>/character_sheet.png        the whole sheet: one row block per character, labelled, then the line-up
    <out>/cells/<nn>_<label>.png      every cell on its own (to send one back with a note)
    <out>/<char>_<motion>.gif         each motion cycle, looping
Show the user the sheet (and the GIFs), take their notes, change characters.js, render again; build the film only
after they approve.

    python scripts/character_sheet.py <project> [--page sheet.html] [--out frames/sheet] [--cell 560] [--fps 12]
                                      [--title "Rùa và Thỏ"] [--only hare]
Run it with the skill's venv (Playwright, Pillow).
"""
import argparse, functools, http.server, io, json, os, re, sys, threading, time


def serve(root):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    class Server(http.server.ThreadingHTTPServer):
        request_queue_size = 128
    srv = Server(('127.0.0.1', 0), functools.partial(Handler, directory=root))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def font(size, bold=False):
    from PIL import ImageFont
    for f in (['/usr/share/fonts/noto/NotoSans-Bold.ttf', '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'] if bold else []) + \
             ['/usr/share/fonts/noto/NotoSans-Regular.ttf', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf', '/usr/share/fonts/TTF/DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf', '/System/Library/Fonts/Supplemental/Arial.ttf']:
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project'); ap.add_argument('--page', default='sheet.html'); ap.add_argument('--out', default='frames/sheet')
    ap.add_argument('--cell', type=int, default=560); ap.add_argument('--fps', type=int, default=12)
    ap.add_argument('--title', default='Character sheet'); ap.add_argument('--only', default=None, help='render one character id only')
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    from PIL import Image, ImageDraw
    root = os.path.abspath(a.project); out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
    os.makedirs(os.path.join(out, 'cells'), exist_ok=True)
    port = serve(root); S = a.cell
    errors, logs = [], []
    with sync_playwright() as p:
        args = ['--enable-gpu', '--ignore-gpu-blocklist']
        try: b = p.chromium.launch(channel='chrome', headless=True, args=args)
        except Exception: b = p.chromium.launch(headless=True, args=args)
        pg = b.new_page(viewport={'width': S, 'height': S})
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.on('console', lambda m: logs.append(f'{m.type}: {m.text}') if m.type == 'error' else None)
        pg.goto(f'http://127.0.0.1:{port}/{a.page}?capture&size={S}x{S}')
        t0 = time.monotonic()
        while time.monotonic() - t0 < 300 and not errors:
            try: pg.wait_for_function('window.__sheet && window.__sheet.ready', timeout=500); break
            except Exception: pass
        if errors or not pg.evaluate('!!(window.__sheet && window.__sheet.ready)'):
            print('the sheet page failed:'); [print('  PAGE ERROR', e) for e in errors]; [print('  ', l[:300]) for l in logs[:20]]; sys.exit(1)
        pg.evaluate('__papercraft.step(3.0, 60)')   # every piece risen and still
        cells = pg.evaluate('__sheet.cells'); cast = pg.evaluate('__sheet.cast')
        canvas = pg.locator('canvas').first
        shots = []
        def grab():
            return Image.open(io.BytesIO(canvas.screenshot())).convert('RGB').resize((S, S))
        for i, c in enumerate(cells):
            if a.only and c['char'] not in (a.only, None): continue
            if c['kind'] == 'motion':
                frames = []
                n = max(2, round(c['dur'] * a.fps))
                for k in range(n):
                    pg.evaluate(f'__sheet.show({i}, {k / a.fps})'); pg.evaluate('__papercraft.step(1/60)')
                    frames.append(grab())
                gif = os.path.join(out, f'{c["char"]}_{c["pose"]}.gif')
                small = [f.resize((S // 2, S // 2)) for f in frames]
                small[0].save(gif, save_all=True, append_images=small[1:], duration=int(1000 / a.fps), loop=0)
                img = frames[0]
                strip = Image.new('RGB', (S, S), '#efe8da')   # the cell: 4 phases of the cycle in a 2 x 2 grid
                for q, f in enumerate([frames[int(j * n / 4)] for j in range(4)]): strip.paste(f.resize((S // 2, S // 2)), ((q % 2) * S // 2, (q // 2) * S // 2))
                img = strip; c['gif'] = os.path.relpath(gif, root) if os.path.abspath(gif).startswith(root + os.sep) else gif
            else:
                pg.evaluate(f'__sheet.show({i}, 0)'); pg.evaluate('__papercraft.step(1/60)')
                if c['kind'] == 'silhouette': pg.evaluate('__sheet.silhouette()')
                img = grab()
            safe = re.sub(r'[^\w.-]+', '_', c['label'], flags=re.UNICODE)
            img.save(os.path.join(out, 'cells', f'{i:02d}_{safe}.png'))
            shots.append((c, img)); print(f'  cell {i:2d}: {c["label"]}' + (f'  (gif {c["gif"]})' if c.get('gif') else ''))
        b.close()
    if errors: print('PAGE ERRORS:'); [print('  ', e) for e in errors]
    # compose: a title, then per character a block of rows (up to 5 cells a row), then the line-up
    th, lh, pad, perRow = 90, 44, 18, 5
    cw = S // 2 + 40   # cells shown at half size on the sheet
    blocks = []
    for ch in cast + [{'id': None, 'name': 'Line-up'}]:
        items = [(c, im) for c, im in shots if c['char'] == ch['id']]
        if items: blocks.append((ch, items))
    rows = sum((len(it) + perRow - 1) // perRow for _, it in blocks)
    Wd = pad + perRow * (cw + pad); Hd = th + sum(lh + ((len(it) + perRow - 1) // perRow) * (S // 2 + 46 + pad) for _, it in blocks) + pad
    sheet = Image.new('RGB', (Wd, Hd), '#f4efe4'); d = ImageDraw.Draw(sheet)
    d.text((pad, 24), a.title, fill='#3a2a1a', font=font(42, True))
    y = th; f1, f2 = font(30, True), font(20)
    for ch, items in blocks:
        d.text((pad, y + 4), ch['name'], fill='#5a3a1a', font=f1); y += lh
        for k, (c, im) in enumerate(items):
            col, row = k % perRow, k // perRow
            x, yy = pad + col * (cw + pad), y + row * (S // 2 + 46 + pad)
            sheet.paste(im.resize((S // 2, S // 2)), (x + 20, yy))
            d.rectangle([x + 20, yy, x + 20 + S // 2 - 1, yy + S // 2 - 1], outline='#c8bba4', width=2)
            d.text((x + 20, yy + S // 2 + 8), c['label'].split(' · ')[-1] + (' (gif)' if c.get('gif') else ''), fill='#4a3a2a', font=f2)
        y += ((len(items) + perRow - 1) // perRow) * (S // 2 + 46 + pad)
    path = os.path.join(out, 'character_sheet.png'); sheet.save(path)
    print(f'-> {path}  ({len(shots)} cells)')


if __name__ == '__main__':
    main()
