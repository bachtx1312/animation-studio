"""Recipe `figure`: a human body, front view, standing on y = 0. Its proportions, build and clothes are params (no
default person): how many heads tall, slim / average / broad / round, shoulder / waist / hip widths, one or two
segments per limb (elbows and knees), hands, feet, a top, a bottom (trousers, shorts, skirt, robe), a belt, shoes.
The head and face are kits (head, face) that read the style, so the same body takes any face, hair, beard or hat."""
import studio_core as C

R = lambda v: round(v, 3)

BUILDS = {   # shoulder, waist, hip, limb width
    'slim': (0.86, 0.8, 0.86, 0.85), 'average': (1.0, 1.0, 1.0, 1.0), 'broad': (1.22, 1.08, 1.04, 1.15),
    'round': (1.05, 1.38, 1.28, 1.12), 'petite': (0.9, 0.86, 0.98, 0.88),
}
FIGURE_DEFAULTS = {
    'heads': 6.0,             # height in head heights: ~3 toy-like, 4 a child, 6 a stylised adult, 7.5 a realistic adult
    'head': {'h': 0.62},      # half-height of the head (sets the scale); w: half-width (default 0.8 x h); any head-kit key
    'build': 'average',       # slim | average | broad | round | petite (or shoulders / waist / hips below)
    'shoulders': None, 'waist': None, 'hips': None,          # width multipliers over the build
    'segments': 2,            # 1: one card per limb | 2: upper / lower arm and leg (elbows, knees)
    'hands': 'mitten',        # mitten | round
    'stoop': 0,               # 0..1: an old or tired posture (the head sinks between the shoulders, the arms hang forward)
    'top': None,              # { type: shirt | tunic | jacket | vest, color, accent, sleeves: long | short | none }
    'bottom': None,           # { type: trousers | shorts | skirt | robe, color, accent }
    'belt': None,             # { color, accent }
    'shoes': None,            # colour (default: skin:-0.55, bare-ish)
    'face': {},               # face-kit params (eyes, brows, nose, mouth, lip, age, ears); false: no face kit
}


def _merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = _merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def _smooth(pts, round_):
    if not round_: return [[R(x), R(y)] for x, y in pts]
    from studio_kits import chaikin_closed
    return [[R(x), R(y)] for x, y in chaikin_closed(pts, 2)]


def figure(params, style=None):
    """a human figure (front view, on y = 0): params heads (height in head heights), head { h, w, view … }, build
    (slim | average | broad | round | petite), shoulders / waist / hips (multipliers), segments (1 | 2: elbows and
    knees), hands (mitten | round), top { type: shirt | tunic | jacket | vest, color, accent, sleeves },
    bottom { type: trousers | shorts | skirt | robe, color }, belt { color }, shoes (colour), stoop (0..1), face
    (face-kit params, or false). Parts: body, neck, head, armL/R (+ forearmL/R), handL/R, legL/R or thighL/R + shinL/R, footL/R, skirt /
    robe. Poses: neutral happy talk surprised sad angry sleep point cheer shrug hug_self hands_on_hips bow; motions:
    walk, wave. The style rounds or facets every card."""
    import studio_kits as K
    p = _merge(FIGURE_DEFAULTS, params)
    st = style or K.resolve_style('round', 'figure')
    round_ = st.get('head') == 'oval' or st.get('cut') == 'smooth'
    bs, bw, bh, bl = BUILDS.get(p['build'], BUILDS['average']) if isinstance(p['build'], str) else (1, 1, 1, 1)
    if p['build'] not in BUILDS: raise C.StudioError(f'figure: build "{p["build"]}" (have: {", ".join(BUILDS)})')
    bs *= p['shoulders'] or 1; bw *= p['waist'] or 1; bh *= p['hips'] or 1
    hh = p['head']['h']; H2 = 2 * hh
    T = p['heads'] * H2                         # total height
    chin = T - H2
    neck_top = chin + 0.15 * hh
    ys = chin - 0.35 * hh                       # the shoulder line
    crotch = T * (0.47 if p['heads'] >= 5 else 0.42)
    yw = ys + (crotch - ys) * 0.55              # waist
    yh = crotch + 0.18 * hh                     # hip line
    sw, ww, hw = hh * 1.55 * bs, hh * 1.0 * bw, hh * 1.15 * bh
    aw, lw = hh * 0.52 * bl, hh * 0.8 * bl      # arm, thigh widths (a paper figure reads with sturdy limbs)
    two = int(p['segments']) == 2
    top, bottom = p['top'] or {}, p['bottom'] or {}
    for item, what in ((top, 'top'), (bottom, 'bottom'), (p['belt'] or {}, 'belt')):
        if item and not item.get('color'): raise C.StudioError(f'figure: {what} needs a color (the design is yours: no default)')
    top_c = top.get('color', 'skin'); bot_c = bottom.get('color', 'skin')
    sleeves = top.get('sleeves', 'long') if top else 'none'
    shoes = p['shoes'] or 'skin:-0.55'
    parts = []

    # ---- torso: shoulders, waist, hips (the root, its pin at the hips) ----------------------------------------------
    torso = [(-sw, ys), (-sw * 0.92, ys + 0.12 * hh), (-sw * 0.35, ys + 0.22 * hh), (sw * 0.35, ys + 0.22 * hh), (sw * 0.92, ys + 0.12 * hh), (sw, ys),
             (ww, yw), (hw, yh), (hw * 0.9, crotch - 0.1 * hh), (-hw * 0.9, crotch - 0.1 * hh), (-hw, yh), (-ww, yw)]
    layers, lines, dots = [], [], []
    if not round_:          # cut planes: the shade side and a lit chest
        layers.append({'shape': [{'poly': _smooth([(sw * 0.15, ys + 0.2 * hh), (sw, ys), (ww, yw), (hw, yh), (hw * 0.9, crotch - 0.1 * hh), (hw * 0.2, crotch - 0.1 * hh), (ww * 0.25, yw)], False)}],
                       'color': f'{top_c}:-0.16', 'lip': 0.3, 'shadow': 0.3})
    t = top.get('type')
    if t in ('jacket', 'vest'):
        acc = top.get('accent', f'{top_c}:0.45')
        layers.append({'shape': [{'poly': _smooth([(-sw * 0.3, ys + 0.2 * hh), (0, ys - 0.9 * hh), (sw * 0.3, ys + 0.2 * hh), (sw * 0.12, ys + 0.22 * hh), (0, ys - 0.5 * hh), (-sw * 0.12, ys + 0.22 * hh)], False)}],
                       'color': top.get('inner', f'{top_c}:0.5'), 'lip': 0.4, 'shadow': 0.4})
        dots.append({'at': [[0, R(ys - 1.1 * hh)], [0, R(ys - 1.5 * hh)]], 'r': R(0.07 * hh), 'color': acc})
    if t == 'tunic':
        lines.append({'points': [[R(-sw * 0.25), R(ys + 0.18 * hh)], [0, R(ys - 0.45 * hh)], [R(sw * 0.25), R(ys + 0.18 * hh)]], 'width': R(0.06 * hh), 'color': top.get('accent', f'{top_c}:-0.35'), 'alpha': 0.8})
    if p['belt']:
        bc = p['belt']['color']
        layers.append({'shape': [{'rect': [R(-hw * 1.05), R(yw - 0.12 * hh), R(2.1 * hw), R(0.24 * hh)]}], 'color': bc, 'lip': 0.5, 'shadow': 0.5})
        layers.append({'shape': [{'rect': [R(-0.14 * hh), R(yw - 0.14 * hh), R(0.28 * hh), R(0.28 * hh), 0.03]}], 'color': p['belt'].get('accent', f'{bc}:0.55'), 'lip': 0.5})
    if bottom.get('type') in ('trousers', 'shorts') and top:
        layers.append({'shape': [{'poly': _smooth([(-hw * 1.02, yw - 0.12 * hh), (hw * 1.02, yw - 0.12 * hh), (hw, yh), (hw * 0.9, crotch - 0.1 * hh), (-hw * 0.9, crotch - 0.1 * hh), (-hw, yh)], False)}],
                       'color': bot_c, 'lip': 0.6, 'shadow': 0.6})
    parts.append({'name': 'body', 'pivot': [0, R(crotch)], 'layer': 0, 'shape': [{'poly': _smooth(torso, round_)}],
                  'print': {'base': top_c, 'finish': 'skin' if top_c == 'skin' else 'gradient', 'angle': 0.3, 'layers': layers, 'lines': lines, 'dots': dots}})
    parts.append({'name': 'neck', 'parent': 'body', 'pivot': [0, R(ys)], 'layer': -0.2,
                  'shape': [{'rect': [R(-0.24 * hh), R(ys - 0.1 * hh), R(0.48 * hh), R(neck_top - ys + 0.25 * hh), R(0.08 * hh)]}],
                  'print': {'base': 'skin:-0.1', 'finish': 'gradient'}})

    # ---- legs (behind the torso's hem), feet -----------------------------------------------------------------------------
    lx = hw * 0.48
    knee = crotch * 0.5 + 0.05 * hh
    leg_c = bot_c if bottom.get('type') == 'trousers' else 'skin'
    shin_c = leg_c
    if bottom.get('type') == 'shorts': leg_c = bot_c; shin_c = 'skin'
    foot = lambda x: {'name': 'foot', 'mirror': True, 'parent': 'shin' if two else 'leg', 'pivot': [R(x), R(0.3 * hh)], 'layer': -0.3,
                      'shape': [{'ellipse': [R(x + 0.12 * hh), R(0.17 * hh), R(lw * 0.72), R(0.19 * hh)]}], 'print': {'base': shoes, 'finish': 'gradient'}}
    if two:
        parts.append({'name': 'thigh', 'mirror': True, 'parent': 'body', 'pivot': [R(lx), R(yh)], 'layer': -0.5,
                      'shape': [{'capsule': [R(lx), R(yh), R(lx * 0.92), R(knee), R(lw)]}], 'print': {'base': leg_c, 'finish': 'gradient'}})
        parts.append({'name': 'shin', 'mirror': True, 'parent': 'thigh', 'pivot': [R(lx * 0.92), R(knee)], 'layer': -0.6,
                      'shape': [{'capsule': [R(lx * 0.92), R(knee), R(lx * 0.88), R(0.3 * hh), R(lw * 0.74)]}], 'print': {'base': shin_c, 'finish': 'gradient'}})
    else:
        parts.append({'name': 'leg', 'mirror': True, 'parent': 'body', 'pivot': [R(lx), R(yh)], 'layer': -0.5,
                      'shape': [{'capsule': [R(lx), R(yh), R(lx * 0.9), R(0.3 * hh), R(lw * 0.9)]}], 'print': {'base': leg_c, 'finish': 'gradient'}})
    parts.append(foot(lx * 0.88))
    if bottom.get('type') in ('skirt', 'robe'):
        hem = R(knee - 0.2 * hh) if bottom['type'] == 'skirt' else R(0.35 * hh)
        flare = hw * (1.35 if bottom['type'] == 'skirt' else 1.25)
        parts.append({'name': bottom['type'], 'parent': 'body', 'pivot': [0, R(yw)], 'layer': 0.5,
                      'shape': [{'poly': [[R(x), R(y)] for x, y in ([(-ww * 1.02, yw), (ww * 1.02, yw), (flare, hem), (flare * 0.5, hem - 0.06 * hh), (-flare * 0.5, hem - 0.06 * hh), (-flare, hem)])]}],
                      'print': {'base': bot_c, 'finish': 'gradient', 'angle': 0.3,
                                'lines': [{'points': [[R(x * flare * 0.5), R(yw - 0.3 * hh)], [R(x * flare * 0.75), R(hem + 0.15 * hh)]], 'width': R(0.05 * hh), 'color': f'{bot_c}:-0.3', 'alpha': 0.5} for x in (-1, 1)]
                                + ([{'points': [[R(-flare * 0.95), R(hem + 0.12 * hh)], [R(flare * 0.95), R(hem + 0.12 * hh)]], 'width': R(0.1 * hh), 'color': bottom.get('accent'), 'alpha': 0.9}] if bottom.get('accent') else [])}})

    # ---- arms, hands ------------------------------------------------------------------------------------------------------
    sx_, sy_ = sw * 0.9, ys - 0.12 * hh
    elbow = (sw * 1.02, yw + 0.05 * hh)
    wrist = (sw * 1.08, crotch + 0.15 * hh)
    arm_c = top_c if sleeves in ('long', 'short') else 'skin'
    fore_c = top_c if sleeves == 'long' else 'skin'
    hand_shape = ({'ellipse': [R(wrist[0] + 0.03 * hh), R(wrist[1] - 0.22 * hh), R(aw * 0.62), R(aw * 0.78)]} if p['hands'] == 'mitten'
                  else {'circle': [R(wrist[0] + 0.02 * hh), R(wrist[1] - 0.2 * hh), R(aw * 0.62)]})
    if two:
        parts.append({'name': 'arm', 'mirror': True, 'parent': 'body', 'pivot': [R(sx_), R(sy_)], 'layer': 2,
                      'shape': [{'capsule': [R(sx_), R(sy_), R(elbow[0]), R(elbow[1]), R(aw)]}], 'print': {'base': arm_c, 'finish': 'gradient'}})
        parts.append({'name': 'forearm', 'mirror': True, 'parent': 'arm', 'pivot': [R(elbow[0]), R(elbow[1])], 'layer': 2.1,
                      'shape': [{'capsule': [R(elbow[0]), R(elbow[1]), R(wrist[0]), R(wrist[1]), R(aw * 0.9)]}], 'print': {'base': fore_c, 'finish': 'gradient'}})
        hand_parent = 'forearm'
    else:
        parts.append({'name': 'arm', 'mirror': True, 'parent': 'body', 'pivot': [R(sx_), R(sy_)], 'layer': 2,
                      'shape': [{'capsule': [R(sx_), R(sy_), R(wrist[0]), R(wrist[1]), R(aw)]}],
                      'print': {'base': arm_c, 'finish': 'gradient', **({'layers': [{'shape': [{'capsule': [R(wrist[0]), R(wrist[1]), R((sx_ + wrist[0]) / 2), R((sy_ + wrist[1]) / 2), R(aw * 1.02)]}], 'color': 'skin', 'lip': 0.4}]} if sleeves == 'short' else {})}})
        hand_parent = 'arm'
    parts.append({'name': 'hand', 'mirror': True, 'parent': hand_parent, 'pivot': [R(wrist[0]), R(wrist[1])], 'layer': 2.2,
                  'shape': [hand_shape], 'print': {'base': 'skin', 'finish': 'skin'}})

    # ---- head + face: kits (they read the style) -----------------------------------------------------------------------
    hd = dict(p['head']); hd.setdefault('w', R(hh * 0.8))
    kits = [dict(hd, kit='head', at=[0, R(T - hh)], parent='body', pivot=[0, R(neck_top)])]
    if p['face'] is not False:
        kits.append(dict(p['face'] or {}, kit='face', on='head'))
    base = {'parts': parts, 'poses': {}, 'motions': {}, 'colors': {}, 'sheet': {}}
    r = K.apply_kits(kits, base, st, 'base: figure')
    for q in r['parts']:
        if q['name'] == 'head': q['layer'] = 3

    # ---- poses: arms turn at the shoulder (armR + raises the right arm outward), forearms at the elbow ------------------
    fo = (lambda a, b: {'forearmL': a, 'forearmR': b}) if two else (lambda a, b: {})
    stoop = float(p['stoop'] or 0)
    sink = {'move': {'head': [0, R(-0.28 * hh * stoop)], 'neck': [0, R(-0.2 * hh * stoop)]}, 'rot': {'armL': R(5 * stoop), 'armR': R(-5 * stoop)}} if stoop else {}
    poses = {
        'neutral': dict(sink),
        'happy': {'eyes': 'happy', 'mouth': 'smile', 'rot': {'head': 4, 'armL': -8, 'armR': 8}},
        'talk': {'mouth': 'talk', 'rot': {'head': -3, 'armR': 14, **fo(0, 30)}},
        'surprised': {'mouth': 'o', 'rot': {'armL': -35, 'armR': 35, **fo(-30, 30)}, 'lift': R(0.1 * hh)},
        'sad': {'eyes': 'sleepy', 'mouth': 'frown', 'rot': {'head': -8, 'armL': 4, 'armR': -4}},
        'angry': {'eyes': 'half', 'mouth': 'frown', 'rot': {'head': -3, 'armL': -14, 'armR': 14, **fo(40, -40)}},
        'sleep': {'eyes': 'closed', 'mouth': 'closed', 'rot': {'head': -12}},
        'point': {'mouth': 'talk', 'rot': {'armR': 95, 'head': 5, **fo(0, -10)}, 'look': [0.06, 0]},
        'cheer': {'eyes': 'happy', 'mouth': 'open', 'rot': {'armL': -150, 'armR': 150, **fo(-15, 15)}, 'lift': R(0.25 * hh)},
        'shrug': {'mouth': 'frown', 'rot': {'head': 6, 'armL': -12, 'armR': 12, **fo(-75, 75)}},
        'hug_self': {'eyes': 'half', 'rot': {'armL': 12, 'armR': -12, **fo(115, -115)}},
        'hands_on_hips': {'rot': {'armL': -40, 'armR': 40, **fo(85, -85)}},
        'bow': {'eyes': 'closed', 'rot': {'head': -14}, 'lean': -6},
    }
    if not two:
        poses['hug_self'] = {'eyes': 'half', 'rot': {'armL': 35, 'armR': -35}}
        poses['hands_on_hips'] = {'rot': {'armL': -25, 'armR': 25}}
        poses['shrug'] = {'mouth': 'frown', 'rot': {'head': 6, 'armL': -40, 'armR': 40}}
    for n, ps in poses.items():
        if stoop and n != 'neutral': poses[n] = K._merge_pose(sink, ps)
    feet = ['thighL', 'thighR'] if two else ['legL', 'legR']
    motions = {
        'walk': {'preset': 'biped_walk', 'hz': 1.8, 'step': R(0.2 * hh), 'arm_swing': 14, 'sway': 1.6, 'bob': R(0.05 * hh), 'feet': feet, 'arms': ['armL', 'armR']},
        'wave': {'preset': 'wave', 'part': 'forearmR' if two else 'armR', 'base': 120 if two else 150, 'amp': 18, 'hz': 2.2,
                 'pose': {'eyes': 'happy', 'mouth': 'smile', 'rot': {'armR': 70} if two else {}}},
    }
    for n, ps in r['poses'].items():             # the face kit's expressions under the figure's own
        poses[n] = K._merge_pose(ps, poses.get(n, {})) if n in poses else ps
    sheet = {'expressions': ['neutral', 'happy', 'talk', 'surprised', 'sad', 'angry', 'sleep'],
             'actions': ['point', 'cheer', 'shrug', 'hug_self', 'hands_on_hips', 'bow'], 'motions': ['walk', 'wave']}
    colors = {'iris': 'skin:-0.6', 'brow': 'skin:-0.5', 'lips': 'skin:-0.55'}
    return {'colors': colors, 'parts': r['parts'], 'eyes': r.get('eyes'), 'mouth': r.get('mouth'), 'poses': poses, 'motions': motions, 'sheet': sheet}
