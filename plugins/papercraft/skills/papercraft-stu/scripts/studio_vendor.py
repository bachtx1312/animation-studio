"""The vendored paper engine: vendor/papercraft/ holds the files of the papercraft skill this studio runs on (MIT).
VENDOR.json records where each file came from and its sha256; `./studio vendor-update --from <dir>` copies a newer
papercraft in, reports what changed and keeps the attribution. Nothing else of papercraft is used at run time."""
import datetime, hashlib, json, os, re, shutil

import studio_core as C

# vendored path (in vendor/papercraft) -> path inside a papercraft skill folder
FILES = {
    'lib/paperkit-2d.js': 'assets/lib/paperkit-2d.js',
    'lib/paperkit-3d.js': 'assets/lib/paperkit-3d.js',
    'lib/paper-puppet.js': 'assets/lib/paper-puppet.js',
    'lib/paper-motion.js': 'assets/lib/paper-motion.js',
    'lib/paper-life.js': 'assets/lib/paper-life.js',
    'lib/paper-music.js': 'assets/lib/paper-music.js',
    'lib/paper-sound.js': 'assets/lib/paper-sound.js',
    'templates/popup-3d/harness.js': 'assets/templates/popup-3d/harness.js',
    'scripts/capture.py': 'scripts/capture.py',
    'scripts/character_sheet.py': 'scripts/character_sheet.py',
}
MANIFEST = os.path.join(C.PAPERCRAFT, 'VENDOR.json')


def sha(path):
    with open(path, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()


def meta_of(src):
    m = {'name': 'papercraft', 'version': None, 'author': None, 'license': None}
    p = os.path.join(src, 'SKILL.md')
    if os.path.exists(p):
        head = open(p, encoding='utf-8').read().split('\n---', 2)[0]
        for key, rx in (('version', r'version:\s*"?([\w.\-]+)"?'), ('author', r'author:\s*(\S+)'), ('license', r'license:\s*(\S+)')):
            mm = re.search(rx, head)
            if mm: m[key] = mm.group(1)
    return m


def write_manifest(src, meta):
    data = {'source': meta, 'copied_from': src, 'copied_at': datetime.date.today().isoformat(),
            'files': {v: {'from': s, 'sha256': sha(os.path.join(C.PAPERCRAFT, v))} for v, s in FILES.items()}}
    C.save_json(MANIFEST, data)
    return data


def check():
    """every vendored file present and unmodified since it was vendored"""
    man = C.load_json(MANIFEST)
    if not man: raise C.StudioError('vendor/papercraft/VENDOR.json is missing')
    bad = []
    for v, info in man['files'].items():
        p = os.path.join(C.PAPERCRAFT, v)
        if not os.path.exists(p): bad.append(f'missing {v}')
        elif sha(p) != info['sha256']: bad.append(f'modified {v}')
    return man, bad


def update(src):
    src = os.path.abspath(os.path.expanduser(src))
    miss = [s for s in FILES.values() if not os.path.exists(os.path.join(src, s))]
    if miss: raise C.StudioError(f'{src} is not a papercraft skill folder (missing {", ".join(miss[:4])})')
    meta = meta_of(src)
    changed = []
    for v, s in FILES.items():
        dst = os.path.join(C.PAPERCRAFT, v)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst) or sha(dst) != sha(os.path.join(src, s)):
            shutil.copyfile(os.path.join(src, s), dst); changed.append(v)
    write_manifest(src, meta)
    return meta, changed
