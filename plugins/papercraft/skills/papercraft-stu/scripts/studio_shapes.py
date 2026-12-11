"""Shape helpers that compile down to the kit's primitives (so the engine needs nothing new):

  strip     a tapered paper strip along a smooth curve, its end optionally curled into a hook or a spiral
            { strip: { points: [[x, y], ...], width, end, curl, side, cut, profile, spiral, facet } }  ->  { poly: [...] }
            cut: angular keeps the points as straight segments with sharp corners and a pointed tip; profile shapes its
            width along the length, spiral ends it in an angular spiral, facet prints its lit half lighter
  strands   a part generator: many strips from a root line or arc (hair, beards, manes, flames, fringes, feathers),
            each its own part (<name>_1 … <name>_n) pinned at its root, so motions sway them one by one
  stream    a part generator: a fan of strips leaving ONE source point in one direction, plus thin speed lines ahead
            (breath, steam, a jet of water, smoke, a spell, sparks); hidden at rest by default, a pose `show`s them
"""
import math, random

import studio_core as C


def _chaikin(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            out += [(0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by), (0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by)]
        out.append(pts[-1]); pts = out
    return pts


def _resample(pts, n):
    d = [0.0]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]): d.append(d[-1] + math.hypot(bx - ax, by - ay))
    L = d[-1] or 1e-9
    out, j = [], 0
    for i in range(n):
        s = L * i / (n - 1)
        while j < len(d) - 2 and d[j + 1] < s: j += 1
        k = (s - d[j]) / max(1e-9, d[j + 1] - d[j])
        out.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * k, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * k))
    return out, L


def strip_poly(points, width, end=None, curl=0.0, side=1, n=28):
    """outline of a tapered strip; curl 0..1 turns the tip into a hook (0.3) or a spiral (1) toward `side`"""
    if len(points) < 2: raise C.StudioError('strip needs 2+ points')
    end = width * 0.15 if end is None else end
    center, L = _resample(_chaikin([tuple(p) for p in points]), n)
    if curl > 0:                                    # continue the line, turning ever tighter: a paper curl
        (ax, ay), (bx, by) = center[-2], center[-1]
        ang = math.atan2(by - ay, bx - ax)
        r = width * 0.75 + L * 0.05 * curl
        turn = curl * 1.9 * math.pi
        steps = max(6, int(14 * curl))
        x, y = bx, by
        for i in range(1, steps + 1):
            a = ang + side * turn * i / steps
            rr = r * (1 - 0.7 * i / steps)
            x, y = x + math.cos(a) * rr * turn / steps, y + math.sin(a) * rr * turn / steps
            center.append((x, y))
    m = len(center)
    left, right = [], []
    for i, (x, y) in enumerate(center):
        a = center[max(0, i - 1)]; b = center[min(m - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; tl = math.hypot(tx, ty) or 1e-9
        nx, ny = -ty / tl, tx / tl
        w = (width + (end - width) * (i / (m - 1))) / 2
        left.append((x + nx * w, y + ny * w)); right.append((x - nx * w, y - ny * w))
    poly = left + right[::-1]
    return [[round(x, 3), round(y, 3)] for x, y in poly], [[round(x, 3), round(y, 3)] for x, y in center]


def shade_ref(ref, k):
    """a colour reference made lighter (k > 0) / darker: "name" -> "name:k", "name:a" -> "name:(a + k)" """
    if ':' in ref:
        name, a = ref.split(':', 1)
        return f'{name}:{round(float(a) + k, 3)}'
    return f'{ref}:{k}'


def _profile(prof):
    """[root, peak, hold] -> width factor along the length t (0..1): root x width at the root, full width from `peak`
    to `hold`, then a straight taper to a point"""
    root, peak, hold = prof
    def f(t):
        if t < peak: return root + (1 - root) * t / max(peak, 1e-9)
        return 1.0 if t < hold else max(0.0, 1 - (t - hold) / max(1 - hold, 1e-9))
    return f


def spiral_tail(pts, turns=4, step=0.4, turn=62, shrink=0.72, side=1):
    """continue a straight-segment path into an angular spiral: each segment turns `turn` deg toward `side` and
    shrinks by `shrink`"""
    pts = [tuple(p) for p in pts]
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    a = math.atan2(by - ay, bx - ax); x, y = bx, by; st = step
    for _ in range(int(turns)):
        a += side * math.radians(turn); x += math.cos(a) * st; y += math.sin(a) * st; st *= shrink
        pts.append((x, y))
    return pts


def blade_poly(points, width, end=None, curl=0.0, side=1, profile=None, spiral=None):
    """an angular strip: straight segments, sharp corners, a pointed tip; curl folds the tip back in two straight
    kinks (a cut-paper hook) instead of a spiral. Returns (outline, lit half) — the lit half is one side of the
    spine, printed a shade lighter so the strip reads as a folded paper facet."""
    if len(points) < 2: raise C.StudioError('strip needs 2+ points')
    end = 0.0 if end is None else end
    center = [tuple(map(float, p)) for p in points]
    L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(center, center[1:]))
    if spiral:
        sp = {'turns': 4, 'step': width * 0.9, 'turn': 62, 'shrink': 0.72, **(spiral if isinstance(spiral, dict) else {})}
        center = spiral_tail(center, sp['turns'], sp['step'], sp['turn'], sp['shrink'], side)
    elif curl > 0:
        (ax, ay), (bx, by) = center[-2], center[-1]
        ang = math.atan2(by - ay, bx - ax)
        for k, (turn, frac) in enumerate(((0.5, 0.24), (0.6, 0.14))):
            if k == 1 and curl < 0.35: break
            ang += side * math.pi * turn * min(1.0, curl * 1.4)
            bx, by = bx + math.cos(ang) * L * frac * (0.6 + 0.5 * curl), by + math.sin(ang) * L * frac * (0.6 + 0.5 * curl)
            center.append((bx, by))
    m = len(center)
    d = [0.0]
    for a, b in zip(center, center[1:]): d.append(d[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    T = d[-1] or 1e-9
    prof = _profile(profile) if profile else None
    if prof: end = 0.0
    left, right = [], []
    for i in range(m - 1):
        x, y = center[i]
        def unit_n(a, b):
            tx, ty = b[0] - a[0], b[1] - a[1]; tl = math.hypot(tx, ty) or 1e-9
            return -ty / tl, tx / tl
        n1 = unit_n(center[max(0, i - 1)], center[i]) if i > 0 else unit_n(center[0], center[1])
        n2 = unit_n(center[i], center[i + 1])
        nx, ny = n1[0] + n2[0], n1[1] + n2[1]; nl = math.hypot(nx, ny) or 1e-9
        nx, ny = nx / nl, ny / nl
        miter = 1 / max(0.5, nx * n2[0] + ny * n2[1])   # clamp: never longer than 2x
        if prof: w = width * prof(d[i] / T) / 2 * miter
        else: w = (width + (end - width) * (d[i] / T) ** 1.5) / 2 * miter     # holds its width, then a sharp point
        left.append((x + nx * w, y + ny * w)); right.append((x - nx * w, y - ny * w))
    tip = center[-1]
    if end > 0:
        tx, ty = center[-1][0] - center[-2][0], center[-1][1] - center[-2][1]; tl = math.hypot(tx, ty) or 1e-9
        nx, ny = -ty / tl, tx / tl
        tips_l, tips_r = [(tip[0] + nx * end / 2, tip[1] + ny * end / 2)], [(tip[0] - nx * end / 2, tip[1] - ny * end / 2)]
    else:
        tips_l, tips_r = [tip], []
    R = lambda pts: [[round(x, 3), round(y, 3)] for x, y in pts]
    outline = left + tips_l + tips_r + right[::-1]
    lit = left + tips_l + [tip] + center[-2:0:-1] + [center[0]]
    return R(outline), R(lit)


def compile_prims(shape, facets=None):
    """strip -> poly in a list of primitives (cut: angular -> blade_poly). `facets` (a list) collects
    (lit half, k) for strips with facet: k"""
    out = []
    for prim in shape:
        if 'strip' in prim:
            s = prim['strip']
            if s.get('cut') == 'angular':
                poly, lit = blade_poly(s['points'], s['width'], s.get('end'), s.get('curl', 0), s.get('side', 1), s.get('profile'), s.get('spiral'))
                if s.get('facet') and facets is not None: facets.append((lit, s['facet']))
            else:
                if s.get('profile') or s.get('spiral') or s.get('facet'):
                    raise C.StudioError('strip: profile / spiral / facet need cut: angular')
                poly, _ = strip_poly(s['points'], s['width'], s.get('end'), s.get('curl', 0), s.get('side', 1))
            out.append({'poly': poly})
        else:
            out.append(prim)
    return out


def compile_part_shapes(part):
    """strips anywhere in a part (its shape and its print layers); faceted strips add their lit half as a print layer"""
    facets = []
    if 'shape' in part: part['shape'] = compile_prims(part['shape'], facets)
    pr = part.get('print')
    for L in (pr or {}).get('layers', []): L['shape'] = compile_prims(L['shape'])
    if facets:
        if not (pr or {}).get('base'): raise C.StudioError(f'part "{part.get("name")}": a faceted strip needs print.base')
        pr['layers'] = [{'shape': [{'poly': lit}], 'color': shade_ref(pr['base'], k), 'lip': 0.25} for lit, k in facets] + pr.get('layers', [])
    return part


def _rng_range(r, v):
    return r.uniform(v[0], v[1]) if isinstance(v, (list, tuple)) else v


def _wrap(d):
    return (d + 180) % 360 - 180


def _sweep_path(root, a0, a1, L, wave=0.12, n=4):
    """straight segments from `root`: leaves heading a0 (deg), ends heading a1, swinging sideways by `wave` x L in a
    zigzag (an angular S)"""
    x, y = root; pts = [(x, y)]
    for i in range(1, n):
        t = i / (n - 1)
        a = math.radians(a0 + _wrap(a1 - a0) * t)
        s = math.sin(t * math.pi) * wave * L * (1 if i % 2 else -0.6) / (n - 1)
        x += math.cos(a) * L / (n - 1) - math.sin(a) * s
        y += math.sin(a) * L / (n - 1) + math.cos(a) * s
        pts.append((x, y))
    return pts


def strands(g):
    """generate: { kind: strands, … } -> parts <name>_1 … <name>_n, each pinned at its root (so `wiggle` sways them).
    root:   [[x0, y0], [x1, y1]] (roots spread on a line) or { arc: [cx, cy, r, from_deg, to_deg] } / { arc: [cx, cy,
            rx, ry, from_deg, to_deg] } (roots on a circular / elliptical arc, e.g. round a skull or along a jaw)
    angle:  [from, to] deg (0 right, 90 up, -90 down; spread from the first root to the last) or "radial" (each strand
            points away from the arc's centre); flow: deg added to every strand
    toward: deg: every strand leaves at its own angle (turned `lean` (0.45) of the way toward `toward`) and ends heading
            `toward`, fanned by `fan` (0.25) x its offset from the middle strand: hair or a mane swept one way, a tail
            streaming back. Paths are straight segments swinging by `wave` (0.12 x length) in a zigzag
    rows:   a number of layers (default 2: the back row longest and first colour, each next row row_scale shorter,
            row_inset nearer the centre, the next colour), or a list of rows, back to front, each overriding any of
            { count, length, width, color / colors, arc: [from, to], inset, layer (offset), curl }
    count (per row), length, width, end (tip width, default 0.35 x width; angular: 0, a point) or tip (tip width as a
    fraction of each strand's width, e.g. 0.14: a blunt cut end), bend (sideways curve, fraction of the
    length; the sign follows flow unless given as [a, b]), curl (0 none, 0.3 a hook, 1 a spiral), side (1 / -1 / "out"),
    jitter (deg), colors, mix (false: one colour per row), seed, highlight (a lighter fold line along each strand, or
    with cut: angular a lit facet, default true), facet (its lightness, default 0.22)
    cut:    smooth (default: curved strips, spiral curls) | angular (straight segments, sharp kinks, pointed tips,
            curl = a folded hook; each strand printed as two facets); profile: [root, peak, hold] (angular: width along
            the strand, e.g. [0.25, 0.2, 0.5] narrow roots that do not show as square stubs)
    mass:   a jagged back piece <name>_mass behind the back row (default: true when cut: angular)"""
    r = random.Random(g.get('seed', 7))
    rows_given = g.get('rows') if isinstance(g.get('rows'), list) else []
    colors = g.get('colors') or [c for rw in rows_given for c in (rw.get('colors') or ([rw['color']] if 'color' in rw else []))]
    if not colors: raise C.StudioError(f'strands "{g["name"]}": colors are required (colors, or a color on every row)')
    root = g['root']; flow = g.get('flow', 0)
    arc = root.get('arc') if isinstance(root, dict) else None
    if arc and len(arc) not in (5, 6): raise C.StudioError(f'strands "{g["name"]}": arc is [cx, cy, r, from, to] or [cx, cy, rx, ry, from, to]')
    rows_spec = g.get('rows', 2)
    rows = [dict(rw) for rw in rows_spec] if isinstance(rows_spec, list) else [{} for _ in range(max(1, int(rows_spec)))]
    toward = g.get('toward')
    angular = g.get('cut', 'smooth') == 'angular'
    parts, k = [], 0
    tips, roots0 = [], []
    ang_spec = g.get('angle', 'radial')
    def base_angle(t, arc_from, arc_to):
        if ang_spec == 'radial':
            if not arc: raise C.StudioError(f'strands "{g["name"]}": angle "radial" needs root: {{ arc: … }}')
            return arc_from + (arc_to - arc_from) * t
        a0, a1 = ang_spec if isinstance(ang_spec, (list, tuple)) else (ang_spec, ang_spec)
        return a0 + (a1 - a0) * t
    for row, rd in enumerate(rows):
        n = int(rd.get('count', g.get('count', 0)))
        if n < 1: raise C.StudioError(f'strands "{g["name"]}": row {row + 1} needs a count')
        given = 'length' in rd
        scale = 1.0 if given else g.get('row_scale', 0.78) ** row
        inset = rd.get('inset', 0.0 if isinstance(rows_spec, list) else g.get('row_inset', 0.12) * row)
        row_cols = rd.get('colors') or ([rd['color']] if 'color' in rd else None)
        col_row = (row_cols or colors)[0] if row_cols else colors[row % len(colors)]
        layer = g.get('layer', 0) + rd.get('layer', row * 0.16)
        if arc:
            af, at = (rd['arc'] if 'arc' in rd else arc[-2:])
        else:
            af, at = 0, 0
        mid = base_angle(0.5, af, at)
        for i in range(n):
            t = (i + (0.5 if row % 2 else 0)) / n if n > 1 else 0.5
            if isinstance(rows_spec, list) and n > 1: t = (i + (0.5 if row % 2 else 0)) / max(1, n - 1)
            t = min(1, max(0, t))
            if arc:
                cx, cy = arc[0], arc[1]
                rx_, ry_ = (arc[2], arc[3]) if len(arc) == 6 else (arc[2], arc[2])
                a = math.radians(af + (at - af) * t)
                rx, ry = cx + math.cos(a) * rx_ * (1 - inset), cy + math.sin(a) * ry_ * (1 - inset)
            else:
                (x0, y0), (x1, y1) = root
                rx, ry = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            deg = base_angle(t, af, at) + flow + r.uniform(-1, 1) * g.get('jitter', 6)
            ang = math.radians(deg)
            L = _rng_range(r, rd.get('length', g.get('length', 2.0))) * scale
            w = _rng_range(r, rd.get('width', g.get('width', 0.6))) * (1.0 if 'width' in rd else (0.85 + 0.15 * scale))
            bspec = g.get('bend', 0.18)
            bend = _rng_range(r, bspec) if isinstance(bspec, (list, tuple)) else bspec * (1 if flow >= 0 else -1) * (0.7 + 0.6 * r.random())
            curl = _rng_range(r, rd.get('curl', g.get('curl', [0.15, 0.45])))
            dx, dy = math.cos(ang), math.sin(ang); px, py = -dy, dx
            side = g.get('side', 'out')
            if side == 'out':
                side = (-1 if _wrap(deg - mid) < 0 else 1) if toward is not None else (1 if bend >= 0 else -1)
            col = (row_cols[i % len(row_cols)] if row_cols else (colors[(row + i) % len(colors)] if g.get('mix', True) else col_row))
            pr = {'base': col, 'finish': 'gradient', 'angle': g.get('shade_angle', 0.4)}
            if toward is not None:
                a0 = deg + g.get('lean', 0.45) * _wrap(toward - deg)
                a1 = toward + g.get('fan', 0.25) * _wrap(deg - mid) + r.uniform(-1, 1) * g.get('jitter', 6)
                pts = _sweep_path((rx, ry), a0, a1, L, g.get('wave', 0.12))
            elif angular:
                pts = [(rx, ry), (rx + dx * L * 0.42 + px * bend * L, ry + dy * L * 0.42 + py * bend * L),
                       (rx + dx * L * 0.78 + px * bend * L * 0.75, ry + dy * L * 0.78 + py * bend * L * 0.75),
                       (rx + dx * L + px * bend * L * 0.25, ry + dy * L + py * bend * L * 0.25)]
            else:
                pts = [(rx, ry), (rx + dx * L * 0.5 + px * bend * L, ry + dy * L * 0.5 + py * bend * L),
                       (rx + dx * L + px * bend * L * 0.4, ry + dy * L + py * bend * L * 0.4)]
            if angular:
                end = w * g['tip'] if 'tip' in g else g.get('end', 0.0)
                poly, lit = blade_poly(pts, w, end, curl, side, g.get('profile'))
                tips.append((row, t, pts[-1]))
                if g.get('highlight', True):
                    pr['layers'] = [{'shape': [{'poly': lit}], 'color': f'{col}:{g.get("facet", 0.22)}' if ':' not in col else shade_ref(col, g.get('facet', 0.22)), 'lip': 0.3}]
            else:
                poly, center = strip_poly(pts, w, g.get('end', w * 0.22), curl, side)
                if g.get('highlight', True):
                    q = max(2, len(center) // 6)
                    pr['lines'] = [{'points': center[q:-q] if len(center) > 2 * q + 1 else center, 'width': round(w * 0.14, 3), 'color': shade_ref(col, 0.35), 'alpha': 0.75}]
            if row == 0: roots0.append((rx, ry))
            k += 1
            parts.append({'name': f'{g["name"]}_{k}', 'parent': g.get('parent'), 'pivot': [round(rx, 3), round(ry, 3)],
                          'layer': round(layer + (i % 2) * 0.06 + (0.04 * i if isinstance(rows_spec, list) else 0), 2), 'shape': [{'poly': poly}], 'print': pr})
    if g.get('mass', angular) and len(roots0) > 1:
        parts.insert(0, _mass(g, [tp for rw, _, tp in tips if rw == 0], roots0, colors[0], arc))
    return [p if p['parent'] else {kk: v for kk, v in p.items() if kk != 'parent'} for p in parts]


def stream(g):
    """generate: { kind: stream, … } -> parts <name>_1 … <name>_n: a fan of strips leaving one source point, plus thin
    speed lines ahead (breath, steam, a jet, smoke, a spell). Hidden at rest (a pose shows them: show: [<name>_*]);
    hidden: false keeps them always visible.
    from: [x, y] the source; direction: deg (0 right, 90 up); length (3.5); spread: deg of the whole fan (24);
    count (5; odd keeps a middle strip); width: [outer, middle] (the middle strip widest); colors (cycled from the
    middle out); spirals: how many strips end in a spiral (2: the pair next to the middle, curling outward);
    speed_lines (3); wave (0.03: zigzag, fraction of the length); cut (smooth | angular, match the character);
    facet (angular: the lit half, 0.12); seed"""
    r = random.Random(g.get('seed', 5))
    colors = g.get('colors') or []
    if not colors: raise C.StudioError(f'stream "{g["name"]}": colors are required')
    sx, sy = g['from']
    direction, L0, spread = g.get('direction', 0), g.get('length', 3.5), g.get('spread', 24)
    n = int(g.get('count', 5)); w_out, w_mid = g.get('width', [0.3, 0.6]) if isinstance(g.get('width'), (list, tuple)) else (g.get('width', 0.5) * 0.5, g.get('width', 0.5))
    spirals, angular, wave = int(g.get('spirals', 2)), g.get('cut', 'smooth') == 'angular', g.get('wave', 0.03)
    hidden = g.get('hidden', True)
    order = sorted(range(n), key=lambda i: abs(i - (n - 1) / 2))           # middle first, then outward pairs
    rank = {i: (abs(i - (n - 1) / 2) + (0.5 if n % 2 == 0 else 0)) for i in range(n)}
    maxr = max(rank.values()) or 1
    parts = []
    def add(name, pts, w, col, layer, spiral_side=None):
        if angular:
            poly, lit = blade_poly(pts, w, 0.0, 0, spiral_side or 1, [0.3, 0.25, 0.65 if spiral_side else 0.5],
                                   {'turns': 4, 'step': max(w * 0.7, L0 * 0.12), 'turn': 64} if spiral_side else None)
            pr = {'base': col, 'finish': 'gradient', 'angle': 0.2, 'layers': [{'shape': [{'poly': lit}], 'color': shade_ref(col, g.get('facet', 0.12)), 'lip': 0.25}]}
        else:
            poly, _ = strip_poly(pts, w, w * 0.05, 0.9 if spiral_side else 0, spiral_side or 1)
            pr = {'base': col, 'finish': 'gradient', 'angle': 0.2}
        p = {'name': name, 'parent': g.get('parent'), 'pivot': [round(sx, 3), round(sy, 3)], 'layer': round(layer, 2),
             'shape': [{'poly': poly}], 'print': pr}
        if hidden: p['hidden'] = True
        parts.append(p)
    k = 0
    for j, i in enumerate(order):
        off = (i - (n - 1) / 2) / max(1, (n - 1) / 2)                       # -1 … 1 across the fan
        rk = rank[i] / maxr
        deg = direction + off * spread / 2
        L = L0 * (1 - 0.3 * rk) * r.uniform(0.95, 1.05)
        w = w_mid + (w_out - w_mid) * rk
        a = math.radians(deg); dx, dy = math.cos(a), math.sin(a); px, py = -dy, dx
        m = 4
        pts = [(sx + dx * L * q / m + px * (wave * L * (1 if q % 2 else -1) * (q > 0) * (q < m)) + px * off * 0.04 * L * q / m,
                sy + dy * L * q / m + py * (wave * L * (1 if q % 2 else -1) * (q > 0) * (q < m)) + py * off * 0.04 * L * q / m) for q in range(m + 1)]
        side = None
        inner = min(v for v in rank.values() if v > 0) if n > 1 else None
        if spirals and rank[i] == inner and sum(1 for q in order[:j] if rank[q] == inner) < spirals:
            side = 1 if off > 0 else -1                                     # curls outward
        k += 1
        add(f'{g["name"]}_{k}', pts, w, colors[min(len(colors) - 1, int(round(rank[i])))] if len(colors) > 1 else colors[0], g.get('layer', 0) - 0.05 * rank[i], side)
    for q in range(int(g.get('speed_lines', 3))):
        off = (q - (g.get('speed_lines', 3) - 1) / 2) / max(1, (g.get('speed_lines', 3) - 1) / 2)
        a = math.radians(direction + off * spread * 0.45); dx, dy = math.cos(a), math.sin(a)
        d0 = L0 * (1.02 + 0.08 * ((q + 1) % 2)); d1 = d0 + L0 * 0.22
        pts = [(sx + dx * d0, sy + dy * d0), (sx + dx * (d0 + d1) / 2, sy + dy * (d0 + d1) / 2), (sx + dx * d1, sy + dy * d1)]
        k += 1
        add(f'{g["name"]}_{k}', pts, max(0.08, w_out * 0.4), colors[q % len(colors)], g.get('layer', 0) - 0.1)
    return [p if p['parent'] else {kk: v for kk, v in p.items() if kk != 'parent'} for p in parts]


def _mass(g, tips, roots, col, arc):
    """one jagged back piece behind the back row (tip, notch, tip, …, then back along the roots): the locks read
    as one cut mass instead of separate tentacles"""
    out = [tips[0]]
    for (ax, ay), (bx, by), (r1x, r1y), (r2x, r2y) in zip(tips, tips[1:], roots, roots[1:]):
        mx, my = (ax + bx) / 2, (ay + by) / 2; qx, qy = (r1x + r2x) / 2, (r1y + r2y) / 2
        out += [(mx + (qx - mx) * 0.4, my + (qy - my) * 0.4), (bx, by)]
    if arc: cx, cy = arc[0], arc[1]
    else: cx, cy = sum(x for x, _ in roots) / len(roots), sum(y for _, y in roots) / len(roots)
    out += [(x + (cx - x) * 0.25, y + (cy - y) * 0.25) for x, y in reversed(roots)]
    poly = [[round(x, 3), round(y, 3)] for x, y in out]
    return {'name': f'{g["name"]}_mass', 'parent': g.get('parent'), 'pivot': [round(cx, 3), round(cy, 3)],
            'layer': round(g.get('layer', 0) - 0.1, 2), 'shape': [{'poly': poly}], 'print': {'base': f'{col}:-0.12', 'finish': 'gradient'}}


GENERATORS = {'strands': strands, 'stream': stream}


def expand_generators(parts):
    out = []
    for p in parts:
        gen = p.get('generate')
        if gen:
            kind = gen.get('kind')
            if kind not in GENERATORS: raise C.StudioError(f'part "{p.get("name")}": unknown generator "{kind}" (have: {", ".join(GENERATORS)})')
            g = dict(gen, name=p['name'], parent=p.get('parent', gen.get('parent')), layer=p.get('layer', gen.get('layer', 0)))
            out += GENERATORS[kind](g)
        else:
            out.append(p)
    return out
