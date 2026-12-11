"""Compile a character YAML (library/characters/<id>.yaml) into the spec the JS builder renders, plus its contract.

    spec      everything engine/character-builder.js needs: colors, parts (mirrors and repeats expanded, parents first),
              eyes, mouth, poses (shorthands expanded), motions as poses with a cycle
    contract  what later steps read instead of the code: height, width, part names, poses, motions, face parts
"""
import copy, json, os, re

import studio_core as C
from studio_recipes import RECIPES

EYE_STATES = {'open': None, 'half': 'half', 'sleepy': 'sleepy', 'closed': 'closed', 'happy': 'happy'}
MOUTH_STATES = ['closed', 'smile', 'talk', 'open', 'o', 'frown', 'pucker']
MOTION_PRESETS = {'biped_walk', 'wave', 'wiggle', 'bob', 'spin', 'drift', 'puff', 'pulse', 'custom'}
MOUNTS = ('stand', 'hang', 'rod', 'free')


def char_path(cid, frm=None):
    if frm:
        return frm if os.path.isabs(frm) else os.path.join(C.ROOT, frm)
    return os.path.join(C.LIBRARY, 'characters', f'{cid}.yaml')


# ---- geometry -------------------------------------------------------------------------------------------------------
def prim_points(prim):
    """Extreme points of a primitive (for bounding boxes)."""
    (kind, v), = prim.items()
    if kind == 'ellipse':
        cx, cy, rx, ry = v[:4]
        if len(v) > 4 and v[4]:
            m = max(rx, ry); return [(cx - m, cy - m), (cx + m, cy + m)]
        return [(cx - rx, cy - ry), (cx + rx, cy + ry)]
    if kind == 'circle':
        cx, cy, r = v; return [(cx - r, cy - r), (cx + r, cy + r)]
    if kind == 'capsule':
        x0, y0, x1, y1, w = v; h = w / 2
        return [(min(x0, x1) - h, min(y0, y1) - h), (max(x0, x1) + h, max(y0, y1) + h)]
    if kind == 'rect':
        x, y, w, h = v[:4]; return [(x, y), (x + w, y + h)]
    if kind == 'poly':
        return [tuple(p) for p in v]
    if kind == 'curve':
        h = v['width'] / 2
        return [(x - h, y - h) for x, y in v['points']] + [(x + h, y + h) for x, y in v['points']]
    raise C.StudioError(f'unknown shape primitive "{kind}"')


def prim_samples(prim, n=24):
    """points inside / on a primitive, to test overlaps"""
    import math
    (kind, v), = prim.items()
    pts = []
    if kind in ('ellipse', 'circle'):
        cx, cy = v[0], v[1]; rx, ry = (v[2], v[3]) if kind == 'ellipse' else (v[2], v[2])
        rot = v[4] if kind == 'ellipse' and len(v) > 4 else 0
        for i in range(n):
            a = 2 * math.pi * i / n
            for k in (0.98, 0.6):
                x, y = math.cos(a) * rx * k, math.sin(a) * ry * k
                pts.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
        pts.append((cx, cy))
    elif kind == 'rect':
        x, y, w, h = v[:4]
        pts = [(x + w * i / 6, y + h * j / 6) for i in range(7) for j in range(7)]
    elif kind == 'capsule':
        x0, y0, x1, y1, w = v
        pts = [(x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * i / 10) for i in range(11)]
        pts += [(x0 + w / 2 * 0.95 * math.cos(2 * math.pi * i / 8), y0 + w / 2 * 0.95 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
        pts += [(x1 + w / 2 * 0.95 * math.cos(2 * math.pi * i / 8), y1 + w / 2 * 0.95 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
    elif kind == 'poly':
        pts = [tuple(p) for p in v]
        for (ax, ay), (bx, by) in zip(v, v[1:] + v[:1]):
            pts += [(ax + (bx - ax) * i / 6, ay + (by - ay) * i / 6) for i in range(1, 6)]
    elif kind == 'curve':
        for (ax, ay), (bx, by) in zip(v['points'], v['points'][1:]):
            pts += [(ax + (bx - ax) * i / 8, ay + (by - ay) * i / 8) for i in range(9)]
    return pts


def inside(prim, x, y, eps=0.02):
    import math
    (kind, v), = prim.items()
    if kind == 'circle': return math.hypot(x - v[0], y - v[1]) <= v[2] + eps
    if kind == 'ellipse':
        rot = v[4] if len(v) > 4 else 0
        dx, dy = x - v[0], y - v[1]; c, s = math.cos(-rot), math.sin(-rot)
        u, w = dx * c - dy * s, dx * s + dy * c
        return (u / (v[2] + eps)) ** 2 + (w / (v[3] + eps)) ** 2 <= 1
    if kind == 'rect': return v[0] - eps <= x <= v[0] + v[2] + eps and v[1] - eps <= y <= v[1] + v[3] + eps
    def seg_d(ax, ay, bx, by):
        L = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-9
        t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L))
        return math.hypot(x - ax - (bx - ax) * t, y - ay - (by - ay) * t)
    if kind == 'capsule': return seg_d(*v[:4]) <= v[4] / 2 + eps
    if kind == 'curve': return any(seg_d(*a, *b) <= v['width'] / 2 + eps for a, b in zip(v['points'], v['points'][1:]))
    if kind == 'poly':
        c = False
        for (ax, ay), (bx, by) in zip(v, v[1:] + v[:1]):
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: c = not c
        return c or any(seg_d(ax, ay, bx, by) <= eps for (ax, ay), (bx, by) in zip(v, v[1:] + v[:1]))
    return False


def disconnected(shape):
    """indices of primitives that do not touch the largest connected group (the kit keeps only that group)"""
    n = len(shape)
    if n < 2: return []
    adj = {i: set() for i in range(n)}
    for i in range(n):
        for j in range(i + 1, n):
            if any(inside(shape[j], x, y) for x, y in prim_samples(shape[i])) or any(inside(shape[i], x, y) for x, y in prim_samples(shape[j])):
                adj[i].add(j); adj[j].add(i)
    seen, groups = set(), []
    for i in range(n):
        if i in seen: continue
        g, st = set(), [i]
        while st:
            k = st.pop()
            if k in g: continue
            g.add(k); st += list(adj[k] - g)
        seen |= g; groups.append(g)
    best = max(groups, key=len)
    return sorted(i for g in groups if g is not best for i in g)


def map_prim(prim, f, sc=1.0, flip=False):
    """Transform a primitive: f(x, y) -> (x, y) for positions, sc for sizes; flip mirrors rotations."""
    (kind, v), = prim.items()
    P = lambda x, y: [round(c, 4) for c in f(x, y)]
    if kind == 'ellipse':
        x, y = P(v[0], v[1]); out = [x, y, v[2] * sc, v[3] * sc]
        if len(v) > 4: out.append(-v[4] if flip else v[4])
        return {'ellipse': out}
    if kind == 'circle':
        return {'circle': P(v[0], v[1]) + [v[2] * sc]}
    if kind == 'capsule':
        return {'capsule': P(v[0], v[1]) + P(v[2], v[3]) + [v[4] * sc]}
    if kind == 'rect':
        x, y, w, h = v[:4]
        (ax, ay), (bx, by) = f(x, y), f(x + w, y + h)     # (x, y) stays the lower-left corner under any mirror
        out = [round(min(ax, bx), 4), round(min(ay, by), 4), round(abs(bx - ax), 4), round(abs(by - ay), 4)]
        if len(v) > 4: out.append(v[4] * sc)
        return {'rect': out}
    if kind == 'poly':
        return {'poly': [P(x, y) for x, y in v]}
    if kind == 'curve':
        return {'curve': {'points': [P(x, y) for x, y in v['points']], 'width': v['width'] * sc}}
    raise C.StudioError(f'unknown shape primitive "{kind}"')


def map_print(pr, f, sc=1.0, flip=False):
    if not pr: return pr
    pr = copy.deepcopy(pr)
    for L in pr.get('layers', []): L['shape'] = [map_prim(q, f, sc, flip) for q in L['shape']]
    for L in pr.get('lines', []): L['points'] = [[round(c, 4) for c in f(x, y)] for x, y in L['points']]; L['width'] = L.get('width', 0.04) * sc
    for D in pr.get('dots', []): D['at'] = [[round(c, 4) for c in f(x, y)] for x, y in D['at']]; D['r'] = D['r'] * sc
    return pr


def map_part(part, f, sc=1.0, flip=False):
    q = copy.deepcopy(part)
    if 'shape' in q: q['shape'] = [map_prim(x, f, sc, flip) for x in q['shape']]
    if 'pivot' in q: q['pivot'] = [round(c, 4) for c in f(*q['pivot'])]
    if 'print' in q: q['print'] = map_print(q['print'], f, sc, flip)
    if flip and q.get('rest'): q['rest'] = -q['rest']
    return q


def expand_print_mirrors(pr):
    """layers / lines / dots with mirror: true are printed on both sides of x = 0."""
    if not pr: return pr
    flipf = lambda x, y: (-x, y)
    out = copy.deepcopy(pr)
    for key in ('layers', 'lines', 'dots'):
        items = []
        for it in out.get(key, []):
            m = it.pop('mirror', False)
            items.append(it)
            if m:
                tw = map_print({key: [copy.deepcopy(it)]}, flipf, 1.0, True)[key][0]
                if key == 'lines': tw['width'] = it.get('width', 0.04)
                items.append(tw)
        if key in out: out[key] = items
    return out


# ---- compile --------------------------------------------------------------------------------------------------------
def deep_merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        out[k] = deep_merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else copy.deepcopy(v)
    return out


def load_part_file(name):
    path = os.path.join(C.LIBRARY, 'parts', f'{name}.yaml')
    data = C.load_yaml(path)
    return data.get('parts', []), data.get('colors', {})


def resolve_use(part, colors):
    """`use: <library part>` with `with: {offset, scale, parent, layer, colors}`: a ready-made part (or group of parts)."""
    plist, pcolors = load_part_file(part['use'])
    w = part.get('with', {})
    for k, v in pcolors.items(): colors.setdefault(k, v)
    for k, v in (w.get('colors') or {}).items(): colors[k] = v
    sc, (ox, oy) = w.get('scale', 1.0), w.get('offset', [0, 0])
    f = lambda x, y: (x * sc + ox, y * sc + oy)
    out = []
    for q in plist:
        q = map_part(q, f, sc)
        if part.get('name') and len(plist) == 1: q['name'] = part['name']
        if w.get('parent') and not q.get('parent'): q['parent'] = w['parent']
        if 'layer' in w: q['layer'] = w['layer'] + q.get('layer', 0)
        for k in ('mirror', 'repeat'):
            if k in part: q[k] = part[k]
        out.append(q)
    return out


def expand_parts(parts):
    out = []
    mirrored = {x['name'] for x in parts if x.get('mirror')}
    for p in parts:
        if p.get('mirror'):
            base = {k: v for k, v in p.items() if k != 'mirror'}
            name = base['name']
            right = dict(base, name=name + 'R')
            left = map_part(dict(base, name=name + 'L'), lambda x, y: (-x, y), 1.0, True)
            for side, q in (('L', left), ('R', right)):
                if q.get('parent') in mirrored:          # a hand on a mirrored arm follows its own side
                    q['parent'] = q['parent'] + side
            out += [left, right]
        elif p.get('repeat'):
            rp = p['repeat']; base = {k: v for k, v in p.items() if k != 'repeat'}
            for i in range(rp['count']):
                dx, dy = rp.get('dx', 0) * i, rp.get('dy', 0) * i
                q = map_part(base, lambda x, y, dx=dx, dy=dy: (x + dx, y + dy))
                q['name'] = f'{base["name"]}_{i + 1}'
                if rp.get('rot'): q['rest'] = q.get('rest', 0) + rp['rot'] * i
                out.append(q)
        else:
            out.append(p)
    return out


def order_parents(parts):
    names = {p['name'] for p in parts}
    for p in parts:
        if p.get('parent') and p['parent'] not in names:
            raise C.StudioError(f'part "{p["name"]}": parent "{p["parent"]}" does not exist')
    done, out, pending = set(), [], list(parts)
    while pending:
        moved = False
        for p in list(pending):
            if not p.get('parent') or p['parent'] in done:
                out.append(p); done.add(p['name']); pending.remove(p); moved = True
        if not moved:
            raise C.StudioError(f'parent loop among parts: {", ".join(p["name"] for p in pending)}')
    roots = [p['name'] for p in out if not p.get('parent')]
    if len(roots) != 1:
        raise C.StudioError(f'a character needs exactly one root part (without parent), found: {roots}')
    return out


def expand_pose(name, pose, eyes, mouth, hidden=(), toggles=()):
    out = {}
    states = dict(pose.get('states') or {})
    match = lambda pat, pool: [n for n in pool if n == pat or (pat.endswith('*') and n.startswith(pat[:-1]))]
    switchable = list(hidden) + list(toggles)
    for n in hidden: states.setdefault(n, None)        # every pose says where each switchable part is (the film keeps
    for n in toggles: states.setdefault(n, 'on')       # the last state otherwise)
    for pat in pose.get('show') or []:                 # parts hidden at rest (hidden: true) appear in this pose
        hits = match(pat, switchable)
        if not hits: raise C.StudioError(f'pose "{name}": show "{pat}" matches no hidden / toggle part (have: {", ".join(switchable) or "none"})')
        for n in hits: states[n] = 'on'
    for pat in pose.get('hide') or []:                 # parts shown at rest (toggle: true) disappear in this pose
        hits = match(pat, switchable)
        if not hits: raise C.StudioError(f'pose "{name}": hide "{pat}" matches no toggle / hidden part (have: {", ".join(switchable) or "none"})')
        for n in hits: states[n] = None
    if 'eyes' in pose:
        if not eyes: raise C.StudioError(f'pose "{name}": eyes: {pose["eyes"]} but the character has no eyes')
        for e in ('eLL', 'eRL'): states[e] = EYE_STATES[pose['eyes']]
    if 'mouth' in pose:
        if not mouth: raise C.StudioError(f'pose "{name}": mouth: {pose["mouth"]} but the character has no mouth')
        states['mouth'] = pose['mouth']
    move = dict(pose.get('move') or {})
    if 'look' in pose:
        if not eyes: raise C.StudioError(f'pose "{name}": look but the character has no eyes')
        for e in ('eLP', 'eRP'): move[e] = pose['look']
    if pose.get('rot'): out['rot'] = dict(pose['rot'])
    if move: out['move'] = move
    if states: out['states'] = states
    for k in ('lift', 'lean'):
        if k in pose: out[k] = pose[k]
    return out


def all_part_names(parts, eyes, mouth):
    names = [p['name'] for p in parts]
    if eyes: names += [f'e{s}{k}' for s in 'LR' for k in 'WPL']
    if mouth: names.append('mouth')
    return names


def color_refs(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ('color', 'base', 'iris', 'skin', 'white', 'ink', 'lip') and isinstance(v, str): out.add(v)
            else: color_refs(v, out)
    elif isinstance(obj, list):
        for v in obj: color_refs(v, out)


def compile_character(path, cid=None):
    from studio_validate import validate
    raw = C.load_yaml(path)
    validate(raw, 'character', C.rel(path))
    if cid and raw['id'] != cid:
        raise C.StudioError(f'{C.rel(path)}: id is "{raw["id"]}", expected "{cid}"')
    base = {'colors': {}, 'parts': [], 'eyes': None, 'mouth': None, 'poses': {'neutral': {}}, 'motions': {}, 'sheet': {}}
    import studio_kits as K
    style = K.resolve_style(raw['style'], C.rel(path)) if raw.get('style') else None
    if raw.get('base'):
        if raw['base'] not in RECIPES:
            raise C.StudioError(f'{C.rel(path)}: unknown base "{raw["base"]}" (have: {", ".join(RECIPES)})')
        base.update(RECIPES[raw['base']](raw.get('params') or {}, style))
    colors = dict(base['colors']); colors.update(raw.get('colors') or {})
    for name, val in colors.items():          # derived colours ("skin:-0.2") must lead back to a defined #hex
        seen, cur = {name}, val
        while not cur.startswith('#'):
            ref = cur.split(':')[0]
            if ref not in colors: raise C.StudioError(f'{C.rel(path)}: colour "{name}" = "{val}" needs "{ref}" in colors')
            if ref in seen: raise C.StudioError(f'{C.rel(path)}: colour "{name}" refers to itself')
            seen.add(ref); cur = colors[ref]

    parts = list(base['parts']) + list(raw.get('parts') or []) + list(raw.get('add') or [])
    resolved = []
    for p in parts:
        if p.get('use'): resolved += resolve_use(p, colors)
        else: resolved.append(p)
    if raw.get('kits'):                       # compose: kits sit on the parts so far, read the style
        base = K.apply_kits(raw['kits'], dict(base, parts=resolved), style, C.rel(path))
        resolved = base['parts']
        for k, v in base['colors'].items(): colors.setdefault(k, v)
        for name, val in colors.items():
            if not val.startswith('#') and val.split(':')[0] not in colors:
                raise C.StudioError(f'{C.rel(path)}: colour "{name}" = "{val}" needs "{val.split(":")[0]}" in colors')
    from studio_shapes import expand_generators, compile_part_shapes
    parts = [compile_part_shapes(copy.deepcopy(p)) for p in expand_generators(resolved)]
    for n, ov in (raw.get('override') or {}).items():
        ov = compile_part_shapes(copy.deepcopy(ov))
        hit = [i for i, p in enumerate(parts) if p.get('name') == n]
        if not hit: raise C.StudioError(f'{C.rel(path)}: override "{n}": no such part (before mirroring: {", ".join(p.get("name", "?") for p in parts)})')
        for i in hit:
            merged = deep_merge(parts[i], ov)
            for key in ('shape',):           # a new shape replaces the old one, never appends
                if key in ov: merged[key] = copy.deepcopy(ov[key])
            parts[i] = merged
    rm = set(raw.get('remove') or [])
    parts = [p for p in parts if p.get('name') not in rm]
    for p in parts:
        if not p.get('name'): raise C.StudioError(f'{C.rel(path)}: a part has no name')
        if 'shape' not in p: raise C.StudioError(f'{C.rel(path)}: part "{p["name"]}" has no shape')
    parts = expand_parts(parts)
    parts = [p for p in parts if p['name'] not in rm]
    dup = sorted({p['name'] for p in parts if [q['name'] for q in parts].count(p['name']) > 1})
    if dup: raise C.StudioError(f'{C.rel(path)}: duplicate part names: {dup}')
    parts = order_parents(parts)
    for p in parts:
        if not (p.get('print') or {}).get('base'):
            raise C.StudioError(f'{C.rel(path)}: part "{p["name"]}" needs print.base (its colour: no default)')
        p['print'] = expand_print_mirrors(p['print'])

    eyes = None if 'eyes' in rm else deep_merge(base['eyes'] or {}, raw.get('eyes') or {}) or None
    mouth = None if 'mouth' in rm else deep_merge(base['mouth'] or {}, raw.get('mouth') or {}) or None
    pnames = {p['name'] for p in parts}
    for what, d in (('eyes', eyes), ('mouth', mouth)):
        if d:
            d.setdefault('parent', 'head' if 'head' in pnames else parts[0]['name'])
            if d['parent'] not in pnames: raise C.StudioError(f'{C.rel(path)}: {what}.parent "{d["parent"]}" does not exist')
            d.setdefault('layer', max(p.get('layer', 0) for p in parts) + 1)
    base_of = {p['name']: p['print']['base'] for p in parts}
    if eyes:                                  # the face kit takes its colours from the part it sits on
        eyes.setdefault('skin', base_of[eyes['parent']])
        eyes.setdefault('iris', f'{eyes["skin"]}:-0.72')
        if eyes.get('style', 'kit') != 'kit': eyes.setdefault('ink', f'{eyes["skin"]}:-0.7')
    if mouth:
        from studio_shapes import shade_ref
        mouth.setdefault('ink', shade_ref(base_of[mouth['parent']], -0.75))
        mouth.setdefault('lip', shade_ref(base_of[mouth['parent']], -0.2))      # pucker: the pursed lips

    names = all_part_names(parts, eyes, mouth)
    poses_src = dict(base['poses']); poses_src.update(raw.get('poses') or {})
    import studio_kits as K
    def with_use(n, ps, seen=()):              # `use: [pose, …]`: start from other poses (a recipe's or a kit's)
        uses = ps.get('use') or []
        uses = [uses] if isinstance(uses, str) else uses
        acc = {}
        for u in uses:
            if u not in poses_src: raise C.StudioError(f'{C.rel(path)}: pose "{n}" uses "{u}", which does not exist (poses: {", ".join(poses_src)})')
            if u in seen: raise C.StudioError(f'{C.rel(path)}: pose "{n}": a loop through "{u}"')
            acc = K._merge_pose(acc, with_use(u, poses_src[u], seen + (n,)))
        return K._merge_pose(acc, {k: v for k, v in ps.items() if k != 'use'})
    poses_src = {n: with_use(n, ps) for n, ps in poses_src.items()}
    hidden = [p['name'] for p in parts if p.get('hidden')]
    toggles = [p['name'] for p in parts if p.get('toggle') and not p.get('hidden')]
    poses = {n: expand_pose(n, ps, eyes, mouth, hidden, toggles) for n, ps in poses_src.items()}
    motions_src = dict(base['motions']); motions_src.update(raw.get('motions') or {})
    for n, m in motions_src.items():
        if m.get('preset') not in MOTION_PRESETS:
            raise C.StudioError(f'{C.rel(path)}: motion "{n}": unknown preset "{m.get("preset")}" (have: {", ".join(sorted(MOTION_PRESETS))})')
        cyc = {k: v for k, v in m.items() if k != 'pose'}
        poses[n] = dict(expand_pose(n, m.get('pose') or {}, eyes, mouth, hidden, toggles), cycle=cyc)
    for n, ps in poses.items():
        for key in ('rot', 'move', 'states'):
            for part in (ps.get(key) or {}):
                if part not in names:
                    raise C.StudioError(f'{C.rel(path)}: pose "{n}" {key} names part "{part}", which does not exist (parts: {", ".join(names)})')
        cyc = ps.get('cycle') or {}
        for part in [cyc.get('part')] + list(cyc.get('parts') or []):
            if part and not (part in names or (part.endswith('*') and any(x.startswith(part[:-1]) for x in names))):
                raise C.StudioError(f'{C.rel(path)}: motion "{n}" names part "{part}", which does not exist')

    refs = set()
    color_refs({'parts': parts, 'eyes': eyes, 'mouth': mouth}, refs)
    for ref in refs:
        name = ref.split(':')[0]
        if not name.startswith('#') and name not in colors:
            raise C.StudioError(f'{C.rel(path)}: color "{ref}" is neither #hex nor a name in colors ({", ".join(colors)})')
        if ':' in ref:
            try: float(ref.split(':', 1)[1])
            except ValueError: raise C.StudioError(f'{C.rel(path)}: color "{ref}": the part after ":" must be a number')

    # one cut per part: primitives that do not touch the rest would be silently dropped by the kit
    for p in parts:
        lost = disconnected(p['shape'])
        if lost:
            raise C.StudioError(f'{C.rel(path)}: part "{p["name"]}": shape primitive(s) {", ".join(f"#{i + 1} {list(p["shape"][i])[0]}" for i in lost)} '
                                f'do not touch the rest of the part and would be cut away; overlap them, or make them a part of their own')
    # bounding box (rest pose: parts hidden at rest do not count; `reach` adds them)
    mount = raw.get('mount', 'stand')          # a recipe may hang or ride a rod too (a marionette, a rod puppet)
    xs, ys, rxs, rys = [], [], [], []
    for p in parts:
        for q in p['shape']:
            for x, y in prim_points(q):
                rxs.append(x); rys.append(y)
                if not p.get('hidden'): xs.append(x); ys.append(y)
    if not xs: raise C.StudioError(f'{C.rel(path)}: every part is hidden at rest')
    y0, y1 = round(min(ys), 2), round(max(ys), 2)
    if mount == 'stand':
        if min(y0, min(rys)) < -0.05:
            raise C.StudioError(f'{C.rel(path)}: shapes reach below y = 0 ({y0:.2f}); a standing character stands on y = 0 '
                                f'(something that floats, hangs or flies: set mount: hang | rod | free and draw it round (0, 0))')
        height = y1
    else:
        height = round(y1 - y0, 2)
    width = round(max(xs) - min(xs), 2)
    box = [round(min(xs), 2), round(max(xs), 2), round(min(ys), 2), round(max(ys), 2)]
    reach = [round(min(rxs), 2), round(max(rxs), 2), round(min(rys), 2), round(max(rys), 2)]
    pbox = {}                                  # a pose that shows hidden parts is framed with them (the sheet reads it)
    for n, ps in poses.items():
        shown = [k for k, v in (ps.get('states') or {}).items() if v == 'on' and k in hidden]
        if shown:
            pts = [pt for p in parts if p['name'] in shown for q in p['shape'] for pt in prim_points(q)]
            pbox[n] = [round(min([box[0]] + [x for x, _ in pts]), 2), round(max([box[1]] + [x for x, _ in pts]), 2),
                       round(min([box[2]] + [y for _, y in pts]), 2), round(max([box[3]] + [y for _, y in pts]), 2)]

    sheet_src = deep_merge(base.get('sheet') or {}, raw.get('sheet') or {})
    motion_names = [n for n in poses if 'cycle' in poses[n]]
    sheet = {
        'expressions': [e for e in sheet_src.get('expressions', [n for n in poses if n not in motion_names]) if e in poses],
        'actions': [a for a in sheet_src.get('actions', []) if a in poses],
        'motions': [{'pose': m, 'dur': round(2 / float(poses[m]['cycle'].get('hz', 1.0)), 2)} for m in sheet_src.get('motions', motion_names) if m in poses and 'cycle' in poses[m]],
    }
    for lst in ('expressions', 'actions'):
        for n in sheet_src.get(lst, []):
            if n not in poses: raise C.StudioError(f'{C.rel(path)}: sheet.{lst} names pose "{n}", which does not exist')

    customs = sorted({p['print']['custom'] for p in parts if p['print'].get('custom')} | {m['cycle']['custom'] for m in poses.values() if m.get('cycle', {}).get('custom')})
    spec = {'id': raw['id'], 'name': raw['name'], 'seed': raw.get('seed', sum(map(ord, raw['id'])) % 97 + 1), 'height': height, 'width': width,
            'colors': colors, 'parts': parts, 'eyes': eyes, 'mouth': mouth, 'poses': poses, 'sheet': sheet, 'custom': customs,
            'box': box, 'reach': reach}
    if mount != 'stand':     # only non-standing characters carry these keys (standing specs stay as they were)
        # the paper kit traces outlines from y = 0 up: lift the whole drawing so nothing is below 0, and remember by how
        # much (origin_dy): the film places the group origin_dy lower, so the character's own (0, 0) sits on its mark
        dy = round(max(0.0, -min(y0, reach[2])) + 0.05, 3)     # hidden parts too: the kit cuts away y < 0
        lift = lambda x, y: (x, y + dy)
        spec['parts'] = [map_part(p, lift) for p in spec['parts']]
        for face in ('eyes', 'mouth'):
            if spec[face]: spec[face] = dict(spec[face], at=[spec[face]['at'][0], round(spec[face]['at'][1] + dy, 4)])
        spec['box'] = [box[0], box[1], round(box[2] + dy, 3), round(box[3] + dy, 3)]
        spec['reach'] = [reach[0], reach[1], round(reach[2] + dy, 3), round(reach[3] + dy, 3)]
        pbox = {n: [b[0], b[1], round(b[2] + dy, 3), round(b[3] + dy, 3)] for n, b in pbox.items()}
        spec.update({'mount': mount, 'origin_dy': dy, 'y0': round(y0 + dy, 3), 'y1': round(y1 + dy, 3),
                     'thread': raw.get('thread', True), 'rod': raw.get('rod', True)})
    spec['pose_box'] = pbox
    contract = {
        'id': raw['id'], 'name': raw['name'], 'height': height, 'width': width,
        'poses': [n for n in poses if n not in motion_names], 'motions': motion_names,
        'parts': names, 'root': parts[0]['name'],
        'eyes': {'lids': ['eLL', 'eRL'], 'pupils': ['eLP', 'eRP'], 'lid_states': ['half', 'sleepy', 'closed', 'happy']} if eyes else None,
        'mouth': {'part': 'mouth', 'states': MOUTH_STATES} if mouth else None,
        'head': 'head' if 'head' in pnames else None,
        'mount': mount, 'y0': y0 if mount != 'stand' else 0, 'y1': y1,
        'hidden_parts': hidden, 'reach': reach,
        'voice_hint': raw.get('voice_hint'),
        'source': C.rel(path),
        'style': raw.get('style'), 'design': raw.get('design'),
    }
    from studio_lint import lint_character
    contract['design_warnings'] = lint_character(raw, spec, style)
    return spec, contract


def custom_files(spec):
    out = []
    for name in spec.get('custom') or []:
        p = os.path.join(C.LIBRARY, 'custom', f'{name}.js')
        if not os.path.exists(p): raise C.StudioError(f'{spec["id"]}: custom "{name}" needs library/custom/{name}.js')
        out.append(p)
    return out


def source_files(path, raw=None):
    """Every file a character depends on (its YAML, library parts it uses, custom JS)."""
    raw = raw or C.load_yaml(path)
    files = [path]
    for p in (raw.get('parts') or []) + (raw.get('add') or []):
        if p.get('use'): files.append(os.path.join(C.LIBRARY, 'parts', f'{p["use"]}.yaml'))
    return files


# ---- the sheet page --------------------------------------------------------------------------------------------------
def write_sheet_page(build_dir, specs, title):
    os.makedirs(build_dir, exist_ok=True)
    C.save_json(os.path.join(build_dir, 'cast.json'), {'title': title, 'cast': specs})
    customs = sorted({c for s in specs for c in s.get('custom') or []})
    imports = {
        'three': f'{C.WEB_SKILL}/vendor/three/three.module.js',
        'papercraft/': f'{C.WEB_PAPERCRAFT}/',
        'studio/': f'{C.WEB_SKILL}/engine/',
        'library/': '/library/',
    }
    html = f'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>{title}</title><link rel="icon" href="data:,">
<style>html, body {{ margin: 0; height: 100%; overflow: hidden; background: #e8e0d0; }} canvas {{ display: block; }}</style>
<script>window.__CAST_URL = './cast.json'; window.__CUSTOM = {json.dumps(customs)};</script>
<script type="importmap">{json.dumps({'imports': imports})}</script>
</head><body><script type="module" src="{C.WEB_SKILL}/engine/sheet.js"></script></body></html>
'''
    page = os.path.join(build_dir, 'sheet.html')
    with open(page, 'w', encoding='utf-8') as f:
        f.write(html)
    return page


def render_sheet(page, out_dir, title, only=None):
    import subprocess
    script = os.path.join(C.PAPERCRAFT, 'scripts', 'character_sheet.py')
    cmd = [C.VENV_PY, script, C.ROOT, '--page', C.rel(page), '--out', out_dir, '--title', title]
    if only: cmd += ['--only', only]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise C.StudioError(f'character sheet render failed:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}')
    return r.stdout
