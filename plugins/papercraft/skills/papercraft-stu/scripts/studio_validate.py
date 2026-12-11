"""Validate YAML data against the JSON Schemas in schemas/ and report every problem with its path."""
import json, os

import jsonschema

import studio_core as C

_cache = {}


def schema(name):
    if name not in _cache:
        with open(os.path.join(C.SKILL, 'schemas', f'{name}.schema.json'), encoding='utf-8') as f:
            _cache[name] = json.load(f)
    return _cache[name]


def errors(data, name):
    v = jsonschema.Draft202012Validator(schema(name))
    out = []
    for e in sorted(v.iter_errors(data), key=lambda e: list(e.absolute_path)):
        where = '.'.join(str(p) for p in e.absolute_path) or '(root)'
        out.append(f'{where}: {e.message}')
    return out


def validate(data, name, label):
    errs = errors(data, name)
    if errs:
        raise C.StudioError(f'{label} does not match schemas/{name}.schema.json:\n  ' + '\n  '.join(errs[:20]))
