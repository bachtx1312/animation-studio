"""The steps: what each one reads (its VIEW: the data its approval stands on), how it is checked and how it is built."""
import glob, os, re, shutil

import studio_core as C
import studio_review as R
from studio_validate import validate

ACTION_TIME = 0.8          # provisional seconds for an action-only beat
SYLLABLES_PER_S = {'vi': 3.6, 'zh': 4.0, 'ja': 6.5, 'ko': 5.0, 'th': 4.5}   # syllable / character languages (estimates)
WORDS_PER_S = 2.6                                                           # word languages (en, fr, de, es...)


# ---- script helpers -------------------------------------------------------------------------------------------------
def beats(sc):
    """every beat with its id, scene and shot, in film order"""
    out = []
    for scene in sc.get('scenes') or []:
        for shot in scene.get('shots') or []:
            for i, b in enumerate(shot.get('beats') or []):
                out.append({'id': b.get('id') or f'{shot["id"]}_b{i + 1}', 'scene': scene['id'], 'shot': shot['id'], 'who': b.get('who'),
                            'text': b.get('line'), 'emotion': b.get('emotion'), 'action': b.get('action'), 'pose': b.get('pose'),
                            'pause': b.get('pause'), 'sub': b.get('sub', True), 'action_time': ACTION_TIME if (b.get('action') or b.get('pose')) and not b.get('line') else 0})
    return out


def with_ids(sc):
    """the script with every beat's id filled in (for the review page)"""
    for scene in sc.get('scenes') or []:
        for shot in scene.get('shots') or []:
            for i, b in enumerate(shot.get('beats') or []):
                b.setdefault('id', f'{shot["id"]}_b{i + 1}')
    return sc


def narrator_id(sc):
    return sc.get('narrator') or 'narrator'


def speakers(sc):
    return sorted({b['who'] for b in beats(sc) if b['text'] and b['who']})


def actors(sc):
    """roles that must exist as paper characters: everyone who speaks or acts, except the narrator"""
    n = narrator_id(sc)
    return sorted({b['who'] for b in beats(sc) if b['who'] and b['who'] != n})


def estimate(sc, lang, target):
    per_shot, total, nl = {}, 0.0, 0
    for b in beats(sc):
        t = 0.0
        if b['text']:
            n = len(re.findall(r'\w+', b['text']))
            t = n / SYLLABLES_PER_S.get(lang, WORDS_PER_S) + 0.35 + 0.4; nl += 1
        t += b['pause'] or 0
        t += b['action_time']
        per_shot[b['shot']] = per_shot.get(b['shot'], 0) + t
        total += t
    return {'total': total, 'per_shot': per_shot, 'lines': nl, 'shots': len(per_shot), 'target': target}


# ---- cast helpers ---------------------------------------------------------------------------------------------------
def cast_entries(ep):
    data = C.load_yaml(ep.path('03_cast', 'cast.yaml'))
    validate(data, 'cast', 'cast.yaml')
    out = []
    for e in data['cast']:
        e = {'id': e} if isinstance(e, str) else dict(e)
        import studio_characters as SC
        e['path'] = SC.char_path(e['id'], e.get('from'))
        e.setdefault('role', e['id'])
        out.append(e)
    ids = [e['id'] for e in out]
    if len(set(ids)) != len(ids): raise C.StudioError('cast.yaml: a character is listed twice')
    return out


def compile_cast(ep):
    import studio_characters as SC
    specs, contracts = [], []
    for e in cast_entries(ep):
        if not os.path.exists(e['path']):
            raise C.StudioError(f'character "{e["id"]}": {C.rel(e["path"])} does not exist (write it: references/character-yaml.md)')
        spec, con = SC.compile_character(e['path'], e['id'])
        con['role'] = e['role']
        specs.append(spec); contracts.append(con)
    return specs, contracts


# ---- views ----------------------------------------------------------------------------------------------------------
def view_brief(ep):
    return {'brief': ep.brief()}


def view_script(ep):
    sc = ep.script()
    items = {'__meta': {'title': sc.get('title'), 'narrator': narrator_id(sc),
                        'scenes': [[s['id'], s.get('set'), s.get('summary'), [x['id'] for x in s.get('shots') or []]] for s in sc.get('scenes') or []]}}
    for s in sc.get('scenes') or []:
        for shot in s.get('shots') or []:
            items[shot['id']] = shot
    return items


def view_cast(ep):
    import studio_characters as SC
    specs, contracts = compile_cast(ep)
    items = {'__cast': [(c['id'], c['role']) for c in contracts]}
    for s in specs:
        items[s['id']] = {'spec': s, 'custom': [C.file_digest(p) for p in SC.custom_files(s)]}
    return items


LIB_VOICES = os.path.join(C.LIBRARY, 'voices.yaml')


def library_voices():
    return (C.load_yaml(LIB_VOICES) if os.path.exists(LIB_VOICES) else {}) or {}


def role_chars(ep):
    try: return {e['role']: e['id'] for e in cast_entries(ep)}
    except C.StudioError: return {}


def load_voices(ep):
    """the episode's voices.yaml over the library's approved voices (library/voices.yaml: character id -> voice)"""
    v = C.load_yaml(ep.path('04_voice', 'voices.yaml'))
    validate(v, 'voices', 'voices.yaml')
    lib = library_voices()
    sc = ep.script() if os.path.exists(ep.path('02_script', 'script.yaml')) else {'scenes': []}
    roles = dict(v.get('roles') or {})
    rc = role_chars(ep)
    for role in speakers(sc):
        key = rc.get(role, role)
        if role not in roles and key in lib: roles[role] = dict(lib[key])
    v['roles'] = roles
    return v


def save_library_voices(ep):
    """after the voice step is approved: keep each character's voice for later episodes (never overwrites)"""
    v = C.load_yaml(ep.path('04_voice', 'voices.yaml'))
    lib = library_voices()
    rc = role_chars(ep)
    added = []
    for role, s in (v.get('roles') or {}).items():
        key = rc.get(role, role)
        if key not in lib: lib[key] = s; added.append(key)
    if added:
        import yaml
        os.makedirs(C.LIBRARY, exist_ok=True)
        with open(LIB_VOICES, 'w', encoding='utf-8') as f:
            f.write('# Giọng đã duyệt của từng nhân vật (id nhân vật / vai người kể -> giọng). Tập mới tự dùng nếu voices.yaml không khai báo vai đó.\n')
            f.write(yaml.safe_dump(lib, allow_unicode=True, sort_keys=True, default_flow_style=None))
    return added


def view_voice(ep):
    import studio_voice as V
    v = load_voices(ep)
    items = {'__voices': {'provider': v.get('provider', 'edge-tts'), 'gap': v.get('gap', 0.35)}}
    for b in beats(ep.script()):
        if b['text']:
            items[b['id']] = {'who': b['who'], 'text': b['text'], 'sub': b['sub'], 'settings': V.settings_for(v, b)}
        elif b['pause'] or b['action_time']:
            items[b['id']] = {'pause': b['pause'], 'action_time': b['action_time']}
    return items


def film_items(film):
    """a compiled film as reviewable items: one per shot (with the actors' tracks inside it), plus the sets"""
    items = {'__sets': film['sets'], '__score': film.get('score'), '__format': [film['format'], film['fps'], film['duration']]}
    for s in film['shots']:
        acts = [{k: v for k, v in a.items()} for a in film['actors'] if a['scene'] == s['scene']]
        lines = [L for L in film['lines'] if s['t0'] - 1e-6 <= L['start'] < s['t1']]
        items[s['id']] = {'shot': s, 'actors': acts, 'lines': lines}
    return items


def view_block(ep):
    import studio_film as F
    return film_items(F.compile_film(ep, 'board'))


def view_sets(ep):
    import studio_film as F
    film = F.compile_film(ep, 'sets')
    return {sid: s['spec'] for sid, s in film['sets'].items()}


def view_animatic(ep):
    import studio_film as F
    return film_items(F.compile_film(ep, 'animatic'))


def view_render(ep):
    import studio_film as F
    items = film_items(F.compile_film(ep, 'render'))
    items['__formats'] = [ep.brief()['formats'], ep.brief().get('fps', 30)]
    return items


def view_post(ep):
    import studio_film as F
    film = F.compile_film(ep, 'render')
    return {'deliver': load_deliver(ep), 'lines': film['lines'], 'renders': [C.file_digest(p) for p in render_outputs(ep)]}


VIEWS = {'brief': view_brief, 'script': view_script, 'cast': view_cast, 'voice': view_voice,
         'block': view_block, 'sets': view_sets, 'animatic': view_animatic, 'render': view_render, 'post': view_post}


# ---- checks: raise StudioError on errors, return warnings -------------------------------------------------------------
def no_todo(obj, label, path=''):
    """template placeholders left in a file are errors"""
    if isinstance(obj, dict):
        for k, v in obj.items(): no_todo(v, label, f'{path}.{k}' if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj): no_todo(v, label, f'{path}[{i}]')
    elif isinstance(obj, str) and 'TODO' in obj:
        raise C.StudioError(f'{label}: {path} still says "{obj}" (fill in the template)')


def check_brief(ep):
    b = ep.brief()
    no_todo(b, '01_brief/brief.yaml')
    validate(b, 'brief', '01_brief/brief.yaml')
    w = []
    if not b.get('palette'): w.append('chưa có palette: màu nên lấy từ chính câu chuyện (references/craft.md mục 2)')
    if sum(1 for f in b['formats'] if f.get('primary')) > 1: w.append('nhiều hơn một định dạng primary')
    for r in b.get('references') or []:
        if not any(os.path.exists(q) for q in (ep.path(r['path']), os.path.join(C.ROOT, r['path']))):
            w.append(f'ảnh tham khảo không tồn tại: {r["path"]} (đường dẫn tính từ thư mục tập hoặc gốc dự án)')
    d = b.get('design') or {}
    if not d: w.append('chưa có design: hướng thiết kế người dùng chọn (phong cách, nhân vật, bối cảnh) sẽ được hỏi / chốt ở bước cast và ghi lại đây')
    if d.get('style'):
        import studio_kits as K
        if d['style'] not in K.load_styles(): w.append(f'design.style "{d["style"]}" không có trong presets/styles.yaml ({", ".join(K.load_styles())})')
    for r in d.get('references') or []:
        if not any(os.path.exists(q) for q in (ep.path(r), os.path.join(C.ROOT, r))): w.append(f'design.references: không có {r}')
    return w


def check_script(ep):
    sc = ep.script()
    validate(sc, 'script', '02_script/script.yaml')
    no_todo(sc, '02_script/script.yaml')
    errs, w = [], []
    seen = {}
    for kind, ids in (('scene', [s['id'] for s in sc['scenes']]), ('shot', [x['id'] for s in sc['scenes'] for x in s['shots']]), ('beat', [b['id'] for b in beats(sc)])):
        for i in ids:
            if i in seen: errs.append(f'id "{i}" is used twice ({seen[i]} and {kind})')
            seen[i] = kind
    for b in beats(sc):
        if not (b['text'] or b['action'] or b['pose'] or b['pause'] is not None):
            errs.append(f'beat {b["id"]}: needs line, action, pose or pause')
        if (b['text'] or b['action'] or b['pose']) and not b['who']:
            errs.append(f'beat {b["id"]}: line / action / pose needs who')
        n = len(re.findall(r'\w+', b['text'] or ''))
        if n > 28:
            w.append(f'beat {b["id"]}: câu dài ({n} từ); storybook đọc tốt nhất 8-16 từ một câu')
    if errs: raise C.StudioError('script.yaml:\n  ' + '\n  '.join(errs))
    br = ep.brief()
    est = estimate(sc, br.get('language', 'vi'), br['duration_target'])
    if abs(est['total'] - est['target']) > 0.35 * est['target']:
        w.append(f'ước lượng {est["total"]:.0f} s, lệch nhiều so với mục tiêu {est["target"]} s')
    if os.path.exists(ep.path('03_cast', 'cast.yaml')):
        try:
            roles = {e['role'] for e in cast_entries(ep)}
            miss = [a for a in actors(sc) if a not in roles]
            if miss: w.append(f'vai chưa có trong cast.yaml: {", ".join(miss)}')
        except C.StudioError:
            pass
    return w


def check_cast(ep):
    specs, contracts = compile_cast(ep)
    sc = ep.script()
    roles = {c['role']: c for c in contracts}
    miss = [a for a in actors(sc) if a not in roles]
    if miss: raise C.StudioError(f'the script has roles without a character: {", ".join(miss)} (add them to 03_cast/cast.yaml; the narrator "{narrator_id(sc)}" needs none)')
    w = [f'nhân vật {c["id"]} không xuất hiện trong kịch bản' for c in contracts if c['role'] not in actors(sc)]
    for b in beats(sc):
        if b['pose'] and b['who'] in roles and b['pose'] not in roles[b['who']]['poses'] + roles[b['who']]['motions']:
            w.append(f'beat {b["id"]}: {b["who"]} chưa có tư thế "{b["pose"]}" (có: {", ".join(roles[b["who"]]["poses"])})')
    # design: the actions the script asks for, the brief's direction, the craft checks (with the brief's ground)
    from studio_film import VERBS
    from studio_lint import lint_actions, lint_character
    import studio_kits as K
    br = ep.brief(); bd = br.get('design') or {}
    ground = (br.get('palette') or {}).get('ground')
    acts = {}
    for b in beats(sc):
        if b['action'] and b['who'] in roles: acts.setdefault(b['who'], []).append(b['action'])
    for who, al in acts.items(): w += lint_actions(who, al, roles[who], VERBS)
    for c in contracts:
        if bd.get('style') and c.get('style') and c['style'] != bd['style']:
            w.append(f'{c["id"]}: style "{c["style"]}" but the brief\'s design style is "{bd["style"]}" (a deliberate exception? note it in its design.keep)')
        w += [x for x in c.get('design_warnings') or [] if 'too close to the sheet' not in x]
    if ground:
        for e in cast_entries(ep):
            raw = C.load_yaml(e['path'])
            st = K.resolve_style(raw['style'], e['id']) if raw.get('style') else None
            spec = next(sp for sp in specs if sp['id'] == raw['id'])
            w += [x for x in lint_character(raw, spec, st, ground) if "brief's ground" in x]
    return w


def check_voice(ep):
    import studio_voice as V
    no_todo(C.load_yaml(ep.path('04_voice', 'voices.yaml')), '04_voice/voices.yaml')
    v = load_voices(ep)
    V.provider(v)
    lang = ep.brief().get('language', '')
    sc = ep.script()
    roles = v.get('roles') or {}
    w = []
    miss = [s for s in speakers(sc) if s not in roles]
    if miss and not (v.get('default') or {}).get('voice'):
        raise C.StudioError(f'voices.yaml: no voice for {", ".join(miss)} and no default.voice (./studio voices --lang {lang or "<lang>"})')
    if miss: w.append(f'vai dùng giọng mặc định (chưa có trong roles hay library/voices.yaml): {", ".join(miss)}')
    for who, st in list((v.get('roles') or {}).items()):
        if st.get('voice') and lang and not st['voice'].lower().startswith(lang.lower().split('-')[0] + '-'):
            w.append(f'vai {who}: giọng {st["voice"]} không thuộc ngôn ngữ "{lang}" của brief')
    own = (C.load_yaml(ep.path('04_voice', 'voices.yaml')).get('roles') or {})
    from_lib = [s for s in speakers(sc) if s in roles and s not in own]
    if from_lib: w.append(f'giọng lấy từ library/voices.yaml: {", ".join(from_lib)}')
    sig = {}
    for r, s in roles.items():
        k = (s.get('voice'), s.get('rate', '+0%'), s.get('pitch', '+0Hz'))
        if k in sig: w.append(f'vai {r} và {sig[k]} có giọng giống hệt nhau')
        sig[k] = r
    return w


CHECKS = {'brief': check_brief, 'script': check_script, 'cast': check_cast, 'voice': check_voice}


# ---- builds: write outputs + review page; return (warnings, outputs) --------------------------------------------------
def build_brief(ep, opts):
    w = check_brief(ep)
    return w, [R.brief(ep, ep.brief(), w)]


def build_script(ep, opts):
    w = check_script(ep)
    br = ep.brief()
    sc = ep.script()
    est = estimate(sc, br.get('language', 'vi'), br['duration_target'])
    print(f'  {est["shots"]} shots, {est["lines"]} lines, ~{est["total"]:.0f} s (target {est["target"]} s)')
    return w, [R.script(ep, with_ids(sc), est, w)]


def build_cast(ep, opts):
    import studio_characters as SC
    w = check_cast(ep)
    specs, contracts = compile_cast(ep)
    bdir = ep.path('03_cast', 'build')
    cdir = ep.path('03_cast', 'contracts')
    if os.path.isdir(cdir): shutil.rmtree(cdir)
    for c in contracts: C.save_json(os.path.join(cdir, f'{c["id"]}.json'), c)
    title = (ep.brief().get('title') or ep.id) + ' · nhân vật'
    page = SC.write_sheet_page(bdir, specs, title)
    out_dir = ep.path('03_cast', 'sheet')
    if os.path.isdir(out_dir): shutil.rmtree(out_dir)
    if opts.get('no_render'):
        print('  --no-render: sheet not rendered')
    else:
        print(f'  rendering the character sheet ({len(specs)} characters)...')
        log = SC.render_sheet(page, out_dir, title)
        for ln in log.splitlines():
            if 'PAGE ERROR' in ln or 'warn' in ln.lower(): w.append(ln.strip())
    sheet = os.path.join(out_dir, 'character_sheet.png')
    gifs = sorted(glob.glob(os.path.join(out_dir, '*.gif')))
    rel = lambda p: os.path.relpath(p, ep.path('review'))
    review = R.cast(ep, contracts, rel(sheet) if os.path.exists(sheet) else None, [rel(g) for g in gifs], w)
    return w, [review, sheet] + gifs + [os.path.join(cdir, f'{c["id"]}.json') for c in contracts]


def build_voice(ep, opts):
    import studio_voice as V
    w = check_voice(ep)
    v = load_voices(ep)
    sc = ep.script()
    lines = beats(sc)
    auditions = C.load_json(ep.path('04_voice', 'auditions', 'auditions.json'))
    if opts.get('audition'):
        print('  auditions...')
        auditions = V.build_auditions(ep, lines, v, speakers(sc))
        if not auditions: w.append('voices.yaml chưa có audition.candidates')
        R.voice(ep, None, auditions, w)
        return w, [ep.path('review', 'voice.html')], True      # an audition does not make the step reviewable
    timing = V.build_lines(ep, lines, v)
    w += timing.get('warnings', [])
    tgt = ep.brief().get('duration_target')
    if tgt and abs(timing['provisional_total'] - tgt) > 0.35 * tgt:
        w.append(f'thoại liền mạch dài ~{timing["provisional_total"]:.0f} s, lệch nhiều so với mục tiêu {tgt} s')
    review = R.voice(ep, timing, auditions, w, tgt)
    return w, [review, ep.path('04_voice', 'timing.json'), ep.path('04_voice', 'preview.mp3')]


BUILDS = {'brief': build_brief, 'script': build_script, 'cast': build_cast, 'voice': build_voice}


# ---- steps 5-9 ------------------------------------------------------------------------------------------------------
def load_deliver(ep):
    p = ep.path('09_post', 'deliver.yaml')
    d = C.load_yaml(p) if os.path.exists(p) else {}
    validate(d, 'deliver', '09_post/deliver.yaml')
    return d


def primary_format(ep):
    fs = ep.brief()['formats']
    return next((f for f in fs if f.get('primary')), fs[0])


def render_outputs(ep):
    out = []
    for f in ep.brief()['formats']:
        p = ep.path('08_render', f'film_{f["aspect"].replace(":", "x")}.mp4')
        if os.path.exists(p): out.append(p)
    return out


def still_times(film):
    return [(s['id'], round(max(s['t0'] + 0.6 * (s['t1'] - s['t0']), 2.6 if s['t0'] < 0.1 else s['t0'] + 0.4), 2)) for s in film['shots']]


def board(ep, stage, step, title):
    """stills of every shot (stage board: greybox; sets: real sets) -> contact sheet + review page"""
    import studio_film as F
    film = F.compile_film(ep, stage)
    bdir = ep.path(C.STEP[step]['folder'], 'build')
    page = F.write_film_page(bdir, film)
    out = ep.path(C.STEP[step]['folder'], 'board')
    if os.path.isdir(out): shutil.rmtree(out)
    shots = [f'{sid}:time={t},10' for sid, t in still_times(film)]
    print(f'  rendering {len(shots)} stills ({stage})...')
    log = F.capture(page, out, shots, F.size_for(film['format'], 540))
    sheet = F.contact_sheet(film, out, os.path.join(out, 'storyboard.png'), f'{film["title"]} · {title}')
    return film, page, out, sheet, log


def check_block(ep):
    import studio_film as F
    return F.check_block(ep)


def build_block(ep, opts):
    w = check_block(ep)
    film, page, out, sheet, log = board(ep, 'board', 'block', 'storyboard (greybox)')
    review = R.film_board(ep, 'block', 'Dàn cảnh · storyboard', film, sheet, out, w)
    return w, [review, sheet, page]


def check_sets(ep):
    import studio_film as F, studio_sets as SS
    sets = F.set_contracts(ep)
    used = {s.get('set') for s in ep.script()['scenes']}
    w = []
    for sid in sorted(used):
        spec = F.library_set(sid)
        SS.check_against(spec, sets[sid])
        if not any(e['type'] in ('strip',) for e in spec['elements']): w.append(f'set {sid}: chưa có dải tiền cảnh (strip): bối cảnh dễ trông phẳng')
    return w


def build_sets(ep, opts):
    w = check_sets(ep)
    film, page, out, sheet, log = board(ep, 'sets', 'sets', 'bối cảnh thật')
    review = R.film_board(ep, 'sets', 'Bối cảnh', film, sheet, out, w)
    return w, [review, sheet, page]


def check_animatic(ep):
    import studio_film as F
    film = F.compile_film(ep, 'animatic')
    return film['warnings']


def film_video(ep, stage, step, size, fps, name):
    import studio_film as F
    film = F.compile_film(ep, stage)
    bdir = ep.path(C.STEP[step]['folder'], 'build')
    page = F.write_film_page(bdir, film)
    print(f'  rendering {film["duration"]:.1f} s at {size}, {fps} fps ({stage})...')
    log = F.capture(page, bdir, [f'{name}:timeline={film["duration"]},{fps}'], size, ['--audio', '--verify-frames', '4'])
    raw = os.path.join(bdir, f'{name}.mp4')
    if not os.path.exists(raw): raise C.StudioError(f'capture wrote no {name}.mp4:\n{log[-2000:]}')
    for ln in log.splitlines():
        if '->' in ln or 'ERROR' in ln: print('  ' + ln.strip())
    return film, raw, log


def build_animatic(ep, opts):
    import studio_film as F, studio_post as PO
    w = check_animatic(ep)
    film, raw, log = film_video(ep, 'animatic', 'animatic', F.size_for(primary_format(ep), 480), 12, 'animatic_raw')
    out = ep.path('07_animatic', 'animatic.mp4')
    res = PO.mix(raw, film['lines'], out, subs=True, crf=24)
    print(f'  -> {C.rel(out)}  ({res["size"]}, {res["duration"]:.1f} s, {res["voiced"]} voiced lines)')
    review = R.film_video(ep, 'animatic', 'Animatic', film, [('animatic', os.path.relpath(out, ep.path('review')))], w,
                          stills=os.path.relpath(os.path.join(ep.path('07_animatic', 'build'), 'animatic_raw_verify'), ep.path('review')))
    return w, [review, out]


def check_render(ep):
    import studio_film as F
    return F.compile_film(ep, 'render')['warnings']


def build_render(ep, opts):
    import studio_film as F
    w = check_render(ep)
    br = ep.brief()
    vids = []
    for f in br['formats']:
        name = f'film_{f["aspect"].replace(":", "x")}'
        film, raw, log = film_video(ep, 'render', 'render', F.size_for(f), br.get('fps', 30), name)
        dst = ep.path('08_render', f'{name}.mp4'); shutil.move(raw, dst)
        vids.append((f'{f["aspect"]} ({f.get("size", "")})', os.path.relpath(dst, ep.path('review'))))
    review = R.film_video(ep, 'render', 'Render (hình + tiếng giấy + nhạc, chưa có thoại)', film, vids, w)
    return w, [review] + render_outputs(ep)


def check_post(ep):
    load_deliver(ep)
    if not render_outputs(ep): raise C.StudioError('no rendered video in 08_render/: build the render step first')
    return []


def build_post(ep, opts):
    import studio_film as F, studio_post as PO
    w = check_post(ep)
    d = load_deliver(ep)
    film = F.compile_film(ep, 'render')
    odir = ep.path('09_post', 'out'); os.makedirs(odir, exist_ok=True)
    vids = []
    for src in render_outputs(ep):
        tag = os.path.basename(src)[5:-4]
        out = os.path.join(odir, f'{ep.id}_{tag}.mp4')
        res = PO.mix(src, film['lines'], out, subs=d.get('subtitles', True), font=d.get('font', 'Noto Sans'), size=d.get('size', 54), lufs=d.get('lufs', -16),
                     duck=d.get('duck', 0.25), bed=d.get('bed', 14.0), crf=d.get('crf', 20))
        lu = PO.loudness(out)
        print(f'  -> {C.rel(out)}  ({res["size"]}, {res["duration"]:.1f} s, {res["voiced"]} voiced lines, {lu} LUFS)')
        if lu is not None and abs(lu - d.get('lufs', -16)) > 2: w.append(f'{os.path.basename(out)}: {lu} LUFS (mục tiêu {d.get("lufs", -16)})')
        vids.append((tag.replace('x', ':'), os.path.relpath(out, ep.path('review'))))
    if d.get('srt', True): PO.write_srt(film['lines'], os.path.join(odir, f'{ep.id}.srt'))
    review = R.film_video(ep, 'post', 'Bản cuối', film, vids, w)
    return w, [review] + [os.path.join(odir, f) for f in sorted(os.listdir(odir))]


CHECKS.update({'block': check_block, 'sets': check_sets, 'animatic': check_animatic, 'render': check_render, 'post': check_post})
BUILDS.update({'block': build_block, 'sets': build_sets, 'animatic': build_animatic, 'render': build_render, 'post': build_post})
