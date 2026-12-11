"""Kits: building blocks a character is COMPOSED of (references/character-yaml.md, "Kits"). Each kit reads the
character's style (presets/styles.yaml) for its defaults and the part it sits on (`on`) for its place and size, so
any head can take any face, hair, beard, moustache, hat. Nothing here is tied to a story.

    kits:
      - { kit: head, view: three_quarter, w: 1.0, h: 1.38 }
      - { kit: face, on: head, nose: ridge }
      - { kit: hair, on: head, colors: [a, b, c], toward: 172 }

A kit returns { parts, eyes, mouth, poses, motions, colors, sheet, print_add: [(part, {layers, lines})], remove }.
Kits run in a fixed order (head, face, hair, beard, mustache, hat), whatever order they are listed in.
"""
import copy, os

import studio_core as C
import studio_facegeom as G

STYLE_KEYS = ('cut', 'head', 'eyes', 'mouth', 'brows', 'nose', 'planes', 'tip', 'facet')


def load_styles():
    return C.load_yaml(os.path.join(C.SKILL, 'presets', 'styles.yaml'))


def resolve_style(name, where):
    styles = load_styles()
    if name not in styles:
        raise C.StudioError(f'{where}: unknown style "{name}" (have: {", ".join(styles)}; see presets/styles.yaml, ./studio catalog)')
    return dict(styles[name], name=name)


# ---- geometry helpers ------------------------------------------------------------------------------------------------
R = lambda v: round(v, 3)


def _map_pts(pts, f):
    return [[R(a) for a in f(x, y)] for x, y in pts]


def map_part(part, f, flip=False):
    """move / scale a part (shapes incl. strips, pivot, print, a generator's root / from) with f(x, y)"""
    q = copy.deepcopy(part)
    def prim(p):
        (kind, v), = p.items()
        if kind == 'poly': return {'poly': _map_pts(v, f)}
        if kind in ('ellipse', 'circle'):
            x, y = f(v[0], v[1]); return {kind: [R(x), R(y)] + list(v[2:])}
        if kind == 'capsule':
            (a, b), (c, d) = f(v[0], v[1]), f(v[2], v[3]); return {'capsule': [R(a), R(b), R(c), R(d), v[4]]}
        if kind == 'rect':
            (ax, ay), (bx, by) = f(v[0], v[1]), f(v[0] + v[2], v[1] + v[3])
            return {'rect': [R(min(ax, bx)), R(min(ay, by)), R(abs(bx - ax)), R(abs(by - ay))] + list(v[4:])}
        if kind in ('curve', 'strip'): return {kind: dict(v, points=_map_pts(v['points'], f))}
        return p
    if 'shape' in q: q['shape'] = [prim(p) for p in q['shape']]
    if 'pivot' in q: q['pivot'] = _map_pts([q['pivot']], f)[0]
    pr = q.get('print') or {}
    for L in pr.get('layers', []): L['shape'] = [prim(p) for p in L['shape']]
    for L in pr.get('lines', []): L['points'] = _map_pts(L['points'], f)
    for D in pr.get('dots', []): D['at'] = _map_pts(D['at'], f)
    g = q.get('generate')
    if g:
        if 'from' in g: g['from'] = _map_pts([g['from']], f)[0]
        rt = g.get('root')
        if isinstance(rt, list): g['root'] = _map_pts(rt, f)
        elif isinstance(rt, dict):
            a = list(rt['arc']); (cx, cy) = f(a[0], a[1]); a[0], a[1] = R(cx), R(cy); g['root'] = {'arc': a}
    return q


def translate(part, dx, dy):
    return map_part(part, lambda x, y: (x + dx, y + dy)) if (dx or dy) else part


def chaikin_closed(pts, n=2):
    for _ in range(n):
        out = []
        for i in range(len(pts)):
            (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
            out += [(0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by), (0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by)]
        pts = out
    return pts


def bbox_geom(part):
    """a part's box -> geom (centre, half sizes; a front view)"""
    from studio_characters import prim_points
    from studio_shapes import compile_prims
    pts = [pt for q in compile_prims(copy.deepcopy(part.get('shape') or [])) for pt in prim_points(q)]
    if not pts: raise C.StudioError(f'kit: part "{part.get("name")}" has no shape to sit on')
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return {'view': 'front', 'facing': 'right', 'cx': R((min(xs) + max(xs)) / 2), 'cy': R((min(ys) + max(ys)) / 2),
            'w': R((max(xs) - min(xs)) / 2), 'h': R((max(ys) - min(ys)) / 2), 'top': R(max(ys)), 'bottom': R(min(ys))}


def _place(parts, geom, unit=False):
    """kit parts drawn round (0, 0) (unit coordinates for a three-quarter head) -> mirrored for facing: left, moved
    to the head's centre"""
    if geom.get('view') == 'three_quarter' and geom.get('facing') == 'left': parts = G.mirror_x(parts)
    return [translate(p, geom['cx'], geom['cy']) for p in parts]


def _place_xy(xy, geom):
    x, y = xy
    if geom.get('view') == 'three_quarter' and geom.get('facing') == 'left': x = -x
    return [R(x + geom['cx']), R(y + geom['cy'])]


def _need(spec, key, kit):
    if spec.get(key) in (None, '', []): raise C.StudioError(f'kit {kit}: `{key}` is required (the design is yours: no default)')
    return spec[key]


# ---- head ---------------------------------------------------------------------------------------------------------------
def kit_head(spec, ctx):
    """a head card. { name: head, parent, at: [x, y], w, h, view: front | three_quarter, facing: right | left,
    shape: oval | angular | square | long (style.head), jaw: square | pointed | round, cheekbones, planes (style),
    color: skin, layer }. Three-quarter: drawn facing right; facing: left mirrors it (write angles as if right)."""
    st = ctx['style']
    view = spec.get('view', 'front'); facing = spec.get('facing', 'right')
    w, h = spec.get('w', 1.0 if view == 'three_quarter' else 1.5), spec.get('h', 1.38 if view == 'three_quarter' else 2.0)
    shape = spec.get('shape', st['head']); planes = spec.get('planes', st['planes'])
    name = spec.get('name', 'head'); col = spec.get('color', 'skin')
    if view == 'three_quarter':
        sx, sy = w / 1.0, h / 1.38
        pts = G.TQ_HEAD.get(spec.get('jaw', 'square'), G.TQ_HEAD['square'])
        if shape == 'oval': pts = chaikin_closed(pts, 2)
        layers = G.tq_head_layers()
        if not planes: layers = layers[1:2]                       # keep the far side in shade: it makes the turn
        pr = {'base': col, 'finish': 'skin', 'angle': 0.3, 'layers': layers, 'lines': []}
        part = G.scale_part({'name': name, 'pivot': [0, 0], 'layer': spec.get('layer', 0), 'shape': [{'poly': pts}], 'print': pr}, sx, sy)
    else:
        part = {'name': name, 'pivot': [0, 0], 'layer': spec.get('layer', 0),
                'shape': G.head_outline(w, h, shape, spec.get('jaw', 'square'), spec.get('cheekbones', True)),
                'print': {'base': col, 'finish': 'skin', 'angle': 0.3,
                          'layers': G.face_planes(w, h, 0, 0, angular=shape != 'oval') if planes else []}}
    ax, ay = spec.get('at', [0, 0])
    geom = {'view': view, 'facing': facing, 'w': w, 'h': h, 'cx': ax, 'cy': ay}
    parts = _place([part], geom)
    if spec.get('parent'): parts[0]['parent'] = spec['parent']
    parts[0]['pivot'] = spec.get('pivot', parts[0]['pivot'])
    ctx['geom'][name] = geom
    return {'parts': parts, 'colors': {'iris': f'{col}:-0.6', 'brow': f'{col}:-0.5', 'lips': f'{col}:-0.55'} if col == 'skin' else {}}


# ---- face -----------------------------------------------------------------------------------------------------------------
def kit_face(spec, ctx):
    """eyes, brows, nose, mouth (+ lower lip, ears) on a head. { on: head, eyes: { style (style.eyes), size, tilt,
    white, iris }, brows: soft | angular | heavy | none (style.brows), nose: button | ridge | none (style.nose; a CARD
    in three-quarter), mouth: kit | printed (style.mouth), lip, ears }. Poses: neutral happy talk angry sad surprised
    sleep. Replaces brow / nose parts already on that head."""
    st = ctx['style']; on = spec.get('on', 'head'); g = ctx['geom_of'](on)
    e = dict(spec.get('eyes') or {}); estyle = e.get('style', st['eyes'])
    brows_kind = spec.get('brows', st['brows']); nose = spec.get('nose', st['nose']); mstyle = spec.get('mouth', st['mouth'])
    if nose not in ('button', 'ridge', 'none', None, False):
        raise C.StudioError(f'kit face: nose "{nose}" (have: button, ridge, none; any other nose: a part of your own)')
    cut = spec.get('cut', st['cut'])
    has_brows = bool(brows_kind and brows_kind != 'none')
    out = {'parts': [], 'print_add': [], 'remove': [n for n in ('brow', 'browL', 'browR', 'nose') if n in ctx['names'] and ctx['parent_of'](n) == on]}
    w, h = g['w'], g['h']
    if g['view'] == 'three_quarter':
        sx, sy = w / 1.0, h / 1.38; k = (sx + sy) / 2
        unit = []
        if nose and nose != 'none':
            outline, pr = G.tq_nose(nose)
            unit.append({'name': 'nose', 'parent': on, 'pivot': [0.5, 0.2], 'layer': 7.6, 'shape': [{'poly': outline}], 'print': pr})
        er = 0.17 * e.get('size', 1)
        if has_brows:
            bw = {'heavy': 1.0, 'angular': 0.8, 'soft': 0.55}.get(brows_kind, 0.8)
            strip = lambda pts, w_, end, curl, side: {'strip': {'points': pts, 'width': R(w_ * bw), 'end': end, 'curl': curl, 'side': side,
                                                                **({'cut': 'angular', 'facet': 0.12} if cut == 'angular' else {})}}
            unit.append({'name': 'browL', 'parent': on, 'pivot': [0.4, 0.3], 'layer': 8,
                         'shape': [strip([(0.4, 0.3), (0.05, 0.45), (-0.4, 0.46), (-0.78, 0.66)], 0.28, 0.07, 0.19 if cut == 'angular' else 0.55, -1)],
                         'print': {'base': 'brow', 'finish': 'gradient'}})
            unit.append({'name': 'browR', 'parent': on, 'pivot': [0.52, 0.3], 'layer': 8,
                         'shape': [strip([(0.52, 0.3), (0.78, 0.4), (1.02, 0.46)], 0.22, 0.06, 0, 1)], 'print': {'base': 'brow', 'finish': 'gradient'}})
        if spec.get('lip'):
            unit.append({'name': 'lip', 'parent': on, 'pivot': [0.72, -0.8], 'layer': 7.05,
                         'shape': [{'poly': [(0.52, -0.76), (0.92, -0.76), (0.84, -0.86), (0.6, -0.86)]}], 'print': {'base': 'skin:-0.14', 'finish': 'gradient'}})
        if spec.get('ears'):
            unit.append({'name': 'ear', 'parent': on, 'pivot': [-0.62, 0], 'layer': -0.5,
                         'shape': [{'ellipse': [-0.8, 0.02, 0.16, 0.22]}], 'print': {'base': 'skin:-0.08', 'finish': 'skin'}})
        out['parts'] = _place([G.scale_part(q, sx, sy) for q in unit], g)
        eat = _place_xy([0.35 * sx, 0.12 * sy], g)
        eyes = {'at': eat, 'gap': R(0.76 * sx), 'r': R(er * k), 'parent': on, 'layer': 5, 'tilt': e.get('tilt', 2)}
        mouth = {'at': _place_xy([0.62 * sx, -0.72 * sy], g), 'w': R(0.4 * k), 'parent': on, 'layer': 7.2,
                 'facing': -1 if g['facing'] == 'left' else 1, 'pucker': [R(0.36 * sx * (-1 if g['facing'] == 'left' else 1)), R(-0.1 * sy)]}
    else:
        cx, cy = g['cx'], g['cy']
        if has_brows:
            prim = G.brow_strip(w, h, 0, 0, brows_kind if brows_kind in ('soft', 'heavy', 'angular') else 'angular')
            out['parts'].append(translate({'name': 'brow', 'mirror': True, 'parent': on, 'pivot': [R(w * 0.12), R(h * 0.34)], 'layer': 6,
                                           'shape': [G.cut_strip(prim, cut)], 'print': {'base': 'brow', 'finish': 'gradient'}}, cx, cy))
        if nose and nose != 'none':
            out['print_add'].append((on, {'layers': [translate({'print': {'layers': [L]}}, cx, cy)['print']['layers'][0] for L in G.front_nose(w, h, nose)]}))
        er = R(w * (0.24 if estyle == 'kit' else 0.2) * e.get('size', 1))
        if spec.get('lip'):
            out['parts'].append({'name': 'lip', 'parent': on, 'pivot': [cx, R(cy - h * 0.56)], 'layer': 5.9,
                                 'shape': [{'poly': [[R(cx - w * 0.17), R(cy - h * 0.53)], [R(cx + w * 0.17), R(cy - h * 0.53)], [R(cx + w * 0.12), R(cy - h * 0.58)], [R(cx - w * 0.12), R(cy - h * 0.58)]]}],
                                 'print': {'base': 'skin:-0.14', 'finish': 'gradient'}})
        if spec.get('ears'):
            out['parts'].append({'name': 'ear', 'mirror': True, 'parent': on, 'pivot': [R(cx + w * 0.95), cy], 'layer': -0.5,
                                 'shape': [{'ellipse': [R(cx + w * 1.02), R(cy + h * 0.02), R(w * 0.16), R(h * 0.2)]}], 'print': {'base': 'skin:-0.08', 'finish': 'skin'}})
        eyes = {'at': [cx, R(cy + h * 0.12)], 'gap': R(w * 0.78), 'r': er, 'parent': on, 'layer': 4, 'tilt': e.get('tilt', 8)}
        mouth = {'at': [cx, R(cy - h * 0.5)], 'w': R(w * (0.4 if mstyle == 'kit' else 0.55)), 'parent': on, 'layer': 6, 'facing': 0}
    eyes.update({'style': estyle, 'iris': e.get('iris', 'iris'), 'skin': 'skin', **({'white': e['white']} if e.get('white') else {})})
    if estyle == 'kit': eyes.pop('tilt', None); eyes.pop('style')
    mouth.update({'style': mstyle, 'ink': 'lips'})
    if mstyle == 'kit': mouth.pop('style')
    out.update(eyes=eyes, mouth=mouth, poses=face_poses(has_brows), sheet={'expressions': ['neutral', 'happy', 'talk', 'angry', 'sad', 'surprised', 'sleep']})
    out['colors'] = {'iris': 'skin:-0.6', 'brow': 'skin:-0.5', 'lips': 'skin:-0.55'}
    return out


def face_poses(brows):
    br = lambda k: {'rot': {'browL': -k, 'browR': k}} if brows else {}
    return {
        'neutral': {},
        'happy': {'eyes': 'happy', 'mouth': 'smile', 'rot': {}},
        'talk': {'mouth': 'talk', **br(4)},
        # brows pin at their INNER end: browL -, browR + lift the outer ends (cross); the opposite lifts the inner (sad)
        'angry': {'eyes': 'half', 'mouth': 'frown', **br(14)},
        'sad': {'eyes': 'sleepy', 'mouth': 'frown', **br(-12)},
        'surprised': {'mouth': 'o', **({'move': {'browL': [0, 0.15], 'browR': [0, 0.15]}} if brows else {})},
        'sleep': {'eyes': 'closed', 'mouth': 'closed'},
    }


# ---- hair, beard, moustache ------------------------------------------------------------------------------------------------
def kit_hair(spec, ctx):
    """strands round a head. { on: head, colors: [back … front] (required), count (back row), length, width, toward,
    lean, fan, wave, curl, tip, crest (locks over the hairline), arc: [from, to], cut (style.cut), mass, seed, layer }.
    With `toward` (always in three-quarter) one row per colour, back to front, each shorter, narrower, nearer the crown;
    without it (front view) the plain strands keys (angle, flow, rows, row_scale …) apply. Motion: hair_flow."""
    st = ctx['style']; on = spec.get('on', 'head'); g = ctx['geom_of'](on)
    hair = dict(spec); _need(hair, 'colors', 'hair')
    hair.setdefault('cut', st['cut'])
    if hair['cut'] != 'angular': hair.setdefault('curl', [0.0, 0.2])     # smooth locks with big curls read as tentacles
    if st.get('tip') is not None and 'end' not in hair: hair.setdefault('tip', st['tip'])
    w, h = g['w'], g['h']
    if g['view'] == 'three_quarter':
        sx, sy = w / 1.0, h / 1.38; k = (sx + sy) / 2
        hair.setdefault('length', [R(2.4 * k), R(3.0 * k)]); hair.setdefault('width', [R(0.9 * k), R(1.1 * k)]); hair.setdefault('arc', [60, 215])
        unit = [dict(G.swept_strands(hair, hair['cut'], [R(0.05 * sx), R(0.1 * sy), R(0.72 * sx), R(1.0 * sy), 60, 215], spec.get('layer', -4), 'hair'), parent=on)]
        if hair.get('crest'):
            unit.append({'name': 'crest', 'parent': on, 'layer': 1, 'generate': {
                'kind': 'strands', 'root': [[R(0.55 * sx), R(1.25 * sy)], [R(-0.25 * sx), R(1.3 * sy)]], 'count': int(hair['crest']), 'rows': 1,
                'angle': [125, 160], 'toward': hair.get('toward', 175), 'lean': 0.5, 'fan': 0.2, 'wave': 0.1, 'length': [R(1.0 * k), R(1.5 * k)],
                'width': R(0.42 * k), 'curl': 0.25, 'colors': list(reversed(hair['colors'][1:])) or hair['colors'], 'cut': hair['cut'], 'seed': hair.get('seed', 11) + 1,
                **({'tip': hair['tip']} if 'tip' in hair else {})}})
        parts = _place(unit, g)
    else:
        arc = [0, R(h * 0.05), R(max(w, h) * 0.72), 165, 15]
        if 'toward' in hair:
            hair.setdefault('length', [R(h * 0.55), R(h * 0.95)]); hair.setdefault('width', [R(w * 0.5), R(w * 0.75)])
            part = dict(G.swept_strands(hair, hair['cut'], arc, spec.get('layer', -1), 'hair'), parent=on)
        else:
            gen = {'kind': 'strands', 'root': {'arc': arc}, 'angle': hair.get('angle', 'radial'), 'flow': hair.get('flow', 0),
                   'count': hair.get('count', 9), 'rows': hair.get('rows', 2), 'length': hair.get('length', [R(h * 0.55), R(h * 0.95)]),
                   'width': hair.get('width', [R(w * 0.5), R(w * 0.75)]), 'bend': hair.get('bend', 0.2), 'curl': hair.get('curl', [0.2, 0.5]),
                   'colors': hair['colors'], 'seed': hair.get('seed', 11), 'cut': hair['cut'],
                   **{kk: hair[kk] for kk in ('mass', 'jitter', 'end', 'tip', 'row_scale', 'row_inset', 'profile', 'facet') if kk in hair}}
            part = {'name': 'hair', 'parent': on, 'layer': spec.get('layer', -1), 'generate': gen}
        parts = _place([part], g)
    return {'parts': parts, 'motions': {'hair_flow': {'preset': 'wiggle', 'parts': ['hair_*'], 'amp': 3 if hair.get('toward') is not None else 6, 'hz': 0.6, 'phase_step': 0.5}}}


def kit_beard(spec, ctx):
    """strands from the jaw. { on: head, colors: [back … front] (required), count, length, width, toward, lean, fan,
    wave, angle, curl, tip, cut, seed }. Motion: beard_flow."""
    st = ctx['style']; on = spec.get('on', 'head'); g = ctx['geom_of'](on)
    b = dict(spec); _need(b, 'colors', 'beard'); cut = b.get('cut', st['cut'])
    if cut != 'angular': b.setdefault('curl', [0.0, 0.2])
    tip = b.get('tip', st.get('tip'))
    w, h = g['w'], g['h']
    if g['view'] == 'three_quarter':
        sx, sy = w / 1.0, h / 1.38; k = (sx + sy) / 2
        cols = b['colors']; rows = []
        L0 = b.get('length', [R(2.0 * k), R(2.7 * k)]); W0 = b.get('width', [R(0.72 * k), R(0.88 * k)])
        for i in range(int(b.get('rows', len(cols)))):
            rows.append({'count': max(2, int(b.get('count', 6)) - i), 'color': cols[i % len(cols)], 'length': [R(v * 0.8 ** i) for v in L0],
                         'width': [R(v * 0.83 ** i) for v in W0], 'layer': i})
        gen = {'kind': 'strands', 'root': {'arc': [R(0.13 * sx), R(-0.62 * sy), R(0.75 * sx), R(0.48 * sy), 185, 350]}, 'rows': rows,
               'angle': b.get('angle', [-95, -70]), 'cut': cut, 'mix': False, 'colors': cols, 'seed': b.get('seed', 13),
               'curl': b.get('curl', [0.17, 0.33]), 'mass': b.get('mass', False)}
        if tip is not None: gen['tip'] = tip
        if 'toward' in b: gen.update(toward=b['toward'], lean=b.get('lean', 0.05), fan=b.get('fan', 0.6), wave=b.get('wave', 0.14))
        for kk in ('jitter', 'profile', 'facet', 'end', 'highlight'):
            if kk in b: gen[kk] = b[kk]
        parts = _place([{'name': 'beard', 'parent': on, 'layer': 2, 'generate': gen}], g)
    else:
        gen = {'kind': 'strands', 'root': {'arc': [0, R(-h * 0.15), R(h * 0.62), -150, -30]}, 'angle': b.get('angle', [-125, -55]), 'flow': b.get('flow', 0),
               'count': b.get('count', 7), 'rows': b.get('rows', 2), 'length': b.get('length', [R(h * 0.6), R(h * 1.0)]),
               'width': b.get('width', [R(w * 0.45), R(w * 0.65)]), 'bend': b.get('bend', 0.15), 'curl': b.get('curl', [0.15, 0.4]),
               'colors': b['colors'], 'seed': b.get('seed', 13), 'cut': cut,
               **{kk: b[kk] for kk in ('mass', 'jitter', 'end', 'row_scale', 'row_inset', 'profile', 'facet', 'toward', 'lean', 'fan', 'wave') if kk in b}}
        if tip is not None and 'end' not in b: gen['tip'] = tip
        parts = _place([{'name': 'beard', 'parent': on, 'layer': 3, 'generate': gen}], g)
    return {'parts': parts, 'motions': {'beard_flow': {'preset': 'wiggle', 'parts': ['beard_*'], 'amp': 3 if 'toward' in b else 5, 'hz': 0.5, 'phase_step': 0.6}}}


def kit_mustache(spec, ctx):
    """a moustache under the nose. { on: head, color (required), length (1.3), width (0.34), curl (0.75), cut }.
    In three-quarter the near half is long, the far half short, and the mouth moves under it."""
    st = ctx['style']; on = spec.get('on', 'head'); g = ctx['geom_of'](on)
    col = _need(spec, 'color', 'mustache'); cut = spec.get('cut', st['cut'])
    w, h = g['w'], g['h']
    if g['view'] == 'three_quarter':
        sx, sy = w / 1.0, h / 1.38; k = (sx + sy) / 2
        kk = 0.35 if cut == 'angular' else 1.0
        ml = spec.get('length', 1.3) / 1.3; mw = spec.get('width', 0.34)
        ms = lambda pts, w_, end, curl, side: {'strip': {'points': pts, 'width': w_, 'end': end, 'curl': R(curl * kk), 'side': side, **({'cut': 'angular'} if cut == 'angular' else {})}}
        unit = [{'name': 'mustacheL', 'parent': on, 'pivot': [0.74, -0.5], 'layer': 7.5,
                 'shape': [ms([(0.74, -0.5), (0.4, -0.64), (-0.02 * ml, -0.76), (0.74 - 1.29 * ml, -0.72)], mw, 0.06, spec.get('curl', 0.75), -1)],
                 'print': {'base': col, 'finish': 'gradient'}},
                {'name': 'mustacheR', 'parent': on, 'pivot': [0.82, -0.52], 'layer': 7.5,
                 'shape': [ms([(0.82, -0.52), (1.04, -0.64), (1.26, -0.66)], R(mw * 0.7), 0.05, spec.get('curl', 0.75) * 0.8, 1)],
                 'print': {'base': col, 'finish': 'gradient'}}]
        out = {'parts': _place([G.scale_part(q, sx, sy) for q in unit], g)}
        if ctx.get('mouth'):            # the closed mouth hides under it; pursed lips push out below it
            m = ctx['mouth']; sgn = -1 if g['facing'] == 'left' else 1
            m.update(at=_place_xy([0.72 * sx, -0.68 * sy], g), w=R(0.6 * k), pucker=[R(0.36 * sx * sgn), R(-0.24 * sy)])
        return out
    L, mw = spec.get('length', w * 0.9), spec.get('width', w * 0.22)
    part = {'name': 'mustache', 'mirror': True, 'parent': on, 'pivot': [R(w * 0.04), R(-h * 0.33)], 'layer': 7,
            'shape': [{'strip': {'points': [[R(w * 0.02), R(-h * 0.33)], [R(w * 0.3), R(-h * 0.42)], [R(L), R(-h * 0.36)]], 'width': R(mw), 'end': R(mw * 0.15),
                                 'curl': spec.get('curl', 0.6), 'side': 1, 'cut': cut}}],
            'print': {'base': col, 'finish': 'gradient'}}
    return {'parts': [translate(part, g['cx'], g['cy'])]}


# ---- garments ---------------------------------------------------------------------------------------------------------------
def kit_hat(spec, ctx):
    """a hat on a head. { on: head, type: brim | cap | pointed | hood, color (required), band (color:-0.3), size (1) }.
    It can be hidden by a pose (hat_off)."""
    on = spec.get('on', 'head'); g = ctx['geom_of'](on)
    col = _need(spec, 'color', 'hat'); band = spec.get('band', f'{col}:-0.3'); t = spec.get('type', 'brim'); s = spec.get('size', 1.0)
    cx, cy, w, h = g['cx'], g['cy'], g['w'] * s, g['h'] * s
    base_y = R(cy + h * 0.55)
    if t == 'brim':
        shape = [{'ellipse': [cx, base_y, R(w * 1.45), R(h * 0.14)]}, {'rect': [R(cx - w * 0.72), base_y, R(w * 1.44), R(h * 0.62), R(w * 0.12)]}]
        layers = [{'shape': [{'rect': [R(cx - w * 0.72), R(base_y + h * 0.04), R(w * 1.44), R(h * 0.13)]}], 'color': band, 'lip': 0.4}]
    elif t == 'cap':
        shape = [{'ellipse': [cx, R(base_y + h * 0.12), R(w * 0.95), R(h * 0.42)]}, {'ellipse': [R(cx + w * 0.55), base_y, R(w * 0.65), R(h * 0.1)]}]
        layers = [{'shape': [{'ellipse': [R(cx + w * 0.55), base_y, R(w * 0.65), R(h * 0.1)]}], 'color': band, 'lip': 0.4}]
    elif t == 'pointed':
        shape = [{'poly': [[R(cx - w * 0.95), base_y], [R(cx + w * 0.95), base_y], [R(cx + w * 0.15), R(base_y + h * 1.3)]]}, {'ellipse': [cx, base_y, R(w * 1.05), R(h * 0.12)]}]
        layers = [{'shape': [{'ellipse': [cx, base_y, R(w * 1.05), R(h * 0.12)]}], 'color': band, 'lip': 0.4}]
    elif t == 'hood':
        shape = [{'ellipse': [cx, R(cy + h * 0.1), R(w * 1.22), R(h * 1.18)]}]
        layers = []
        return {'parts': [{'name': 'hat', 'parent': on, 'pivot': [cx, cy], 'layer': -0.6, 'toggle': True, 'shape': shape,
                           'print': {'base': col, 'finish': 'gradient'}}], 'poses': {'hat_off': {'hide': ['hat']}}}
    else:
        raise C.StudioError(f'kit hat: type "{t}" (have: brim, cap, pointed, hood)')
    return {'parts': [{'name': 'hat', 'parent': on, 'pivot': [cx, base_y], 'layer': 9, 'toggle': True, 'shape': shape,
                       'print': {'base': col, 'finish': 'gradient', 'layers': layers}}], 'poses': {'hat_off': {'hide': ['hat']}}}


KITS = {'head': kit_head, 'face': kit_face, 'hair': kit_hair, 'beard': kit_beard, 'mustache': kit_mustache, 'hat': kit_hat}
ORDER = {'head': 0, 'face': 1, 'hair': 2, 'beard': 3, 'mustache': 4, 'hat': 5}


def _merge_pose(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if k in ('rot', 'move', 'states') and isinstance(out.get(k), dict): out[k] = dict(out[k], **v)
        elif k in ('show', 'hide') and isinstance(out.get(k), list): out[k] = out[k] + [x for x in v if x not in out[k]]
        else: out[k] = copy.deepcopy(v)
    return out


def apply_kits(kits, base, style, where):
    """run a character's kits on its parts so far (base = { parts, eyes, mouth, poses, motions, colors, sheet })"""
    if not kits: return base
    if style is None:
        raise C.StudioError(f'{where}: kits need a `style` (have: {", ".join(load_styles())}): take it from the design direction, or ask the user')
    parts = list(base['parts'])
    ctx = {'style': style, 'geom': {}, 'mouth': copy.deepcopy(base.get('mouth')), 'eyes': base.get('eyes')}
    by = lambda: {p.get('name'): p for p in parts}
    def geom_of(name):
        if name in ctx['geom']: return ctx['geom'][name]
        p = by().get(name)
        if not p: raise C.StudioError(f'{where}: a kit sits on "{name}", which does not exist (parts: {", ".join(n for n in by() if n)})')
        g = bbox_geom(p)
        if p.get('view'): g['view'] = p['view']
        return g
    ctx['geom_of'] = geom_of
    out = dict(base); out['poses'] = dict(base.get('poses') or {}); out['motions'] = dict(base.get('motions') or {})
    out['colors'] = dict(base.get('colors') or {}); out['sheet'] = copy.deepcopy(base.get('sheet') or {})
    for i, spec in sorted(enumerate(kits), key=lambda t: (ORDER.get(t[1].get('kit'), 5), t[0])):
        kind = spec.get('kit')
        if kind not in KITS: raise C.StudioError(f'{where}: unknown kit "{kind}" (have: {", ".join(KITS)})')
        ctx['names'] = set(by()); ctx['part'] = by()
        ctx['parent_of'] = lambda n: (by().get(n) or {}).get('parent')
        try:
            r = KITS[kind](spec, ctx)
        except C.StudioError as e:
            raise C.StudioError(f'{where}: {e}')
        rm = set(r.get('remove') or [])
        parts = [p for p in parts if p.get('name') not in rm]
        names = {p.get('name') for p in parts}
        for p in r.get('parts', []):
            if p['name'] in names: raise C.StudioError(f'{where}: kit {kind} makes "{p["name"]}", which already exists (give the kit another `name`, or remove the old part)')
            parts.append(p)
        for tgt, add in r.get('print_add') or []:
            tp = by().get(tgt)
            if tp is None: continue
            pr = tp.setdefault('print', {})
            for key in ('layers', 'lines'):
                if add.get(key): pr[key] = list(pr.get(key) or []) + add[key]
        if r.get('eyes'): out['eyes'] = r['eyes']; ctx['eyes'] = r['eyes']
        if r.get('mouth'): ctx['mouth'] = r['mouth']
        for n, ps in (r.get('poses') or {}).items(): out['poses'][n] = _merge_pose(out['poses'].get(n, {}), ps)
        out['motions'].update(r.get('motions') or {})
        for k, v in (r.get('colors') or {}).items(): out['colors'].setdefault(k, v)
        for k in ('expressions', 'actions'):
            for n in (r.get('sheet') or {}).get(k, []):
                lst = out['sheet'].setdefault(k, [])
                if n not in lst: lst.append(n)
    out['parts'] = parts
    out['mouth'] = ctx['mouth']
    return out


def catalog_text():
    """the catalog: styles, kits, recipes, generators (written by ./studio catalog)"""
    import studio_recipes as A, studio_shapes as S
    lines = ['# Catalog (generated by ./studio catalog: do not edit)', '',
             'Pick a STYLE from the design direction, then COMPOSE the character: a recipe (`base:`) or free parts for the',
             'body, then kits for the head, face, hair, hat. Every kit param overrides the style.', '',
             '## Styles (presets/styles.yaml)', '']
    for n, st in load_styles().items():
        lines.append(f'- `{n}`: {st.get("description", "")}')
        lines.append('  ' + ', '.join(f'{k}: {st[k]}' for k in STYLE_KEYS if k in st))
    lines += ['', '## Kits (`kits: [{ kit: <name>, on: <part>, … }]`)', '']
    for n, fn in KITS.items():
        lines.append(f'### `{n}`'); lines.append(''); lines.append(' '.join((fn.__doc__ or '').split())); lines.append('')
    lines += ['## Recipes (`base:`)', '']
    for n, fn in A.RECIPES.items():
        lines.append(f'- `{n}`: ' + ' '.join((fn.__doc__ or '').split()))
    lines += ['', '## Generators (`generate: { kind: … }`)', '']
    for n, fn in S.GENERATORS.items():
        lines.append(f'### `{n}`'); lines.append(''); lines.append(' '.join((fn.__doc__ or '').split())); lines.append('')
    return '\n'.join(lines) + '\n'
