"""Recipe `beast`: a big creature standing on two legs, front view, on y = 0 (a heavy, furred, muzzled build).
Its build is params, not a species: how hunched, how wide the shoulders and chest, how long the arms, how thick the
legs, which fur tufts, how many claws; the head is a muzzle head (ears, cheek tufts, a snout narrowing to the chin) cut
the style's way. Colours are roles the character names in `colors` (no default): fur, belly, dark, claw, nose (+ ear)."""
import math
import studio_core as C

R = lambda v: round(v, 3)

BEAST_DEFAULTS = {
    'head': {'h': 0.62},      # half-height of the head (the unit of the whole build); w: half-width (default 1.0 x h)
    'snout': 0.5,             # 0 a short flat muzzle … 1 a long narrow muzzle
    'ears': 0.9,              # ear height in head heights (0: none)
    'hunch': 0.6,             # 0 upright … 1 the head sunk low between a high hump of shoulders
    'legs': 2.4,              # hip height in head half-heights
    'torso': 3.4,             # hip to shoulder line, in head half-heights
    'shoulders': 1.0, 'chest': 1.0, 'waist': 1.0,           # width multipliers
    'arms': 1.0,              # arm length (1: the hands hang to mid-thigh)
    'limbs': 1.0,             # limb thickness multiplier
    'claws': 3,               # claws per hand / foot (0: none)
    'hands': 'fingers',       # fingers (fingers + a thumb) | long (big hands: furry back, shaggy cuff, knuckles, long
                              # two-jointed leathery fingers in `paw` colour) | paw (a round mitt with toe lobes)
    'fingers': 4,             # fingers per hand (hands: fingers | long)
    'hand_size': 1.0,         # hand size multiplier (hands: long)
    'fur': ['mane', 'shoulders', 'elbows', 'cheeks', 'hips', 'knees'],   # where shaggy tufts grow
    'tail': 1.0,              # tail size (0: none)
    'face': {},               # eyes { style, size, tilt }, mouth: kit | printed (default: the style's)
}
ROLES = ('fur', 'belly', 'dark', 'claw', 'nose')


def _merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = _merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def teeth(p0, p1, n, depth, out=1, seed=0.0):
    """a jagged fur edge from p0 to p1: n shards poking `depth` to the side `out` (+1: left of the direction p0->p1)"""
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * out, dx / L * out
    pts = []
    for i in range(n):
        a, m = i / n, (i + 0.5) / n
        d = depth * (0.75 + 0.5 * abs(math.sin(seed + i * 2.3)))
        pts.append((x0 + dx * a, y0 + dy * a))
        pts.append((x0 + dx * m + nx * d + dx / L * depth * 0.25, y0 + dy * m + ny * d + dy / L * depth * 0.25))
    pts.append((x1, y1))
    return pts


def _poly(pts):
    return {'poly': [[R(x), R(y)] for x, y in pts]}


def beast(params, style=None):
    """a big creature on two legs (front view, on y = 0), built from shapes the style cuts: params head { h, w },
    snout (0 flat … 1 long), ears (height in heads), hunch (0 upright … 1 head sunk between a high hump), legs / torso
    (heights in head half-heights), shoulders / chest / waist (width multipliers), arms (length), limbs (thickness),
    hands (fingers | long | paw), fingers (count), hand_size, claws (per hand / foot), fur (tufts: mane shoulders elbows cheeks hips knees), tail (size, 0 none), face { eyes {
    style, size, tilt }, mouth }. Colours (required in `colors`): fur, belly, dark, claw, nose (+ ear, iris). Parts:
    body, mane, head, earL/R, muzzle prints, armL/R, forearmL/R, handL/R, thighL/R, shinL/R, footL/R, tail. Poses:
    neutral happy talk surprised sad angry sleep point sly prowl roar; motions: walk, sway (tail)."""
    import studio_kits as K
    p = _merge(BEAST_DEFAULTS, params)
    st = style or K.resolve_style('round', 'beast')
    angular = st.get('cut') == 'angular'
    hh = p['head']['h']; hw = p['head'].get('w', hh * 1.0)
    u = hh
    hunch = max(0.0, min(1.0, float(p['hunch'])))
    lt = float(p['limbs'])
    fur = set(p['fur'] or [])
    ys = (p['legs'] + p['torso']) * u                  # shoulder line
    yh = p['legs'] * u                                 # hip line
    sw = 1.9 * u * p['shoulders']                      # half-width at the shoulders
    cw = 1.75 * u * p['chest']                         # half-width at the chest
    ww = 1.05 * u * p['waist']                         # half-width at the waist
    hipw = 1.12 * u * p['waist']
    hump = (0.35 + 0.55 * hunch) * u                   # the traps rise above the shoulder line
    chin = ys - (0.15 + 0.7 * hunch) * u               # the head sinks between them
    cy = chin + hh * 1.05
    parts = []

    # ---- torso: a hump of traps, a barrel chest, a narrow waist, a fur fringe at the hips (the root, pinned at the hips)
    yc, yw = ys - 1.1 * u, yh + 1.1 * u
    right = [(0.55 * u, ys + hump), (sw * 0.82, ys + hump * 0.55), (sw, ys - 0.1 * u), (cw, yc), (ww, yw), (hipw, yh + 0.25 * u)]
    hip_edge = teeth((hipw, yh + 0.25 * u), (-hipw, yh + 0.25 * u), 7, 0.4 * u, out=1, seed=1.0) if 'hips' in fur else [(hipw, yh - 0.1 * u), (-hipw, yh - 0.1 * u)]
    torso = right + hip_edge[1:-1] + [(-x, y) for x, y in reversed(right)]
    body_layers = [
        {'shape': [_poly([(0.15 * u, ys + hump * 0.8), (sw * 0.82, ys + hump * 0.55), (sw, ys - 0.1 * u), (cw, yc), (ww, yw), (hipw, yh + 0.25 * u), (0.2 * u, yh + 0.25 * u), (0.3 * u, yc)])],
         'color': 'fur:-0.14', 'lip': 0.3, 'shadow': 0.3},                                   # the shade side
        {'shape': [_poly([(-cw * 0.62, ys - 0.45 * u), (cw * 0.62, ys - 0.45 * u), (cw * 0.55, yc - 0.3 * u), (ww * 0.62, yw), (0, yw - 0.45 * u), (-ww * 0.62, yw), (-cw * 0.55, yc - 0.3 * u)])],
         'color': 'belly', 'lip': 0.4, 'shadow': 0.35},                                       # chest and belly fur
        {'shape': [_poly([(-cw * 0.6, yc + 0.05 * u), (0, yc - 0.35 * u), (cw * 0.6, yc + 0.05 * u), (cw * 0.55, yc - 0.1 * u), (0, yc - 0.55 * u), (-cw * 0.55, yc - 0.1 * u)])],
         'color': 'belly:-0.18', 'lip': 0.3, 'shadow': 0.3},                                  # the pectoral line
    ]
    body_lines = [{'points': [[0, R(yc - 0.6 * u)], [0, R(yw - 0.2 * u)]], 'width': R(0.05 * u), 'color': 'belly:-0.3', 'alpha': 0.5}]
    for k in range(3):
        y = yw + (0.25 + 0.3 * k) * u
        body_lines.append({'points': [[R(-ww * 0.45), R(y)], [R(-ww * 0.12), R(y - 0.06 * u)]], 'width': R(0.04 * u), 'color': 'belly:-0.3', 'alpha': 0.45, 'mirror': True})
    parts.append({'name': 'body', 'pivot': [0, R(yh)], 'layer': 0, 'shape': [_poly(torso)],
                  'print': {'base': 'fur', 'finish': 'skin', 'angle': 0.3, 'layers': body_layers, 'lines': body_lines}})

    # ---- mane: a shaggy collar over the top of the chest, under the head -------------------------------------------------
    if 'mane' in fur:
        top = ys + hump * 0.8
        mw = sw * 0.72
        mane = [(-mw, top), (mw, top)] + teeth((mw, top - 0.1 * u), (0, ys - 1.25 * u), 4, 0.45 * u, out=1, seed=2.0) \
               + teeth((0, ys - 1.25 * u), (-mw, top - 0.1 * u), 4, 0.45 * u, out=1, seed=3.0)[1:]
        parts.append({'name': 'mane', 'parent': 'body', 'pivot': [0, R(ys)], 'layer': 1.5, 'shape': [_poly(mane)],
                      'print': {'base': 'dark:0.12', 'finish': 'skin', 'angle': 0.3,
                                'layers': [{'shape': [_poly([(0.05 * u, top), (mw, top), (mw * 0.7, ys - 0.25 * u), (0.1 * u, ys - 1.0 * u)])], 'color': 'dark:-0.05', 'lip': 0.3, 'shadow': 0.3}],
                                'lines': [{'points': [[R(x * mw * 0.5), R(top - 0.2 * u)], [R(x * mw * 0.3), R(ys - 0.55 * u)]], 'width': R(0.04 * u), 'color': 'dark:0.35', 'alpha': 0.5} for x in (-1, 0.2, 1)]}})

    # ---- head: a broad skull, cheek tufts, a muzzle narrowing to the chin; ears; a brow ridge ---------------------------
    sn = float(p['snout'])
    mz = hw * (0.55 - 0.18 * sn)                                   # muzzle half-width
    cheek_y = cy - 0.15 * hh
    head_r = [(hw * 0.42, cy + hh * 0.92), (hw * 0.86, cy + hh * 0.6), (hw, cy + hh * 0.15)]
    if 'cheeks' in fur:
        head_r += teeth((hw, cy + 0.05 * hh), (hw * 0.7, cy - 0.55 * hh), 3, 0.36 * hh, out=1, seed=4.0)
    else:
        head_r += [(hw * 0.95, cheek_y), (hw * 0.7, cy - 0.55 * hh)]
    head_r += [(mz, cy - 0.65 * hh), (mz * 0.7, cy - (0.95 + 0.15 * sn) * hh), (0, cy - (1.05 + 0.18 * sn) * hh)]
    head = head_r + [(-x, y) for x, y in reversed(head_r) if x > 1e-6]
    muz_top = cy - 0.08 * hh
    muzzle = [(-mz * 1.05, muz_top), (mz * 1.05, muz_top), (mz * 0.95, cy - 0.7 * hh), (mz * 0.6, cy - (0.98 + 0.15 * sn) * hh), (0, cy - (1.03 + 0.18 * sn) * hh), (-mz * 0.6, cy - (0.98 + 0.15 * sn) * hh), (-mz * 0.95, cy - 0.7 * hh)]
    nose_y = cy - (0.42 + 0.12 * sn) * hh
    head_layers = [
        {'shape': [_poly([(0.05 * hw, cy + hh * 0.92), (hw * 0.42, cy + hh * 0.92), (hw * 0.86, cy + hh * 0.6), (hw, cy + hh * 0.15), (hw * 0.7, cy - 0.55 * hh), (mz * 0.7, cy - 0.95 * hh), (0.1 * hw, cy - 0.3 * hh)])],
         'color': 'fur:-0.14', 'lip': 0.3, 'shadow': 0.3},
        {'shape': [_poly(muzzle)], 'color': 'belly', 'lip': 0.4, 'shadow': 0.35},
        {'shape': [_poly([(-hw * 0.8, cy + hh * 0.5), (-hw * 0.1, cy + hh * 0.3), (-hw * 0.08, cy + hh * 0.42), (-hw * 0.72, cy + hh * 0.62)])], 'color': 'dark', 'lip': 0.3, 'shadow': 0.3},
        {'shape': [_poly([(hw * 0.8, cy + hh * 0.5), (hw * 0.1, cy + hh * 0.3), (hw * 0.08, cy + hh * 0.42), (hw * 0.72, cy + hh * 0.62)])],
         'color': 'dark', 'lip': 0.3, 'shadow': 0.3},                                         # the brow ridge
        {'shape': [_poly([(-mz * 0.55, nose_y + 0.12 * hh), (mz * 0.55, nose_y + 0.12 * hh), (mz * 0.3, nose_y - 0.12 * hh), (0, nose_y - 0.17 * hh), (-mz * 0.3, nose_y - 0.12 * hh)])],
         'color': 'nose', 'lip': 0.5, 'shadow': 0.4},                                         # the nose
    ]
    parts.append({'name': 'head', 'parent': 'body', 'pivot': [0, R(chin + 0.2 * hh)], 'layer': 3, 'shape': [_poly(head)],
                  'print': {'base': 'fur', 'finish': 'skin', 'angle': 0.3, 'layers': head_layers}})
    if p['ears']:
        eh = p['ears'] * 2 * hh
        ear = [(hw * 0.3, cy + hh * 0.75), (hw * 0.92, cy + hh * 0.5), (hw * 0.82, cy + hh * 0.55 + eh)]
        inner = [(hw * 0.45, cy + hh * 0.75), (hw * 0.82, cy + hh * 0.6), (hw * 0.76, cy + hh * 0.55 + eh * 0.75)]
        parts.append({'name': 'ear', 'mirror': True, 'parent': 'head', 'pivot': [R(hw * 0.6), R(cy + hh * 0.7)], 'layer': -0.4, 'shape': [_poly(ear)],
                      'print': {'base': 'fur', 'finish': 'skin', 'layers': [{'shape': [_poly(inner)], 'color': 'ear', 'lip': 0.3, 'shadow': 0.3}]}})

    # ---- arms: long, heavy; shoulder and elbow tufts; big hands with claws -----------------------------------------------
    aw = 0.78 * u * lt
    al = float(p['arms'])
    sx, sy = sw * 0.8, ys - 0.15 * u
    ex, ey = sw * 1.08, sy - 1.75 * u * al
    wx, wy = sw * 1.12, sy - 3.25 * u * al
    arm = [{'capsule': [R(sx), R(sy), R(ex), R(ey), R(aw)]}]
    if 'shoulders' in fur:
        arm.append(_poly([(sx - aw * 0.3, sy + aw * 0.4)] + teeth((sx + aw * 0.1, sy + aw * 0.55), (sx + aw * 0.62, sy - aw * 1.6), 4, 0.38 * u, out=1, seed=5.0) + [(sx, sy - aw * 0.6)]))
    fore = [{'poly': [[R(ex - aw * 0.5), R(ey)], [R(ex + aw * 0.5), R(ey)], [R(wx + aw * 0.4), R(wy)], [R(wx - aw * 0.38), R(wy)]]}]
    if 'elbows' in fur:
        fore.append(_poly([(ex, ey + aw * 0.3)] + teeth((ex + aw * 0.45, ey + aw * 0.3), (ex + aw * 0.42, ey - aw * 1.1), 3, 0.34 * u, out=1, seed=6.0) + [(ex, ey - aw * 0.8)]))
    parts.append({'name': 'arm', 'mirror': True, 'parent': 'body', 'pivot': [R(sx), R(sy)], 'layer': 2, 'shape': arm,
                  'print': {'base': 'fur', 'finish': 'skin', 'layers': [{'shape': [{'capsule': [R(sx + aw * 0.2), R(sy), R(ex + aw * 0.2), R(ey), R(aw * 0.5)]}], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2}]}})
    parts.append({'name': 'forearm', 'mirror': True, 'parent': 'arm', 'pivot': [R(ex), R(ey)], 'layer': 2.1, 'shape': fore,
                  'print': {'base': 'fur', 'finish': 'skin', 'layers': [{'shape': [_poly([(ex + aw * 0.05, ey), (ex + aw * 0.5, ey), (wx + aw * 0.4, wy), (wx, wy)])], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2}]}})
    hr = aw * 0.72
    hcx, hcy = wx + 0.03 * u, wy - hr * 0.55                    # the palm's centre
    nc = max(1, int(p['claws']) or 3)
    nf = int(p.get('fingers', 4))
    if p.get('hands', 'fingers') == 'long':                   # big long-fingered hands: a furry back, a shaggy cuff,
        H = hr * 1.3 * float(p.get('hand_size', 1.0))            # knuckles, two-jointed leathery fingers, a thumb
        k_y = wy - 0.85 * H
        hand = [_poly([(wx - 0.55 * H, wy + 0.15 * H), (wx + 0.6 * H, wy + 0.15 * H), (wx + 0.85 * H, k_y), (wx - 0.8 * H, k_y)])]
        cuff = teeth((wx - 0.72 * H, wy + 0.32 * H), (wx + 0.78 * H, wy + 0.32 * H), 4, 0.3 * H, out=1, seed=10.0) \
               + teeth((wx + 0.9 * H, wy - 0.05 * H), (wx - 0.84 * H, wy - 0.05 * H), 5, 0.4 * H, out=1, seed=9.0)
        hand.append(_poly(cuff))
        hand_layers = [{'shape': [_poly([(wx + 0.05 * H, wy + 0.15 * H), (wx + 0.6 * H, wy + 0.15 * H), (wx + 0.85 * H, k_y), (wx + 0.1 * H, k_y)])], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2}]
        hand_lines = []
        nf_ = max(2, nf)
        spec = [(1.0, -9), (1.12, -2), (1.04, 5), (0.82, 13), (0.75, 18)]
        fingers = []
        for i in range(nf_):
            f = i / (nf_ - 1)
            L, ang = spec[min(i, len(spec) - 1)] if nf_ == 4 else (1.05 - 0.2 * abs(f - 0.4), -9 + 22 * f)
            L *= H
            kx = wx - 0.62 * H + f * 1.32 * H
            a1 = math.radians(-90 + ang)                         # down, fanned outward
            a2 = a1 - math.radians(12) * (1 if ang >= 0 else -1) # the last joint bends back in (gnarled)
            jx, jy = kx + math.cos(a1) * L * 0.55, k_y + 0.1 * H + math.sin(a1) * L * 0.55
            tx, ty = jx + math.cos(a2) * L * 0.45, jy + math.sin(a2) * L * 0.45
            w1, w2 = 0.37 * H * (0.88 if i == nf_ - 1 else 1), 0.31 * H * (0.88 if i == nf_ - 1 else 1)
            seg = [{'capsule': [R(kx), R(k_y + 0.1 * H), R(jx), R(jy), R(w1)]}, {'capsule': [R(jx), R(jy), R(tx), R(ty), R(w2)]}]
            fingers += seg
            hand_lines.append({'points': [[R(jx - w1 * 0.35), R(jy + 0.04 * H)], [R(jx + w1 * 0.35), R(jy + 0.02 * H)]], 'width': R(0.025 * u), 'color': 'paw:0.25', 'alpha': 0.6})
            hand_layers.append({'shape': [{'circle': [R(kx), R(k_y + 0.05 * H), R(0.17 * H)]}], 'color': 'paw:0.12', 'lip': 0.3, 'shadow': 0.25})
            if p['claws']:
                claw = [(tx - w2 * 0.4, ty + w2 * 0.1), (tx + w2 * 0.4, ty + w2 * 0.1), (tx + math.cos(a2) * w2 * 1.1, ty + math.sin(a2) * w2 * 1.1)]
                hand.append(_poly(claw)); hand_layers.append({'shape': [_poly(claw)], 'color': 'claw', 'lip': 0.4, 'shadow': 0.3})
        t0, t1, t2 = (wx - 0.55 * H, wy - 0.35 * H), (wx - 0.95 * H, wy - 0.85 * H), (wx - 0.98 * H, wy - 1.25 * H)
        thumb = [{'capsule': [R(t0[0]), R(t0[1]), R(t1[0]), R(t1[1]), R(0.36 * H)]}, {'capsule': [R(t1[0]), R(t1[1]), R(t2[0]), R(t2[1]), R(0.31 * H)]}]
        hand += fingers + thumb
        hand_layers.insert(1, {'shape': fingers + [thumb[1]], 'color': 'paw', 'lip': 0.12, 'shadow': 0.3})
        hand_layers.append({'shape': [_poly(cuff)], 'color': 'fur:0.18', 'lip': 0.35, 'shadow': 0.45})
        for i in range(3):
            x = wx - 0.4 * H + i * 0.45 * H
            hand_lines.append({'points': [[R(x), R(wy - 0.2 * H)], [R(x + 0.08 * H), R(k_y + 0.25 * H)]], 'width': R(0.025 * u), 'color': 'fur:-0.35', 'alpha': 0.45})
    elif p.get('hands', 'fingers') == 'paw':                    # a paw: a round mitt, short toe lobes, grooves between them
        hr *= 1.08
        hand = [{'ellipse': [R(hcx), R(hcy), R(hr * 0.95), R(hr * 0.85)]}]
        hand_layers, hand_lines = [{'shape': [{'ellipse': [R(hcx + hr * 0.25), R(hcy + hr * 0.05), R(hr * 0.6), R(hr * 0.55)]}], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2}], []
        nt = 4
        for i in range(nt):
            f = (i - (nt - 1) / 2) / ((nt - 1) / 2)
            tx, ty = hcx + f * hr * 0.6, hcy - hr * (0.72 - 0.1 * abs(f))
            hand.append({'circle': [R(tx), R(ty), R(hr * 0.3)]})
            if p['claws']:
                claw = [(tx - hr * 0.1, ty - hr * 0.22), (tx + hr * 0.1, ty - hr * 0.22), (tx, ty - hr * 0.5)]
                hand.append(_poly(claw)); hand_layers.append({'shape': [_poly(claw)], 'color': 'claw', 'lip': 0.4, 'shadow': 0.3})
            if i:
                gx = hcx + (f - 1 / ((nt - 1) / 2) / 2) * hr * 0.6
                hand_lines.append({'points': [[R(gx), R(hcy - hr * 0.35)], [R(gx), R(hcy - hr * 0.85)]], 'width': R(0.035 * u), 'color': 'fur:-0.45', 'alpha': 0.55})
        hand_lines.append({'points': [[R(hcx - hr * 0.6), R(hcy + hr * 0.55)], [R(hcx), R(hcy + hr * 0.72)], [R(hcx + hr * 0.6), R(hcy + hr * 0.55)]], 'width': R(0.03 * u), 'color': 'fur:0.3', 'alpha': 0.4})
    else:
        nc = max(1, int(p['claws']) or 3)                            # fingers (each with a claw when claws > 0)
        hand = [{'ellipse': [R(hcx), R(hcy), R(hr * 0.92), R(hr * 0.78)]}]
        hand_layers, hand_lines = [], []
        fw = hr * min(0.42, 1.25 / nf)                               # finger width
        for i in range(nf):
            f = (i - (nf - 1) / 2) / max(1, (nf - 1) / 2)            # -1 (inner) … 1 (outer)
            x0, y0 = hcx + f * hr * 0.5, hcy - hr * 0.35
            x1, y1 = hcx + f * hr * 0.56, hcy - hr * (1.08 - 0.18 * abs(f))
            hand.append({'capsule': [R(x0), R(y0), R(x1), R(y1), R(fw)]})
            hand_lines.append({'points': [[R(x0), R(y0 + hr * 0.12)], [R(x0 + (x1 - x0) * 0.4), R(y0 - (y0 - y1) * 0.4)]], 'width': R(0.03 * u), 'color': 'fur:-0.4', 'alpha': 0.45})
            if p['claws']:
                claw = [(x1 - fw * 0.42, y1 - fw * 0.1), (x1 + fw * 0.42, y1 - fw * 0.1), (x1 + f * fw * 0.25, y1 - fw * 1.25)]
                hand.append(_poly(claw)); hand_layers.append({'shape': [_poly(claw)], 'color': 'claw', 'lip': 0.4, 'shadow': 0.3})
        tx0, ty0 = hcx - hr * 0.7, hcy + hr * 0.05                    # the thumb, on the inner side
        tx1, ty1 = hcx - hr * 1.05, hcy - hr * 0.5
        hand.append({'capsule': [R(tx0), R(ty0), R(tx1), R(ty1), R(fw * 1.05)]})
        if p['claws']:
            claw = [(tx1 - fw * 0.35, ty1 + fw * 0.05), (tx1 + fw * 0.4, ty1 - fw * 0.2), (tx1 - fw * 0.2, ty1 - fw * 1.1)]
            hand.append(_poly(claw)); hand_layers.append({'shape': [_poly(claw)], 'color': 'claw', 'lip': 0.4, 'shadow': 0.3})
        hand_layers.insert(0, {'shape': [{'ellipse': [R(hcx + hr * 0.25), R(hcy - hr * 0.1), R(hr * 0.55), R(hr * 0.5)]}], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2})
    parts.append({'name': 'hand', 'mirror': True, 'parent': 'forearm', 'pivot': [R(wx), R(wy)], 'layer': 2.2, 'shape': hand,
                  'print': {'base': 'fur', 'finish': 'skin', 'layers': hand_layers, 'lines': hand_lines}})

    # ---- legs: thick thighs, shins, big clawed feet (behind the hip fringe) ---------------------------------------------
    lw = 0.95 * u * lt
    lx = hipw * 0.55
    knee = yh * 0.5
    foot_h = 0.32 * u
    thigh = [{'capsule': [R(lx), R(yh + 0.2 * u), R(lx * 1.05), R(knee), R(lw)]}]
    if 'knees' in fur:
        thigh.append(_poly([(lx + lw * 0.2, knee + lw * 0.6)] + teeth((lx + lw * 0.5, knee + lw * 0.5), (lx + lw * 0.45, knee - lw * 0.45), 2, 0.3 * u, out=1, seed=7.0) + [(lx, knee - lw * 0.3)]))
    parts.append({'name': 'thigh', 'mirror': True, 'parent': 'body', 'pivot': [R(lx), R(yh)], 'layer': -0.5, 'shape': thigh,
                  'print': {'base': 'fur', 'finish': 'skin', 'layers': [{'shape': [{'capsule': [R(lx + lw * 0.25), R(yh), R(lx * 1.05 + lw * 0.25), R(knee), R(lw * 0.45)]}], 'color': 'fur:-0.14', 'lip': 0.2, 'shadow': 0.2}]}})
    parts.append({'name': 'shin', 'mirror': True, 'parent': 'thigh', 'pivot': [R(lx * 1.05), R(knee)], 'layer': -0.6,
                  'shape': [{'poly': [[R(lx * 1.05 - lw * 0.42), R(knee)], [R(lx * 1.05 + lw * 0.42), R(knee)], [R(lx + lw * 0.4), R(foot_h * 1.4)], [R(lx - lw * 0.36), R(foot_h * 1.4)]]}],
                  'print': {'base': 'fur', 'finish': 'skin'}})
    fx, fr = lx + 0.15 * u, lw * 0.78
    foot = [{'ellipse': [R(fx), R(foot_h * 1.1), R(fr), R(foot_h * 1.1)]}]
    for i in range(3):
        tx = fx + fr * 0.6 * (i - 1)
        foot.append({'circle': [R(tx), R(max(foot_h * 0.62, fr * 0.36 + 0.01)), R(fr * 0.36)]})
    foot_layers = []
    foot_lines = [{'points': [[R(fx + d * fr * 0.3), R(foot_h * 1.1)], [R(fx + d * fr * 0.3), R(foot_h * 0.3)]], 'width': R(0.035 * u), 'color': 'fur:-0.45', 'alpha': 0.5} for d in (-1, 1)]
    for i in range(nc if p['claws'] else 0):
        x = fx + fr * 0.85 * ((i - (nc - 1) / 2) / max(1, (nc - 1) / 2)) * 0.75
        claw = [(x - fr * 0.13, foot_h * 0.4), (x + fr * 0.13, foot_h * 0.4), (x + fr * 0.1, 0.0)]
        foot_layers.append({'shape': [_poly(claw)], 'color': 'claw', 'lip': 0.4, 'shadow': 0.3})
    parts.append({'name': 'foot', 'mirror': True, 'parent': 'shin', 'pivot': [R(lx), R(foot_h + 0.15 * u)], 'layer': -0.3, 'shape': foot,
                  'print': {'base': 'fur:-0.08', 'finish': 'skin', 'layers': foot_layers, 'lines': foot_lines}})

    # ---- tail: a bushy plume out to one side, behind the body ------------------------------------------------------------
    if p['tail']:
        t = float(p['tail']) * u
        # a centreline from the hip out to the side, then curling UP; widths swell to a bushy middle, then a point
        cl = [(hipw * 0.45, yh + 0.45 * u, 0.4), (hipw + 0.7 * t, yh + 0.05 * t, 0.6), (hipw + 1.55 * t, yh + 0.35 * t, 0.85),
              (hipw + 2.05 * t, yh + 1.2 * t, 0.9), (hipw + 2.1 * t, yh + 2.15 * t, 0.65), (hipw + 1.8 * t, yh + 2.9 * t, 0.0)]
        inner, outer = [], []
        for i, (x, y, wd) in enumerate(cl):
            xa, ya = cl[max(0, i - 1)][:2]; xb, yb = cl[min(len(cl) - 1, i + 1)][:2]
            dx, dy = xb - xa, yb - ya; L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L                                  # left of the direction = inside of the curl
            inner.append((x + nx * wd * t * 0.5, y + ny * wd * t * 0.5)); outer.append((x - nx * wd * t * 0.5, y - ny * wd * t * 0.5))
        shag = [outer[0]]
        for i in range(1, len(outer)):                                # shards on the outside of the curl
            (xa, ya), (xb, yb) = outer[i - 1], outer[i]
            (ca, cb) = cl[i - 1][:2], cl[i][:2]
            mx, my = (xa + xb) / 2, (ya + yb) / 2; ox, oy = mx - (ca[0] + cb[0]) / 2, my - (ca[1] + cb[1]) / 2
            ol = math.hypot(ox, oy) or 1.0
            if 0 < i < len(outer) - 1:
                for fr_ in (0.3, 0.7):
                    px, py = xa + (xb - xa) * fr_, ya + (yb - ya) * fr_
                    shag.append((px + ox / ol * 0.32 * t, py + oy / ol * 0.32 * t)); shag.append((xa + (xb - xa) * (fr_ + 0.2), ya + (yb - ya) * (fr_ + 0.2)))
            shag.append((xb, yb))
        poly = shag + list(reversed(inner[:-1]))
        tip = [inner[3], outer[3], outer[4], outer[5], inner[4]]
        parts.append({'name': 'tail', 'parent': 'body', 'pivot': [R(cl[0][0]), R(cl[0][1])], 'layer': -1.2, 'shape': [_poly(poly)],
                      'print': {'base': 'fur', 'finish': 'skin', 'layers': [{'shape': [_poly(tip)], 'color': 'belly', 'lip': 0.3, 'shadow': 0.3}]}})

    # ---- face: eyes under the brow ridge, a mouth under the nose (the style's kinds) ------------------------------------
    f = p['face'] or {}
    e = dict(f.get('eyes') or {})
    estyle = e.get('style', st.get('eyes', 'kit'))
    eyes = {'at': [0, R(cy + 0.18 * hh)], 'gap': R(hw * 0.85), 'r': R(hh * 0.17 * e.get('size', 1)), 'parent': 'head', 'layer': 5,
            'iris': e.get('iris', 'iris'), 'skin': 'fur', **({'white': e['white']} if e.get('white') else {})}
    if estyle != 'kit': eyes.update({'style': estyle, 'tilt': e.get('tilt', 12)})
    mouth = {'at': [0, R(nose_y - 0.32 * hh)], 'w': R(mz * 1.2), 'parent': 'head', 'layer': 6, 'style': f.get('mouth', st.get('mouth', 'kit'))}

    # ---- poses: heavy and slow; claws up for menace, arms hanging for the hunch ----------------------------------------
    poses = {
        'neutral': {},
        'happy': {'eyes': 'happy', 'mouth': 'smile', 'rot': {'head': 4, 'armL': -6, 'armR': 6}},
        'talk': {'mouth': 'talk', 'rot': {'head': -3, 'armR': 16, 'forearmR': 35}},
        'sly': {'eyes': 'half', 'mouth': 'smile', 'look': [0.03, 0], 'rot': {'head': 8, 'armR': 18, 'forearmR': 70}, 'lean': 3},
        'surprised': {'mouth': 'o', 'rot': {'armL': -35, 'armR': 35, 'forearmL': -30, 'forearmR': 30, 'earL': -8, 'earR': 8}, 'lift': R(0.1 * u)},
        'sad': {'eyes': 'sleepy', 'mouth': 'frown', 'rot': {'head': -8, 'armL': 4, 'armR': -4, 'earL': 15, 'earR': -15}},
        'angry': {'eyes': 'half', 'mouth': 'open', 'rot': {'armL': -40, 'armR': 40, 'forearmL': -50, 'forearmR': 50, 'earL': 10, 'earR': -10}},
        'roar': {'eyes': 'half', 'mouth': 'open', 'rot': {'head': 6, 'armL': -75, 'armR': 75, 'forearmL': -45, 'forearmR': 45}, 'lift': R(0.15 * u)},
        'prowl': {'eyes': 'half', 'mouth': 'smile', 'rot': {'armL': -20, 'armR': 20, 'forearmL': 40, 'forearmR': -40, 'head': -6}, 'lean': 5},
        'sleep': {'eyes': 'closed', 'mouth': 'closed', 'rot': {'head': -12, 'earL': 10, 'earR': -10}},
        'point': {'mouth': 'talk', 'rot': {'armR': 90, 'forearmR': -10, 'head': 5}, 'look': [0.05, 0]},
    }
    if not p['ears']:
        for ps in poses.values():
            for k in ('earL', 'earR'): (ps.get('rot') or {}).pop(k, None)
    motions = {
        'walk': {'preset': 'biped_walk', 'hz': 1.4, 'step': R(0.18 * u), 'arm_swing': 12, 'sway': 2.2, 'bob': R(0.06 * u), 'feet': ['thighL', 'thighR'], 'arms': ['armL', 'armR']},
    }
    if p['tail']: motions['sway'] = {'preset': 'wiggle', 'parts': ['tail'], 'amp': 6, 'hz': 0.8}
    sheet = {'expressions': ['neutral', 'happy', 'talk', 'sly', 'surprised', 'sad', 'angry', 'sleep'],
             'actions': ['point', 'prowl', 'roar'], 'motions': ['walk']}
    return {'colors': {'ear': 'nose:0.45', 'paw': 'dark:-0.25'}, 'parts': parts, 'eyes': eyes, 'mouth': mouth, 'poses': poses, 'motions': motions, 'sheet': sheet}
