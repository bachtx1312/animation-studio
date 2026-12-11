"""studio: the animation studio's command line (run it as ./studio from the project root).

  ./studio new <ep> --title "…" --format 16:9 [--format 9:16]   a new episode (ask the user for the formats)
  ./studio list                                                    episodes
  ./studio status [<ep>]                                           every step's state, what changed, what to do next
  ./studio check <ep> [<step>]                                     validate a step's files (no outputs)
  ./studio build <ep> <step> [--audition] [--no-render]            make the step's outputs + its review page
  ./studio approve <ep> <step>                                     approve (only after the user said so)
  ./studio reopen <ep> <step>                                      back to draft
  ./studio note <ep> <step> "…"                                    keep a review note in notes.md
  ./studio char <character.yaml> [--no-render]                     compile + render one character's sheet (library work)
  ./studio catalog                                                 styles, kits, recipes, generators: library/.build/catalog/
  ./studio board <yaml|id>... [--poses a,b] [--crop x,y,w,h] [--out f] [--build]
                                                                   one comparison image: a row per character, a column
                                                                   per pose (design drafts, before / after, a face zoom)
  ./studio voices [--lang vi]                                      the provider's voices
  ./studio scaffold <ep> <step>                                    starting files for block, sets, animatic, post
  ./studio doctor                                                  check the environment and the vendored engine
  ./studio vendor-update --from <papercraft skill dir>             refresh the vendored paper engine

Steps: brief, script, cast, voice, block, sets, animatic, render, post.
"""
import argparse, os, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studio_core as C
import studio_steps as S
import studio_review as R

FORMAT_SIZES = {'16:9': '1920x1080', '9:16': '1080x1920', '1:1': '1080x1080', '4:5': '1080x1350'}


def ep_arg(name):
    if name: return C.Episode(name)
    eps = C.list_episodes()
    if len(eps) == 1: return C.Episode(eps[0])
    raise C.StudioError('which episode? ' + (', '.join(eps) if eps else 'none yet: ./studio new <ep> --title … --format …'))


def step_arg(step):
    if step not in C.STEP: raise C.StudioError(f'unknown step "{step}" (steps: {", ".join(C.ORDER)})')
    return step


def statuses(ep):
    cache = {}
    return {s: C.compute_status(ep, s, cache) for s in C.ORDER}


def refresh_index(ep):
    R.index(ep, statuses(ep))


# ---- commands -------------------------------------------------------------------------------------------------------
def cmd_new(a):
    if not a.format:
        raise C.StudioError('--format is required: ask the user which formats this episode needs (16:9, 9:16, 1:1, 4:5; the first is the primary)')
    for f in a.format:
        if f not in FORMAT_SIZES: raise C.StudioError(f'unknown format "{f}" (have: {", ".join(FORMAT_SIZES)})')
    d = os.path.join(C.EPISODES, a.ep)
    if os.path.exists(d): raise C.StudioError(f'episodes/{a.ep} already exists')
    if not a.ep.replace('-', '_').replace('_', '').isalnum() or a.ep != a.ep.lower():
        raise C.StudioError('episode ids are lowercase letters, digits, - and _ (e.g. ep01-ech-ngoi-day-gieng)')
    tpl = os.path.join(C.SKILL, 'templates', 'episode')
    formats = '\n'.join(f'  - {{ aspect: "{f}", size: {FORMAT_SIZES[f]}{", primary: true" if i == 0 else ""} }}' for i, f in enumerate(a.format))
    title = a.title or a.ep
    for step, name in (('brief', 'brief.yaml'), ('script', 'script.yaml'), ('cast', 'cast.yaml'), ('voice', 'voices.yaml')):
        os.makedirs(os.path.join(d, C.STEP[step]['folder']), exist_ok=True)
        with open(os.path.join(tpl, name), encoding='utf-8') as f: text = f.read()
        with open(os.path.join(d, C.STEP[step]['folder'], name), 'w', encoding='utf-8') as f:
            f.write(text.replace('{title}', title).replace('{formats}', formats))
    with open(os.path.join(d, 'notes.md'), 'w', encoding='utf-8') as f:
        f.write(f'# {title}: ghi chú duyệt\n')
    ep = C.Episode.__new__(C.Episode); ep.id = a.ep; ep.dir = d; ep.state_path = os.path.join(d, 'project.json')
    ep.state = {'id': a.ep, 'title': title, 'created': C.now(), 'steps': {s: {'status': 'draft' if C.STEP[s]['implemented'] and s in ('brief', 'script', 'cast', 'voice') else 'todo'} for s in C.ORDER}}
    ep.save()
    print(f'created episodes/{a.ep}  (formats: {", ".join(a.format)})')
    print(f'next: fill episodes/{a.ep}/01_brief/brief.yaml, then ./studio build {a.ep} brief')


def cmd_list(a):
    for e in C.list_episodes():
        ep = C.Episode(e); st = statuses(ep)
        done = sum(1 for s in C.ORDER if st[s]['status'] == 'approved')
        print(f'{e:<36} {done}/{len(C.ORDER)} approved')


def next_action(ep, st):
    for s in C.ORDER:
        x = st[s]
        if x['status'] == 'approved': continue
        if not C.STEP[s]['implemented']:
            return f'step "{s}" is planned, not implemented yet'
        if x['blocked_by']:
            return f'step "{s}" waits for: {", ".join(x["blocked_by"])}'
        f = C.STEP[s]['folder']
        if x['status'] in ('todo', 'draft'):
            return f'edit episodes/{ep.id}/{f}/, then ./studio build {ep.id} {s}'
        if x['status'] == 'review':
            return f'show the user episodes/{ep.id}/review/{s}.html; on their OK: ./studio approve {ep.id} {s}'
        if x['status'] == 'stale':
            return f'{s} changed after approval ({", ".join(x["changed"][:8])}): ./studio build {ep.id} {s}, review again'
    return 'every implemented step is approved'


def cmd_status(a):
    ep = ep_arg(a.ep)
    st = statuses(ep)
    print(f'{ep.id}')
    for i, s in enumerate(C.ORDER, 1):
        x = st[s]
        name = x['status'] if C.STEP[s]['implemented'] else 'planned'
        extra = ''
        if x['changed']: extra += ' changed: ' + ', '.join(x['changed'][:10]) + (' …' if len(x['changed']) > 10 else '')
        if x['blocked_by'] and name not in ('approved', 'planned'): extra += ' (waits for ' + ', '.join(x['blocked_by']) + ')'
        print(f'  {i}. {s:<9} {name:<9}{extra}')
    print(f'next: {next_action(ep, st)}')
    refresh_index(ep)


def cmd_check(a):
    ep = ep_arg(a.ep)
    steps = [step_arg(a.step)] if a.step else [s for s in C.ORDER if s in S.CHECKS]
    bad = False
    for s in steps:
        if s not in S.CHECKS: print(f'{s}: planned, nothing to check'); continue
        try:
            w = S.CHECKS[s](ep)
            print(f'{s}: ok' + ''.join(f'\n  warning: {x}' for x in w))
        except C.StudioError as e:
            bad = True; print(f'{s}: ERROR\n  ' + str(e).replace('\n', '\n  '))
    if bad: sys.exit(1)


def cmd_build(a):
    ep = ep_arg(a.ep); s = step_arg(a.step)
    if not C.STEP[s]['implemented']: raise C.StudioError(f'step "{s}" is planned, not implemented yet (see {C.rel(C.SKILL)}/SKILL.md)')
    if s == 'voice' and a.audition:
        if C.compute_status(ep, 'script')['status'] != 'approved': raise C.StudioError('auditions need the script approved')
    else:
        C.require_deps(ep, s)
    print(f'build {ep.id} / {s}')
    res = S.BUILDS[s](ep, {'audition': a.audition, 'no_render': a.no_render})
    w, outs = res[0], res[1]
    audition_only = len(res) > 2 and res[2]
    for x in w: print(f'  warning: {x}')
    st = ep.st(s)
    if not audition_only:
        items = C.step_view(ep, s)
        st.update({'status': 'review', 'built': {k: C.digest(v) for k, v in items.items()}, 'built_at': C.now(), 'warnings': w,
                   'outputs': [C.rel(o) for o in outs if o and os.path.exists(o)]})
        ep.save()
    refresh_index(ep)
    print(f'review: {C.rel(outs[0])}')
    if not audition_only: print(f'after the user approves: ./studio approve {ep.id} {s}')


def cmd_approve(a):
    ep = ep_arg(a.ep); s = step_arg(a.step)
    if not C.STEP[s]['implemented']: raise C.StudioError(f'step "{s}" is planned, not implemented yet')
    C.require_deps(ep, s)
    S.CHECKS[s](ep)
    st = ep.st(s)
    if not st.get('built'): raise C.StudioError(f'build it first: ./studio build {ep.id} {s}')
    items = {k: C.digest(v) for k, v in C.step_view(ep, s).items()}
    changed = sorted(k for k in set(items) | set(st['built']) if items.get(k) != st['built'].get(k))
    if changed: raise C.StudioError(f'{s} changed since its build ({", ".join(changed[:8])}): ./studio build {ep.id} {s} and review again')
    st.update({'status': 'approved', 'items': items, 'approved_at': C.now()})
    ep.save()
    refresh_index(ep)
    print(f'approved {ep.id} / {s}')
    if s == 'voice':
        added = S.save_library_voices(ep)
        if added: print(f'library/voices.yaml: kept the voices of {", ".join(added)} for later episodes')
    print(f'next: {next_action(ep, statuses(ep))}')


def cmd_reopen(a):
    ep = ep_arg(a.ep); s = step_arg(a.step)
    ep.st(s)['status'] = 'draft'; ep.save(); refresh_index(ep)
    print(f'{ep.id} / {s} -> draft')


def cmd_note(a):
    ep = ep_arg(a.ep); s = step_arg(a.step)
    with open(ep.path('notes.md'), 'a', encoding='utf-8') as f:
        f.write(f'\n- [{C.now()}] **{s}**: {a.text}\n')
    refresh_index(ep)
    print(f'noted in episodes/{ep.id}/notes.md')


def cmd_char(a):
    import studio_characters as SC
    path = os.path.abspath(a.yaml)
    spec, con = SC.compile_character(path)
    bdir = os.path.join(C.LIBRARY, '.build', spec['id'])
    C.save_json(os.path.join(bdir, 'contract.json'), con)
    page = SC.write_sheet_page(bdir, [spec], f'{spec["name"]} ({spec["id"]})')
    print(f'{spec["id"]}: {len(spec["parts"])} parts, height {con["height"]}, width {con["width"]}')
    print(f'  poses: {", ".join(con["poses"])}')
    print(f'  motions: {", ".join(con["motions"])}')
    d = con.get('design') or {}
    if d:                                      # the direction the user chose: shown every build, so it is never lost
        print(f'  style: {con.get("style") or "-"}   intent: {d.get("intent", "-")}')
        for k in ('keep', 'avoid', 'props'):
            if d.get(k): print(f'  {k}: {"; ".join(d[k])}')
    for wmsg in con.get('design_warnings') or []: print('  warn: ' + wmsg)
    if a.no_render: print(f'  page: {C.rel(page)}'); return
    out = os.path.join(bdir, 'sheet')
    if os.path.isdir(out): shutil.rmtree(out)
    log = SC.render_sheet(page, out, f'{spec["name"]} ({spec["id"]})')
    errs = [ln for ln in log.splitlines() if 'ERROR' in ln or 'warn' in ln.lower()]
    for e in errs: print('  ' + e.strip())
    print(f'  sheet: {C.rel(os.path.join(out, "character_sheet.png"))}')


def _char_yaml(ref):
    """a character YAML path from a path or an id (library/characters/<id>.yaml or drafts/<id>.yaml)"""
    if os.path.exists(ref): return os.path.abspath(ref)
    for d in ('', 'drafts'):
        p = os.path.join(C.LIBRARY, 'characters', d, f'{ref}.yaml')
        if os.path.exists(p): return p
    raise C.StudioError(f'no character "{ref}" (a YAML path, or an id in library/characters/ or library/characters/drafts/)')


def cmd_board(a):
    """a comparison board: rows = characters, columns = poses, each cell from the character's rendered sheet
    (rendered first when missing or older than its YAML, or with --build); --crop x,y,w,h (fractions of a cell)
    zooms every cell the same way (e.g. 0.3,0.2,0.4,0.4 for a face)"""
    import argparse as _ap, re
    from PIL import Image, ImageDraw, ImageFont
    poses = [x.strip() for x in a.poses.split(',') if x.strip()]
    crop = [float(v) for v in a.crop.split(',')] if a.crop else None
    if crop and len(crop) != 4: raise C.StudioError('--crop needs x,y,w,h (fractions of a cell)')
    rows = []
    for ref in a.chars:
        path = _char_yaml(ref)
        cid = C.load_yaml(path)['id']
        sheet = os.path.join(C.LIBRARY, '.build', cid, 'sheet')
        png = os.path.join(sheet, 'character_sheet.png')
        if a.build or not os.path.exists(png) or os.path.getmtime(path) > os.path.getmtime(png):
            cmd_char(_ap.Namespace(yaml=path, no_render=False))
        cells_dir = os.path.join(sheet, 'cells')
        files = sorted(os.listdir(cells_dir)) if os.path.isdir(cells_dir) else []
        row = []
        for pose in poses:
            hit = [f for f in files if re.match(rf'^\d+_.*_{re.escape(pose)}\.(png|gif)$', f)]
            if not hit:                       # not on this character's sheet: an empty cell
                row.append(None); continue
            im = Image.open(os.path.join(cells_dir, hit[0])).convert('RGB')
            if crop:
                W, H = im.size
                im = im.crop((int(crop[0] * W), int(crop[1] * H), int((crop[0] + crop[2]) * W), int((crop[1] + crop[3]) * H)))
            row.append(im)
        rows.append((cid, row))
    size = a.size
    def fit(im):
        k = size / max(im.size)
        return im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))))
    rows = [(cid, [fit(im) if im else None for im in row]) for cid, row in rows]
    real = [im for _, r in rows for im in r if im]
    if not real: raise C.StudioError('board: none of these poses is on the characters\' sheets (sheet: expressions / actions)')
    cw = max(im.size[0] for im in real); ch = max(im.size[1] for im in real)
    head, lab = 30, 0
    try: font = ImageFont.truetype('DejaVuSans.ttf', 18)
    except OSError: font = ImageFont.load_default()
    board = Image.new('RGB', (cw * len(poses), head + (ch + head) * len(rows)), '#f3efe6')
    d = ImageDraw.Draw(board)
    for j, pose in enumerate(poses): d.text((j * cw + 8, 6), pose, fill='#3a3026', font=font)
    for i, (cid, row) in enumerate(rows):
        y = head + i * (ch + head)
        d.text((8, y + 6), cid, fill='#3a3026', font=font)
        for j, im in enumerate(row):
            if im: board.paste(im, (j * cw, y + head))
            else: d.text((j * cw + cw // 2 - 20, y + head + ch // 2), '(none)', fill='#9a8f80', font=font)
    out = a.out or os.path.join(C.LIBRARY, '.build', 'boards', 'board.png')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    board.save(out)
    print(f'board: {C.rel(os.path.abspath(out))}  ({len(rows)} x {len(poses)})')


def cmd_catalog(a):
    """the catalog of styles, kits, recipes and generators: text written from the code itself (always in sync), no
    sample characters (they would steer every new design toward them)"""
    import studio_kits as K
    out = os.path.join(C.LIBRARY, '.build', 'catalog')
    os.makedirs(out, exist_ok=True)
    md = os.path.join(out, 'catalog.md')
    with open(md, 'w', encoding='utf-8') as f: f.write(K.catalog_text())
    print(f'catalog: {C.rel(md)}')


def cmd_scaffold(a):
    import studio_scaffold as SF
    ep = ep_arg(a.ep); s = step_arg(a.step)
    if s not in SF.SCAFFOLDS: raise C.StudioError(f'nothing to scaffold for "{s}" (have: {", ".join(SF.SCAFFOLDS)})')
    C.require_deps(ep, s)
    SF.SCAFFOLDS[s](ep)


def cmd_vendor_update(a):
    import studio_vendor as V
    meta, changed = V.update(a.src)
    print(f'vendored papercraft {meta.get("version") or "?"} ({meta.get("license") or "license ?"}) from {a.src}')
    print(f'  changed: {", ".join(changed) if changed else "nothing (already the same files)"}')
    if changed: print('  engine changes are not tracked by the change detection: rebuild the steps that render (cast, block, sets, animatic, render)')


def cmd_doctor(a):
    import shutil, subprocess, studio_vendor as V
    ok = True
    def line(good, what, note=''):
        nonlocal ok
        ok &= good
        print(f'  {"ok " if good else "BAD"}  {what}' + (f'  ({note})' if note else ''))
    man, bad = V.check()
    line(not bad, f'vendored engine papercraft {man["source"].get("version")} ({len(man["files"])} files)', '; '.join(bad))
    line(os.path.exists(os.path.join(C.SKILL, 'vendor', 'three', 'three.module.js')), 'three.js (vendor/three)')
    for mod in ('yaml', 'jsonschema', 'edge_tts', 'playwright', 'PIL', 'numpy'):
        try: __import__(mod); line(True, f'python: {mod}')
        except ImportError: line(False, f'python: {mod}', 'uv pip install --python .venv/bin/python …')
    for exe in ('ffmpeg', 'ffprobe'):
        line(bool(shutil.which(exe)), exe)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True); b.close()
        line(True, 'chromium for playwright')
    except Exception as e:
        line(False, 'chromium for playwright', '.venv/bin/python -m playwright install chromium')
    print('all good' if ok else 'fix the lines marked BAD')
    if not ok: sys.exit(1)


def cmd_voices(a):
    import studio_voice as V
    for v in V.EdgeTTS().list_voices(a.lang):
        print(f'{v["ShortName"]:<34} {v["Gender"]:<7} {v["Locale"]}')


def main():
    ap = argparse.ArgumentParser(prog='studio', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('new'); p.add_argument('ep'); p.add_argument('--title'); p.add_argument('--format', action='append')
    sub.add_parser('list')
    p = sub.add_parser('status'); p.add_argument('ep', nargs='?')
    p = sub.add_parser('check'); p.add_argument('ep'); p.add_argument('step', nargs='?')
    p = sub.add_parser('build'); p.add_argument('ep'); p.add_argument('step'); p.add_argument('--audition', action='store_true'); p.add_argument('--no-render', action='store_true')
    p = sub.add_parser('approve'); p.add_argument('ep'); p.add_argument('step')
    p = sub.add_parser('reopen'); p.add_argument('ep'); p.add_argument('step')
    p = sub.add_parser('note'); p.add_argument('ep'); p.add_argument('step'); p.add_argument('text')
    p = sub.add_parser('char'); p.add_argument('yaml'); p.add_argument('--no-render', action='store_true')
    sub.add_parser('catalog')
    p = sub.add_parser('board'); p.add_argument('chars', nargs='+'); p.add_argument('--poses', default='neutral'); p.add_argument('--crop')
    p.add_argument('--out'); p.add_argument('--size', type=int, default=420); p.add_argument('--build', action='store_true')
    p = sub.add_parser('voices'); p.add_argument('--lang', default=None)
    p = sub.add_parser('scaffold'); p.add_argument('ep'); p.add_argument('step')
    p = sub.add_parser('vendor-update'); p.add_argument('--from', dest='src', required=True)
    sub.add_parser('doctor')
    a = ap.parse_args()
    try:
        globals()['cmd_' + a.cmd.replace('-', '_')](a)
    except C.StudioError as e:
        C.die(str(e))


if __name__ == '__main__':
    main()
