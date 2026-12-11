"""Compile an episode into film.json: the whole film as data on one clock, read by engine/film.js.

The same compiler serves three stages:
    board     greybox sets, poses only (no blinks / talk / breathing), one still per shot   (step 5)
    animatic  real sets, every automatic acting layer, temp music, 480p / 12 fps             (step 7)
    render    the same at full size and frame rate, life on                                  (step 8)

Time is laid out from the voice (04_voice/timing.json): a line starts, it lasts its real duration, the next beat
follows after `gap`; actions take ACTION_TIME; pauses their length. Shots start where their first beat starts.
"""
import copy, json, math, os, random, subprocess

import studio_core as C
import studio_steps as S
from studio_validate import validate

# starting values (blocking.yaml defaults.timing / defaults.framing / defaults.camera override them per episode)
TIMING = {'intro': 2.2, 'shot_lead': 0.25, 'min_shot': 2.0, 'tail': 1.4, 'walk_speed': 0.55, 'action_time': 0.8}
FRAMING = {'wide': 0.36, 'medium': 0.52, 'two_shot': 0.5, 'close': 0.62, 'min_lead': 0.22, 'set_fill': 0.8, 'floor': 0.18}
CAMERA = {'pitch': 8, 'fov': 26}
VERBS = ('hop', 'startle', 'nod', 'shake', 'look_up', 'look_down', 'look_left', 'look_right', 'look_center', 'face_left', 'face_right')


# ---- inputs ---------------------------------------------------------------------------------------------------------
def set_contracts(ep):
    d = ep.path('05_block', 'sets')
    out = {}
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith('.set.yaml'):
                c = C.load_yaml(os.path.join(d, f))
                validate(c, 'set_contract', f'05_block/sets/{f}')
                if f != f'{c["id"]}.set.yaml': raise C.StudioError(f'05_block/sets/{f}: id is "{c["id"]}" (file must be {c["id"]}.set.yaml)')
                c.setdefault('back', -6); c.setdefault('front', 6); c.setdefault('height', 20)
                out[c['id']] = c
    return out


def load_blocking(ep):
    p = ep.path('05_block', 'blocking.yaml')
    b = C.load_yaml(p)
    validate(b, 'blocking', '05_block/blocking.yaml')
    return b


def load_optional(ep, rel, schema):
    p = ep.path(*rel.split('/'))
    if not os.path.exists(p): return {}
    d = C.load_yaml(p)
    validate(d, schema, rel)
    return d


def library_set(sid):
    import studio_sets
    p = os.path.join(C.LIBRARY, 'sets', f'{sid}.yaml')
    if not os.path.exists(p): raise C.StudioError(f'set "{sid}": library/sets/{sid}.yaml does not exist (step 6 writes it)')
    return studio_sets.compile_set(p)


# ---- checks shared by block / animatic ------------------------------------------------------------------------------
def check_block(ep):
    sc = ep.script()
    sets = set_contracts(ep)
    bl = load_blocking(ep)
    roles = {c['role']: c for c in S.compile_cast(ep)[1]}
    errs, warns = [], []
    scene_of = {}
    for scene in sc['scenes']:
        if not scene.get('set'): errs.append(f'script scene {scene["id"]} has no set')
        elif scene['set'] not in sets: errs.append(f'scene {scene["id"]}: set "{scene["set"]}" has no contract 05_block/sets/{scene["set"]}.set.yaml')
        for sh in scene['shots']: scene_of[sh['id']] = scene
    for sid, shot in (bl.get('shots') or {}).items():
        if sid not in scene_of: errs.append(f'blocking: shot "{sid}" is not in the script'); continue
        st = sets.get(scene_of[sid].get('set'))
        for role, pl in (shot.get('cast') or {}).items():
            if role not in roles: errs.append(f'blocking {sid}: "{role}" is not in the cast')
            if st and pl.get('at') and pl['at'] not in st['marks']: errs.append(f'blocking {sid}: {role} at "{pl["at"]}": no such mark in set {st["id"]} ({", ".join(st["marks"])})')
            if pl.get('pose') and role in roles and pl['pose'] not in roles[role]['poses'] + roles[role]['motions']:
                errs.append(f'blocking {sid}: {role} has no pose "{pl["pose"]}"')
        cam = shot.get('camera') or {}
        on = cam.get('on'); on = [on] if isinstance(on, str) else (on or [])
        for r in on + ([cam['focus']] if cam.get('focus') else []):
            if r not in roles: errs.append(f'blocking {sid}: camera names "{r}", not in the cast')
    if errs: raise C.StudioError('blocking:\n  ' + '\n  '.join(errs))
    # every actor who speaks or acts must be placed in its scene before its beat
    film = compile_film(ep, 'board', check_only=True)
    warns += film['warnings']
    return warns


# ---- the score ------------------------------------------------------------------------------------------------------
KEYS = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'Ab': 8, 'A': 9, 'Bb': 10, 'B': 11}
MOODS = {  # bpm, minor, progression (scale degrees), melody density
    'calm': (80, False, [1, 6, 4, 5], 2), 'warm': (76, False, [1, 4, 6, 5], 2), 'playful': (100, False, [1, 5, 6, 4], 3),
    'sad': (68, True, [1, 6, 3, 7], 2), 'tense': (88, True, [1, 6, 7, 5], 3),
}


def compose(score, duration, beat_times):
    if score.get('off'): return None
    mood = score.get('mood', 'calm')
    bpm0, minor, prog, dens = MOODS[mood]
    bpm = score.get('bpm', bpm0)
    root = 48 + KEYS[score.get('key', 'F')]
    steps = [0, 2, 3, 5, 7, 8, 10] if minor else [0, 2, 4, 5, 7, 9, 11]
    rnd = random.Random(score.get('seed', 5))
    bars = score.get('bars')
    if not bars:
        bars = []
        for rep in range(2):
            for deg in prog:
                i = deg - 1
                tri = [steps[i % 7] + 12 * (i // 7), steps[(i + 2) % 7] + 12 * ((i + 2) // 7), steps[(i + 4) % 7] + 12 * ((i + 4) // 7)]
                chord = [root - 12 + tri[0], root + tri[0], root + tri[1], root + tri[2]]
                mel_pool = [root + 12 + t for t in tri] + [root + 12 + steps[(i + 1) % 7]]
                beats = sorted(rnd.sample([0, 1, 1.5, 2, 3, 3.5], dens + rep % 2))
                bars.append({'beats': 4, 'chord': chord, 'melody': [[b, rnd.choice(mel_pool)] for b in beats]})
    bells = [{'t': beat_times[b['beat']], 'midi': b.get('note', root + 29), 'vel': 0.06, 'dur': 1.8} for b in score.get('bells') or [] if b['beat'] in beat_times]
    return {'bpm': bpm, 'gain': score.get('gain', 0.5), 'wet': 0.36, 'reverbDuration': 2.8, 'seed': score.get('seed', 5), 'startOffset': 0.05,
            'bars': bars, 'flourishes': [{'t': 1.0, 'notes': [root + 12 + s for s in (steps[0], steps[2], steps[4])] + [root + 24], 'step': 0.1, 'vel': 0.1}], 'bells': bells}


# ---- the compiler ---------------------------------------------------------------------------------------------------
def compile_film(ep, stage, check_only=False):
    br, sc = ep.brief(), ep.script()
    timing = C.load_json(ep.path('04_voice', 'timing.json'))
    if not timing: raise C.StudioError('04_voice/timing.json is missing: build the voice step first')
    tl = {L['id']: L for L in timing['lines']}
    gap = timing.get('gap', 0.35)
    sets = set_contracts(ep)
    bl = load_blocking(ep)
    specs, contracts = S.compile_cast(ep)
    by_role = {c['role']: (s, c) for s, c in zip(specs, contracts)}
    narrator = S.narrator_id(sc)
    moving = stage in ('animatic', 'render')
    acting = load_optional(ep, '07_animatic/acting.yaml', 'acting') if moving else {}
    score_src = load_optional(ep, '07_animatic/score.yaml', 'score') if moving else {'off': True}
    warns = []
    actors, shots, lines, speaking, beat_times = {}, [], [], [], {}
    dfl = bl.get('defaults') or {}
    defaults_cam = dfl.get('camera') or {}
    TM = dict(TIMING, **(dfl.get('timing') or {}))
    INTRO, SHOT_LEAD, MIN_SHOT, TAIL, WALK_SPEED, ACTION_TIME = TM['intro'], TM['shot_lead'], TM['min_shot'], TM['tail'], TM['walk_speed'], TM['action_time']
    t = INTRO

    def actor(role, scene):
        key = f'{role}@{scene["id"]}'
        if key not in actors:
            spec, con = by_role[role]
            actors[key] = {'key': key, 'role': role, 'char': spec['id'], 'scene': scene['id'], 'set': scene['set'], 'height': con['height'], 'width': con['width'],
                           'mount': con.get('mount', 'stand'), 'y0': con.get('y0', 0), 'y1': con.get('y1', con['height']),
                           'eye_r': (spec.get('eyes') or {}).get('r', 0.3), 'has_head': 'head' in con['parts'], 'has_eyes': bool(con['eyes']), 'has_mouth': bool(con['mouth']),
                           'path': [], 'poses': [], 'talk': [], 'turns': [], 'hops': [], 'rot': {}, 'move': {}, 'lean': [], 'look': [], 'on': [], 'poses_known': con['poses'] + con['motions']}
        return actors[key]

    def place(a, tt, mark, mode='step'):
        """mark: [x, z] on the floor or [x, z, y] in the air; path keys are [t, x, z, mode, y]"""
        y = mark[2] if len(mark) > 2 else 0
        if a['mount'] == 'stand' and y > 0.05:
            warns.append(f'{a["role"]} stands on the floor (mount: stand) but mark {mark} is {y} up: it is placed on the floor')
            y = 0
        a['path'].append([round(tt, 3), mark[0], mark[1], mode, y])

    def pos_at(a, tt):
        x, z = None, None
        for k in a['path']:
            if k[0] <= tt + 1e-6: x, z = k[1], k[2]
        return x, z

    def y_at(a, tt):
        y = 0
        for k in a['path']:
            if k[0] <= tt + 1e-6: y = k[4]
        return y

    def do_verb(a, verb, tt, st):
        """an action word -> tracks; returns the seconds it takes on the timeline"""
        h = a['height']
        if verb in a['poses_known'] and verb not in VERBS:      # verbs win over a pose of the same name
            a['poses'].append([round(tt, 3), verb, 0.3]); return 0
        if verb == 'hop': a['hops'].append([round(tt, 3), round(0.1 * h, 3), 0.36]); return 0
        if verb == 'startle':
            a['hops'].append([round(tt, 3), round(0.14 * h, 3), 0.34])
            if 'surprised' in a['poses_known']: a['poses'].append([round(tt, 3), 'surprised', 0.15])
            return 0
        if verb in ('nod', 'shake'):
            if not a['has_head']: warns.append(f'{a["role"]}: "{verb}" needs a head part'); return 0
            keys = [[0, 0], [0.15, -6], [0.35, 0]] if verb == 'nod' else [[0, 0], [0.12, 6], [0.24, -6], [0.36, 5], [0.48, 0]]
            a['rot'].setdefault('head', []).extend([[round(tt + k, 3), v] for k, v in keys]); return 0
        if verb.startswith('look_'):
            if not a['has_eyes']: return 0
            r = a['eye_r'] * 0.28
            d = {'look_up': [0, r], 'look_down': [0, -r], 'look_left': [-r, 0], 'look_right': [r, 0], 'look_center': [0, 0]}.get(verb)
            if verb.startswith('look_at:'):
                other = next((b for b in actors.values() if b['role'] == verb.split(':', 1)[1] and b['scene'] == a['scene']), None)
                if not other: warns.append(f'{a["role"]}: look_at target "{verb}" is not on stage'); return 0
                ox, _ = pos_at(other, tt); sx, _ = pos_at(a, tt)
                d = [r if (ox or 0) > (sx or 0) else -r, 0]
            if d is None: warns.append(f'{a["role"]}: unknown action "{verb}"'); return 0
            a['look'].append([round(tt, 3), d, 'explicit']); return 0
        if verb in ('face_left', 'face_right'):
            a['turns'].append([round(tt, 3), -1 if verb == 'face_left' else 1]); return 0
        if verb.startswith(('walk_to:', 'move_to:', 'fly_to:')):    # walk_to plays the walk motion; move_to / fly_to glide
            mark = verb.split(':', 1)[1]
            if mark not in st['marks']: warns.append(f'{a["role"]}: walk_to "{mark}": no such mark in set {st["id"]}'); return 0
            x0, z0 = pos_at(a, tt); y0 = y_at(a, tt); tgt = st['marks'][mark]
            x1, z1 = tgt[0], tgt[1]
            if x0 is None: place(a, tt, tgt); return 0
            y1 = tgt[2] if len(tgt) > 2 else 0
            dur = max(0.8, math.hypot(x1 - x0, z1 - z0, y1 - y0) / (WALK_SPEED * a['height']))
            if a['mount'] == 'stand': a['turns'].append([round(tt, 3), 1 if x1 >= x0 else -1])
            place(a, tt, [x0, z0, y0], 'step'); place(a, tt + dur, tgt, 'smooth')
            prev = next((p[1] for p in reversed(a['poses']) if p[0] <= tt), 'neutral')
            if verb.startswith('walk_to:') and 'walk' in a['poses_known']:
                a['poses'].append([round(tt, 3), 'walk', 0.2]); a['poses'].append([round(tt + dur, 3), prev if prev != 'walk' else 'neutral', 0.25])
            return dur
        warns.append(f'{a["role"]}: unknown action "{verb}" (verbs: {", ".join(VERBS)}, look_at:<role>, walk_to:<mark>, move_to:<mark>, fly_to:<mark>, or a pose name)')
        return 0

    first_shot = True
    scene_spans = []
    for scene in sc['scenes']:
        st = sets.get(scene.get('set'))
        if not st: raise C.StudioError(f'scene {scene["id"]}: set "{scene.get("set")}" has no contract (05_block/sets/)')
        scene_t0 = 0.0 if first_shot else t
        on_stage = {}                                  # role -> actor dict
        for shot in scene['shots']:
            shot_t0 = t if not first_shot else 0.0     # the shot owns its lead: cuts and scene changes coincide
            if not first_shot: t += SHOT_LEAD
            b = (bl.get('shots') or {}).get(shot['id'], {})
            for role in b.get('exit') or []:
                if role in on_stage:
                    on_stage[role]['on'].append([round(shot_t0, 3), False]); del on_stage[role]
            for role, pl in (b.get('cast') or {}).items():
                a = actor(role, scene)
                if role not in on_stage:
                    a['on'].append([round(shot_t0, 3), True]); on_stage[role] = a
                if pl.get('at'): place(a, shot_t0, st['marks'][pl['at']])
                elif not a['path']: place(a, shot_t0, [0, 0]); warns.append(f'{shot["id"]}: {role} has no mark (at); placed at x = 0')
                if pl.get('pose'): a['poses'].append([round(shot_t0, 3), pl['pose'], 0])
                if pl.get('face'): a['turns'].append([round(shot_t0, 3), -1 if pl['face'] == 'left' else 1])
            speakers = []
            for bt in S.beats({'scenes': [{'id': scene['id'], 'shots': [shot]}]}):
                beat_times[bt['id']] = round(t, 3)
                who = bt['who']
                a = on_stage.get(who) if who else None
                if who and who != narrator and not a and (bt['text'] or bt['action'] or bt['pose']):
                    warns.append(f'{bt["id"]}: {who} is not on stage in {shot["id"]} (place it in blocking.yaml)')
                adv = 0.0
                if bt['pose'] and a:
                    if bt['pose'] in a['poses_known']: a['poses'].append([round(t, 3), bt['pose'], 0.3])
                    else: warns.append(f'{bt["id"]}: {who} has no pose "{bt["pose"]}"')
                if bt['action'] and a:
                    adv = max(adv, do_verb(a, bt['action'], t, st))
                for ex in acting.get(bt['id'], []):
                    ea = on_stage.get(ex['who'])
                    if not ea: warns.append(f'acting {bt["id"]}: {ex["who"]} is not on stage'); continue
                    t1 = t + ex.get('delay', 0)
                    if ex.get('do'): adv = max(adv, do_verb(ea, ex['do'], t1, st))
                    if ex.get('pose'): ea['poses'].append([round(t1, 3), ex['pose'], ex.get('blend', 0.3)])
                    for part, keys in (ex.get('rot') or {}).items(): ea['rot'].setdefault(part, []).extend([[round(t1 + k[0], 3), k[1]] for k in keys])
                    for part, keys in (ex.get('move') or {}).items(): ea['move'].setdefault(part, []).extend([[round(t1 + k[0], 3), k[1]] for k in keys])
                    if ex.get('hop'): ea['hops'].append([round(t1, 3), ex['hop'][0], ex['hop'][1]])
                    if ex.get('lean'): ea['lean'].extend([[round(t1 + k[0], 3), k[1]] for k in ex['lean']])
                if bt['text']:
                    L = tl.get(bt['id'])
                    if not L: raise C.StudioError(f'{bt["id"]}: no voice in timing.json (rebuild the voice step)')
                    lines.append({'id': bt['id'], 'who': who, 'start': round(t, 3), 'end': round(t + L['duration'], 3), 'file': C.rel(ep.path('04_voice', L['file'])),
                                  'text': bt['text'], 'sub': bt['sub'], 'speech': [round(t + L['speech'][0], 3), round(t + L['speech'][1], 3)]})
                    if a:
                        a['talk'] += [[round(t + s0, 3), round(t + s1, 3)] for s0, s1 in L['spans']]
                        speaking.append([round(t + L['speech'][0], 3), round(t + L['speech'][1], 3), a['key']])
                        speakers.append(a['key'])
                    adv = max(adv, L['duration'] + gap)
                if bt['pause']: adv = max(adv, bt['pause'])
                if not bt['text'] and (bt['action'] or bt['pose']) and not bt['pause']: adv = max(adv, ACTION_TIME)
                t += adv
            t = max(t, shot_t0 + MIN_SHOT)
            cam = dict(defaults_cam); cam.update(b.get('camera') or {})
            cam.setdefault('preset', 'medium' if speakers else 'wide')
            cam.setdefault('move', 'push_in')
            on = cam.get('on'); on = [on] if isinstance(on, str) else list(on or [])
            on_keys = [on_stage[r]['key'] for r in on if r in on_stage]
            if not on_keys:
                if cam['preset'] == 'wide': on_keys = [a['key'] for a in on_stage.values()]
                elif cam['preset'] == 'two_shot': on_keys = (list(dict.fromkeys(speakers)) + [a['key'] for a in on_stage.values()])[:2]
                else: on_keys = (speakers or [a['key'] for a in on_stage.values()])[:1]
                on_keys = list(dict.fromkeys(on_keys))
            focus = on_stage[cam['focus']]['key'] if cam.get('focus') in on_stage else (speakers[0] if speakers else (on_keys[0] if on_keys else None))
            shots.append({'id': shot['id'], 'scene': scene['id'], 'set': scene['set'], 't0': round(shot_t0, 3), 't1': round(t, 3),
                          'preset': cam['preset'], 'move': cam['move'], 'on': on_keys, 'focus': focus, 'desc': shot.get('desc', ''),
                          'pitch': cam.get('pitch', CAMERA['pitch']), 'fov': cam.get('fov', CAMERA['fov']),
                          'first_line': next((L['text'] for L in lines if L['start'] >= shot_t0 - 1e-6 and L['start'] < t), '')})
            first_shot = False
        for a in on_stage.values(): a['on'].append([round(t, 3), False])
        scene_spans.append({'id': scene['id'], 'set': scene['set'], 't0': round(scene_t0, 3), 't1': round(t, 3)})
    duration = round(t + TAIL, 2)
    scene_spans[-1]['t1'] = duration
    for a in actors.values():                      # the last scene's actors stay through the tail
        if a['scene'] == scene_spans[-1]['id'] and a['on'] and a['on'][-1] == [round(t, 3), False]:
            a['on'][-1][0] = duration
    # listeners look at whoever speaks (only where no explicit look is near)
    for s0, s1, key in speaking:
        sp = actors[key]
        for a in actors.values():
            if a is sp or a['scene'] != sp['scene'] or not a['has_eyes']: continue
            if any(abs(k[0] - s0) < 1.2 for k in a['look'] if k[2] == 'explicit'): continue
            ax, _ = pos_at(a, s0); sx, _ = pos_at(sp, s0)
            if ax is None or sx is None: continue
            r = a['eye_r'] * 0.22
            a['look'].append([round(s0 + 0.25, 3), [r if sx > ax else -r, 0], 'listen'])
            a['look'].append([round(s1 + 0.6, 3), [0, 0], 'listen'])
    for a in actors.values():
        for k in ('poses', 'turns', 'hops', 'look', 'lean'): a[k].sort(key=lambda x: x[0])
        for k in ('rot', 'move'):
            for part in a[k]: a[k][part].sort(key=lambda x: x[0])
        a['path'].sort(key=lambda x: x[0])
    if check_only:
        return {'warnings': warns}

    fmt = next((f for f in br['formats'] if f.get('primary')), br['formats'][0])
    real = stage != 'board'
    film = {
        'episode': ep.id, 'title': br['title'], 'stage': stage, 'duration': duration, 'fps': br.get('fps', 30),
        'format': fmt, 'intro': INTRO, 'framing': dict(FRAMING, **(dfl.get('framing') or {})),
        'sets': {sid: {'contract': c, 'spec': (library_set(sid) if real else None)} for sid, c in sets.items() if sid in {s['set'] for s in scene_spans}},
        'chars': {s['id']: s for s in specs if any(a['char'] == s['id'] for a in actors.values())},
        'scenes': scene_spans, 'shots': shots, 'actors': list(actors.values()), 'lines': lines, 'speaking': speaking,
        'auto': {'blink': moving, 'breathe': moving, 'talk': moving, 'look': moving},
        'life': stage == 'render',
        'score': compose(score_src, duration, beat_times) if moving else None,
        'warnings': warns,
    }
    return film


# ---- the page and the captures --------------------------------------------------------------------------------------
def write_film_page(build_dir, film):
    os.makedirs(build_dir, exist_ok=True)
    C.save_json(os.path.join(build_dir, 'film.json'), film)
    customs = sorted({c for s in film['chars'].values() for c in s.get('custom') or []} | {c for st in film['sets'].values() if st['spec'] for c in st['spec'].get('custom') or []})
    imports = {'three': f'{C.WEB_SKILL}/vendor/three/three.module.js', 'papercraft/': f'{C.WEB_PAPERCRAFT}/', 'studio/': f'{C.WEB_SKILL}/engine/', 'library/': '/library/'}
    html = f'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>{film["title"]} · {film["stage"]}</title><link rel="icon" href="data:,">
<style>html, body {{ margin: 0; height: 100%; overflow: hidden; background: #2a2420; }} canvas {{ display: block; }}</style>
<script>window.__FILM_URL = './film.json'; window.__CUSTOM = {json.dumps(customs)};</script>
<script type="importmap">{json.dumps({'imports': imports})}</script>
</head><body><script type="module" src="{C.WEB_SKILL}/engine/film.js"></script></body></html>
'''
    page = os.path.join(build_dir, 'film.html')
    with open(page, 'w', encoding='utf-8') as f: f.write(html)
    return page


def capture(page, out_dir, shots, size, extra=()):
    os.makedirs(out_dir, exist_ok=True)
    script = os.path.join(C.PAPERCRAFT, 'scripts', 'capture.py')
    cmd = [C.VENV_PY, script, C.ROOT, *shots, '--page', C.rel(page), '--out', out_dir, '--size', size, *extra]
    r = subprocess.run(cmd, capture_output=True, text=True)
    log = r.stdout + r.stderr
    if r.returncode != 0:
        raise C.StudioError(f'capture failed:\n{log[-4000:]}')
    return log


def size_for(fmt, short=None):
    w, h = [int(v) for v in fmt.get('size', '1920x1080').split('x')]
    if short:
        k = short / min(w, h); w, h = int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2
    return f'{w}x{h}'


def contact_sheet(film, still_dir, out_png, title):
    from PIL import Image, ImageDraw
    from studio_review import font
    cells = []
    for s in film['shots']:
        p = os.path.join(still_dir, f'{s["id"]}.png')
        if os.path.exists(p): cells.append((s, Image.open(p).convert('RGB')))
    if not cells: return None
    cw = 480; ch = int(cw * cells[0][1].height / cells[0][1].width)
    per = 3 if ch < cw else 5
    pad, lab = 18, 74
    rows = (len(cells) + per - 1) // per
    W, H = pad + per * (cw + pad), 80 + rows * (ch + lab + pad)
    sheet = Image.new('RGB', (W, H), '#f4efe4'); d = ImageDraw.Draw(sheet)
    d.text((pad, 22), title, fill='#3a2a1a', font=font(34, True))
    f1, f2 = font(19, True), font(16)
    for i, (s, im) in enumerate(cells):
        x, y = pad + (i % per) * (cw + pad), 80 + (i // per) * (ch + lab + pad)
        sheet.paste(im.resize((cw, ch)), (x, y)); d.rectangle([x, y, x + cw - 1, y + ch - 1], outline='#c8bba4', width=2)
        d.text((x, y + ch + 6), f'{s["id"]}  ·  {s["preset"]} {s["move"]}  ·  {s["t1"] - s["t0"]:.1f}s', fill='#4a3a2a', font=f1)
        txt = s['first_line'] or s['desc']
        if len(txt) > 58: txt = txt[:56] + '…'
        d.text((x, y + ch + 32), txt, fill='#6a5a4a', font=f2)
    sheet.save(out_png)
    return out_png
