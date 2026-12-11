"""Geometry the head / face / hair kits share (studio_kits.py): head outlines and their printed planes, the
three-quarter head and nose, brow strips, hair rows, scaling and mirroring of parts. Shapes only: no colours beyond
shades of the head's own `skin`, no content."""

R = lambda v: round(v, 3)


def head_outline(w, h, shape='angular', jaw='square', cheekbones=True, cx=0.0, cy=0.0):
    """a faceted head outline (paper cut with corners), or an oval; (cx, cy) its centre, w / h half-sizes"""
    if shape == 'oval':
        return [{'ellipse': [cx, cy, R(w), R(h)]}]
    cb = 1.0 if cheekbones else 0.9
    jaw_pts = {'square': [(0.8, -0.72), (0.34, -1.0)], 'pointed': [(0.6, -0.62), (0.0, -1.06)], 'round': [(0.74, -0.72), (0.3, -0.98)]}[jaw]
    right = [(0.28, 1.0), (0.62, 0.93), (0.88, 0.7), (1.0, 0.3), (cb, -0.12)] + jaw_pts
    if shape == 'long': right = [(x * 0.9, y * 1.08) for x, y in right]
    if shape == 'square': right = [(min(1.0, x * 1.08), y) for x, y in right]
    pts = right + [(-x, y) for x, y in reversed(right) if x > 0.001]
    if jaw == 'pointed': pts = [p for p in pts if not (abs(p[0]) < 0.001 and p[1] < -1.0)]
    return [{'poly': [[R(cx + x * w), R(cy + y * h)] for x, y in pts]}]


def face_planes(w, h, cx, cy, angular=False, skin='skin'):
    """the printed planes of a front head: a shadow side, a lit cheekbone (+ angular: a lit forehead, eye sockets,
    a lit chin)"""
    X = lambda x: R(cx + x * w); Y = lambda y: R(cy + y * h)
    layers = [
        {'shape': [{'poly': [[X(0.05), Y(0.95)], [X(0.86), Y(0.76)], [X(1.0), Y(0.28)], [X(0.95), Y(-0.15)], [X(0.72), Y(-0.7)], [X(0.25), Y(-0.95)], [X(0.12), Y(-0.3)], [X(0.2), Y(0.1)]]}],
         'color': f'{skin}:-0.2', 'lip': 0.3, 'shadow': 0.3},                        # the shadow side (key from the left)
        {'shape': [{'poly': [[X(-0.75), Y(0.2)], [X(-0.42), Y(0.05)], [X(-0.55), Y(-0.28)], [X(-0.9), Y(-0.1)]]}],
         'color': f'{skin}:0.18', 'lip': 0.5, 'shadow': 0.2},                        # the lit cheekbone
    ]
    if angular:
        layers = [
            {'shape': [{'poly': [[X(-0.7), Y(0.9)], [X(0.2), Y(0.98)], [X(0.55), Y(0.62)], [X(-0.6), Y(0.5)]]}], 'color': f'{skin}:0.12', 'lip': 0.3},
        ] + layers + [
            {'shape': [{'poly': [[X(-0.92), Y(0.36)], [X(-0.1), Y(0.3)], [X(0), Y(0.18)], [X(0.1), Y(0.3)], [X(0.92), Y(0.36)], [X(0.85), Y(-0.02)], [X(0.45), Y(-0.12)], [X(0.08), Y(0.02)], [X(-0.08), Y(0.02)], [X(-0.45), Y(-0.12)], [X(-0.85), Y(-0.02)]]}],
             'color': f'{skin}:-0.16', 'lip': 0.2, 'shadow': 0.3},
            {'shape': [{'poly': [[X(-0.3), Y(-0.78)], [X(0.12), Y(-0.74)], [X(0.22), Y(-0.98)], [X(-0.2), Y(-1.0)]]}], 'color': f'{skin}:0.14', 'lip': 0.4},
        ]
    return layers


def front_nose(w, h, nose):
    """a front-view nose printed on the head: a lit ridge and its shadow, or (button) a small round tip"""
    X = lambda x: R(x * w); Y = lambda y: R(y * h)
    if nose == 'button':
        return [{'shape': [{'ellipse': [0, Y(-0.2), R(w * 0.16), R(h * 0.07)]}], 'color': 'skin:0.08', 'lip': 0.6, 'shadow': 0.5}]
    tip = -0.25
    return [{'shape': [{'poly': [[X(-0.07), Y(0.4)], [X(0.07), Y(0.4)], [X(0.17), Y(tip)], [X(0.02), Y(tip - 0.06)], [X(-0.13), Y(tip)]]}],
             'color': 'skin:0.28', 'lip': 0.8, 'shadow': 0.8},
            {'shape': [{'poly': [[X(0.07), Y(0.32)], [X(0.22), Y(tip + 0.02)], [X(0.05), Y(tip - 0.07)]]}],
             'color': 'skin:-0.42', 'lip': 0.2, 'shadow': 0.4}]


def cut_strip(prim, cut):
    if cut == 'angular' and 'strip' in prim: prim['strip'].update(cut='angular', end=0.0)
    return prim


def brow_strip(w, h, cx, cy, style):
    """the RIGHT brow as a strip (mirrored by the compiler): inner end near the nose"""
    X = lambda x: R(cx + x * w); Y = lambda y: R(cy + y * h)
    if style == 'soft':
        return {'strip': {'points': [[X(0.12), Y(0.36)], [X(0.38), Y(0.46)], [X(0.66), Y(0.4)]], 'width': R(w * 0.1), 'end': R(w * 0.05)}}
    if style == 'heavy':
        return {'strip': {'points': [[X(0.1), Y(0.33)], [X(0.4), Y(0.43)], [X(0.72), Y(0.4)]], 'width': R(w * 0.2), 'end': R(w * 0.08)}}
    return {'strip': {'points': [[X(0.1), Y(0.31)], [X(0.42), Y(0.44)], [X(0.74), Y(0.36)]], 'width': R(w * 0.16), 'end': R(w * 0.04)}}   # angular


# ---- three-quarter view: drawn facing RIGHT in unit coordinates (head half-width 1.0, half-height 1.38) -----------------
TQ_HEAD = {'square': [(-0.3, 1.38), (0.35, 1.38), (0.8, 1.12), (0.98, 0.62), (1.06, 0.36), (0.98, 0.16), (1.02, -0.1), (1.04, -0.42), (0.99, -0.62),
                      (1.0, -0.96), (0.8, -1.2), (0.35, -1.3), (-0.35, -1.06), (-0.75, -0.55), (-0.92, 0.0), (-0.87, 0.6), (-0.66, 1.12)]}
TQ_HEAD['pointed'] = TQ_HEAD['square'][:9] + [(0.98, -0.94), (0.72, -1.24), (0.42, -1.4), (-0.3, -1.05)] + TQ_HEAD['square'][13:]
TQ_HEAD['round'] = TQ_HEAD['square'][:9] + [(0.98, -0.92), (0.75, -1.18), (0.3, -1.3), (-0.4, -1.0)] + TQ_HEAD['square'][13:]
TQ_TIPS = {'ridge': [(0.9, -0.3), (0.98, -0.42), (0.96, -0.48)], 'button': [(0.82, -0.3), (0.94, -0.38), (0.9, -0.5)]}


def tq_nose(nose):
    """the nose card (3/4): its bridge between the eyes covers the far eye's inner corner; a shade side, a wing, a nostril"""
    tip = TQ_TIPS.get(nose, TQ_TIPS['ridge'])
    outline = [(0.4, 0.3), (0.5, 0.3), (0.55, 0.16), (0.74, -0.06)] + tip + [(0.92, -0.5), (0.8, -0.5), (0.68, -0.53), (0.52, -0.51),
                                                                       (0.4, -0.44), (0.38, -0.32), (0.44, -0.22), (0.45, 0.0), (0.42, 0.16)]
    shade = [(0.5, 0.3), (0.55, 0.16), (0.74, -0.06)] + tip + [(tip[2][0] - 0.14, -0.38), (0.68, -0.14), (0.52, 0.1)]
    return outline, {'base': 'skin', 'finish': 'skin', 'angle': 0.3, 'layers': [
        {'shape': [{'poly': shade}], 'color': 'skin:-0.24', 'lip': 0.3, 'shadow': 0.3},
        {'shape': [{'poly': [(0.36, -0.3), (0.5, -0.26), (0.62, -0.34), (0.62, -0.48), (0.5, -0.52), (0.38, -0.46)]}], 'color': 'skin:-0.02', 'lip': 0.7, 'shadow': 0.6},
        {'shape': [{'ellipse': [0.74, -0.48, 0.08, 0.035, -0.15]}], 'color': 'skin:-0.62', 'lip': 0.1, 'shadow': 0.1}],
        'lines': [{'points': [(0.46, 0.22), (0.52, 0.0), (0.72, -0.2), tip[1]], 'width': 0.05, 'color': 'skin:0.3', 'alpha': 0.7}]}


def tq_head_layers():
    """the printed planes of a three-quarter head: a lit forehead, the far side in shade, eye sockets, a lit
    cheekbone, a shade under the mouth"""
    L = lambda pts, k, lip, sh=0.0: {'shape': [{'poly': pts}], 'color': f'skin:{k}', 'lip': lip, **({'shadow': sh} if sh else {})}
    return [
        L([(-0.6, 1.18), (0.5, 1.28), (0.78, 0.78), (-0.62, 0.7)], 0.1, 0.3),
        L([(0.6, 1.2), (0.98, 0.62), (1.06, 0.36), (0.98, 0.16), (1.02, -0.1), (1.04, -0.42), (0.99, -0.62), (1.0, -0.96),
           (0.8, -1.2), (0.7, -0.62), (0.8, -0.2), (0.86, 0.26), (0.74, 0.8)], -0.2, 0.3, 0.3),
        L([(-0.36, 0.36), (0.98, 0.34), (0.98, -0.04), (0.5, -0.1), (-0.3, -0.08), (-0.4, 0.1)], -0.2, 0.2, 0.3),
        L([(-0.78, -0.02), (-0.1, -0.12), (0.32, -0.32), (-0.62, -0.5)], 0.16, 0.5, 0.2),
        L([(0.3, -0.5), (0.95, -0.5), (0.98, -0.95), (0.6, -1.15), (0.3, -0.95)], -0.12, 0.2),
    ]


# ---- scaling and mirroring -----------------------------------------------------------------------------------------------
def scale_part(part, sx, sy):
    """scale a part written in unit coordinates (shapes, pivot, print) by sx, sy"""
    P = lambda pts: [[R(x * sx), R(y * sy)] for x, y in pts]
    k = (sx + sy) / 2
    def prim(q):
        (kind, v), = q.items()
        if kind == 'poly': return {'poly': P(v)}
        if kind == 'ellipse': return {'ellipse': [R(v[0] * sx), R(v[1] * sy), R(v[2] * sx), R(v[3] * sy)] + list(v[4:])}
        if kind == 'strip': return {'strip': dict(v, points=P(v['points']), width=R(v['width'] * k), **({'end': R(v['end'] * k)} if 'end' in v else {}))}
        return q
    out = dict(part)
    if 'shape' in out: out['shape'] = [prim(q) for q in out['shape']]
    if 'pivot' in out: out['pivot'] = P([out['pivot']])[0]
    pr = out.get('print')
    if pr:
        pr = dict(pr)
        pr['layers'] = [dict(L, shape=[prim(q) for q in L['shape']]) for L in pr.get('layers', [])]
        pr['lines'] = [dict(L, points=P(L['points']), width=R(L.get('width', 0.04) * k)) for L in pr.get('lines', [])]
        out['print'] = pr
    return out


def mirror_x(obj):
    """facing left: mirror a part list (and the eyes / mouth / generator specs in it) across x = 0"""
    if isinstance(obj, list): return [mirror_x(v) for v in obj]
    if not isinstance(obj, dict): return obj
    out = {}
    for k, v in obj.items():
        if k in ('points', 'poly', 'at', 'pivot', 'from', 'pucker') and isinstance(v, list) and v and isinstance(v[0], (int, float)): out[k] = [-v[0]] + list(v[1:])
        elif k in ('points', 'poly') and isinstance(v, list): out[k] = [[-x, y] for x, y in v]
        elif k == 'ellipse': out[k] = [-v[0]] + list(v[1:4]) + ([-v[4]] if len(v) > 4 else [])
        elif k == 'root' and isinstance(v, list): out[k] = [[-x, y] for x, y in v]
        elif k == 'arc': out[k] = ([-v[0]] + list(v[1:-2]) + [180 - v[-2], 180 - v[-1]]) if len(v) >= 5 else [180 - v[0], 180 - v[1]]
        elif k in ('toward', 'direction'): out[k] = 180 - v
        elif k == 'angle' and isinstance(v, list): out[k] = [180 - a for a in v]
        elif k in ('flow', 'rest'): out[k] = -v
        elif k == 'side' and v in (1, -1): out[k] = -v
        elif k == 'facing' and v in (1, -1): out[k] = -v
        else: out[k] = mirror_x(v)
    return out


# ---- hair rows -------------------------------------------------------------------------------------------------------------
def swept_strands(spec, cut, arc, layer, name):
    """strands round an arc, swept one way: one row per colour, back to front, each shorter, narrower, nearer the
    top. spec: { colors (back row first), rows, count (back row), length [a, b], width [a, b], curl, toward, lean,
    fan, wave, angle, flow, arc: [from, to], seed, … }"""
    cols = spec['colors']
    nrows = int(spec.get('rows', len(cols)))
    a_from, a_to = spec.get('arc', arc[-2:])
    step = 1 if a_to >= a_from else -1
    L0, W0 = spec.get('length'), spec.get('width')
    rows = []
    for i in range(nrows):
        rows.append({'count': max(2, int(spec.get('count', 6)) - (i * i + i) // 4), 'color': cols[i % len(cols)],
                     'length': [R(v * 0.8 ** i) for v in L0], 'width': [R(v * 0.85 ** i) for v in W0],
                     'arc': [a_from + step * 10 * i, a_to - step * 6 * i], 'layer': [0, 1, 2, 2.5, 3, 3.5][min(i, 5)]})
    g = {'kind': 'strands', 'root': {'arc': list(arc[:-2]) + [a_from, a_to]}, 'rows': rows, 'cut': spec.get('cut', cut), 'mix': False,
         'colors': cols, 'seed': spec.get('seed', 11), 'curl': spec.get('curl', [0.19, 0.35]), 'end': spec.get('end'), 'tip': spec.get('tip', 0.14),
         'mass': spec.get('mass', False)}
    if spec.get('toward') is not None:
        g.update(toward=spec['toward'], lean=spec.get('lean', 0.45), fan=spec.get('fan', 0.25), wave=spec.get('wave', 0.12))
    else:
        g.update(angle=spec.get('angle', 'radial'), flow=spec.get('flow', 0))
    for k in ('mass', 'jitter', 'profile', 'facet', 'highlight'):
        if k in spec: g[k] = spec[k]
    if g['end'] is None: g.pop('end')
    else: g.pop('tip')
    return {'name': name, 'layer': layer, 'generate': g}
