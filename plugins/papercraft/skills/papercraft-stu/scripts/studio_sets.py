"""Compile a set YAML (library/sets/<id>.yaml) into the spec engine/set-builder.js builds, and check it against an
episode's set contract (05_block/sets/<id>.set.yaml): same width and the same marks, so the approved blocking holds."""
import os

import studio_core as C
from studio_validate import validate

REQUIRED = {
    'ground': ['color'], 'backdrop': ['color'], 'hills': ['colors'], 'flat': ['x', 'z', 'shape', 'print'],
    'tree': ['x', 'z', 'height', 'trunk', 'crown'], 'bush': ['x', 'z', 'width', 'colors'], 'rock': ['x', 'z', 'width', 'color'],
    'flower': ['x', 'z', 'petal', 'center', 'stem'],
    'strip': ['z', 'color'], 'ledge': ['z', 'color'], 'flats': ['color'], 'scatter': ['item', 'count', 'x', 'z'],
}
OPTIONAL = {
    'ground': ['colors', 'marks'], 'backdrop': ['z', 'width', 'height', 'colors', 'relief', 'top'],
    'hills': ['z', 'height', 'width', 'bumps', 'step', 'sway'], 'flat': ['yaw', 'sway', 'scale', 'name'],
    'tree': ['kind', 'width', 'sway'], 'bush': ['height', 'sway'], 'rock': ['height'],
    'flower': ['height'], 'strip': ['kind', 'height', 'width', 'sway', 'accent'], 'ledge': ['height', 'width', 'accent'],
    'flats': ['width', 'inset', 'z', 'height', 'accent'], 'scatter': ['seed', 'scale'],
}
LIFE = {'motes', 'fallers', 'flyers', 'flock', 'mist', 'puffs'}


LIGHT_NEED = ('key', 'key_dir', 'fill', 'leak')


def light_presets():
    return C.load_yaml(os.path.join(C.SKILL, 'presets', 'lights.yaml'))


def resolve_light(light, where):
    """light: { preset: <name>, ...overrides } or every value written out; key, key_dir, fill and leak must end up set"""
    if not light:
        raise C.StudioError(f'{where}: a set needs its own light: `light: {{ preset: <name> }}` ({", ".join(light_presets())}) and/or key, key_dir, fill, leak; the time of day and the place decide it, there is no default')
    out = {}
    if light.get('preset'):
        pr = light_presets()
        if light['preset'] not in pr: raise C.StudioError(f'{where}: light preset "{light["preset"]}" (have: {", ".join(pr)})')
        out.update(pr[light['preset']])
    out.update({k: v for k, v in light.items() if k != 'preset'})
    miss = [k for k in LIGHT_NEED if k not in out]
    if miss: raise C.StudioError(f'{where}: light needs {", ".join(miss)} (or a preset)')
    return out


def check_element(el, where, colors):
    t = el['type']
    keys = set(el) - {'type'}
    miss = [k for k in REQUIRED[t] if k not in el]
    if miss: raise C.StudioError(f'{where} ({t}): missing {", ".join(miss)}')
    extra = keys - set(REQUIRED[t]) - set(OPTIONAL[t])
    if extra: raise C.StudioError(f'{where} ({t}): unknown keys {", ".join(sorted(extra))} (allowed: {", ".join(REQUIRED[t] + OPTIONAL[t])})')
    if t == 'scatter':
        it = el['item']
        if it.get('type') not in ('tree', 'bush', 'rock', 'flower', 'flat'): raise C.StudioError(f'{where}: scatter item type must be tree, bush, rock, flower or flat')
        check_element(dict(it, x=0, z=0), where + '.item', colors)
        for k in ('x', 'z'):
            if not (isinstance(el[k], list) and len(el[k]) == 2): raise C.StudioError(f'{where}: scatter {k} must be [from, to]')
    refs = []
    def walk(o, key=None):
        if isinstance(o, dict):
            for k, v in o.items(): walk(v, k)
        elif isinstance(o, list):
            for v in o: walk(v, key)
        elif isinstance(o, str) and key in ('color', 'colors', 'trunk', 'crown', 'petal', 'center', 'stem', 'accent', 'base'):
            refs.append(o)
    walk(el)
    for r in refs:
        n = r.split(':')[0]
        if not n.startswith('#') and n not in colors:
            raise C.StudioError(f'{where}: colour "{r}" is neither #hex nor a name in colors')


def compile_set(path):
    raw = C.load_yaml(path)
    validate(raw, 'set', C.rel(path))
    if os.path.basename(path) != f'{raw["id"]}.yaml': raise C.StudioError(f'{C.rel(path)}: id is "{raw["id"]}"')
    colors = raw.get('colors') or {}
    raw['light'] = resolve_light(raw.get('light'), C.rel(path))
    for i, el in enumerate(raw['elements']): check_element(el, f'{C.rel(path)} elements[{i}]', colors)
    for i, lf in enumerate(raw.get('life') or []):
        if lf['kind'] not in LIFE: raise C.StudioError(f'{C.rel(path)} life[{i}]: kind must be one of {", ".join(sorted(LIFE))}')
    customs = sorted({el['print']['custom'] for el in raw['elements'] if el['type'] == 'flat' and el['print'].get('custom')})
    spec = dict(raw)
    spec.setdefault('seed', sum(map(ord, raw['id'])) % 97 + 1)
    spec.setdefault('back', -6); spec.setdefault('front', 6); spec.setdefault('height', 20)
    spec['custom'] = customs
    return spec


def check_against(spec, contract):
    errs = []
    if abs(spec['width'] - contract['width']) > 0.01: errs.append(f'width {spec["width"]} ≠ contract {contract["width"]}')
    for k in ('back', 'front'):
        if abs(spec.get(k, 0) - contract.get(k, 0)) > 0.01: errs.append(f'{k} {spec.get(k)} ≠ contract {contract.get(k)}')
    for m, xz in contract['marks'].items():
        if m not in spec['marks']: errs.append(f'mark "{m}" is missing')
        elif len(spec['marks'][m]) != len(xz) or max(abs(a - b) for a, b in zip(spec['marks'][m], xz)) > 0.01: errs.append(f'mark "{m}" {spec["marks"][m]} ≠ contract {xz}')
    if errs: raise C.StudioError(f'library/sets/{spec["id"]}.yaml does not keep its contract (05_block/sets/{spec["id"]}.set.yaml):\n  ' + '\n  '.join(errs))
