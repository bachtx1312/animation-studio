"""Design checks (warnings, never errors): what the craft rules say reads wrong, found from the data so the AI does
not have to remember it. Run by ./studio char and the cast check."""
import re

SHEET_BG = '#efe8da'


def _rgb(h):
    h = h.lstrip('#'); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def _mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))]


def resolve(colors, ref, depth=0):
    """'#hex' | 'name' | 'name:k' -> [r, g, b] (0..1), the engine's shade rule"""
    name, _, k = str(ref).partition(':')
    base = name if name.startswith('#') else colors.get(name)
    if base is None or depth > 8: return None
    if not base.startswith('#'):
        rgb = resolve(colors, base, depth + 1)
        if rgb is None: return None
        base = '#' + ''.join(f'{int(round(c * 255)):02x}' for c in rgb)
    if not k: return _rgb(base)
    k = float(k)
    return _mix(base, '#2b1a0e', min(1, -k)) if k < 0 else _mix(base, '#fff7e8', min(1, k))


def lum(rgb):
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)))
    return (lb + 0.05) / (la + 0.05)


def _strand_sources(raw, style):
    """(label, cut, curl max) for every strands-like source in the file: generate parts, kits, recipe params"""
    scut = (style or {}).get('cut')
    out = []
    def curl_max(c, dflt):
        c = dflt if c is None else c
        return max(c) if isinstance(c, (list, tuple)) else c
    for p in (raw.get('parts') or []) + (raw.get('add') or []):
        g = p.get('generate') or {}
        if g.get('kind') == 'strands':
            out.append((f'part {p.get("name")}', g.get('cut', 'smooth'), curl_max(g.get('curl'), [0.15, 0.45]), bool(g.get('toward') is not None)))
    for k in raw.get('kits') or []:
        if k.get('kit') in ('hair', 'beard'):
            kc = k.get('cut', scut or 'smooth')
            out.append((f'kit {k["kit"]}', kc, curl_max(k.get('curl'), [0.19, 0.35] if kc == 'angular' else [0.0, 0.2]), 'toward' in k))
    return out


def lint_character(raw, spec, style=None, ground=None):
    w = []
    cid = raw.get('id')
    d = raw.get('design') or {}
    if not d:
        w.append(f'{cid}: no `design` block: record the direction the user chose (intent, keep, avoid, props, references) so later sessions follow it')
    if not raw.get('style'):
        w.append(f'{cid}: no `style` ({"/".join(__import__("studio_kits").load_styles())}): the recipe\'s own defaults decide the look; choose one from the design direction')
    # locks that read as tentacles / noodles, or drift from the style
    for label, cut, cmax, swept in _strand_sources(raw, style):
        if cut != 'angular' and cmax is not None and cmax >= 0.3:
            w.append(f'{cid}: {label}: smooth locks with curls up to {cmax} read as tentacles or noodles: fewer, wider locks, curl ≤ 0.25, or cut: angular')
        if style and style.get('cut') and cut != style['cut']:
            w.append(f'{cid}: {label}: cut {cut} but the style "{style["name"]}" cuts {style["cut"]} (a deliberate exception? say so in design.keep)')
    # what is shown only by a pose (a stream, a tear, a spark) must stand out from the paper behind it
    colors = spec.get('colors') or {}
    bgs = [('the sheet paper', SHEET_BG)] + ([('the brief\'s ground', ground)] if ground else [])
    hidden = [p for p in spec.get('parts') or [] if p.get('hidden')]
    for nm, bg in bgs:
        low = [p['name'] for p in hidden if (rgb := resolve(colors, p['print']['base'])) and contrast(rgb, _rgb(bg)) < 1.25]
        if hidden and len(low) * 2 >= len(hidden):
            w.append(f'{cid}: {", ".join(low[:4])}{"…" if len(low) > 4 else ""}: too close to {nm} ({bg}) to read: a value step darker or more saturated')
    # props the design says the story needs
    names = [p['name'] for p in spec.get('parts') or []]
    for prop in d.get('props') or []:
        if not any(prop.lower() in n.lower() for n in names):
            w.append(f'{cid}: design.props names "{prop}" but no part is called like it (a kit? `kit: {prop}` if there is one)')
    return w


STOP = {'in', 'out', 'up', 'down', 'to', 'at', 'on', 'off', 'the', 'a', 'hard', 'fast', 'slow', 'left', 'right', 'back', 'away', 'around', 'again'}


def lint_actions(who, actions, contract, verbs):
    """script actions a character cannot do: no pose of that name, or a word in it that no part matches (a prop)"""
    w = []
    known = set(contract['poses']) | set(contract['motions'])
    parts = [p.lower() for p in contract['parts']]
    for a in sorted(set(actions)):
        if a in known or a in verbs or a.split(':')[0] + ':' in ('walk_to:', 'move_to:', 'fly_to:', 'look_at:'): continue
        near = [p for p in known if any(t in p for t in re.split(r'[_\-]', a) if len(t) > 2 and t not in STOP)]
        hint = f' (`{a}: {{ use: <pose> }}` from: {", ".join(sorted(near)[:4])})' if near else ''
        w.append(f'{who}: the script uses action "{a}", which is neither a verb nor one of its poses: add a pose "{a}"{hint}')
        for tok in re.split(r'[_\-]', a)[1:]:
            if len(tok) > 2 and tok not in STOP and not any(tok in p for p in parts):
                w.append(f'{who}: action "{a}" names "{tok}" but no part is called like it (a prop the story needs? a kit, or add it to design.props)')
    return w
