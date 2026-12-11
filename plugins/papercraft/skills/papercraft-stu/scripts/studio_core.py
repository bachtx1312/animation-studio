"""Core of the studio CLI: paths, YAML / JSON IO, the episode state (project.json), digests and the approval gates."""
import datetime, hashlib, json, os, sys

import yaml

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # this skill's folder, wherever it is installed


def _project_root():
    """the project the studio works on: $STUDIO_ROOT (set by the ./studio wrapper), else the nearest folder up from
    the current directory holding episodes/, library/ or a ./studio wrapper, else the folder that holds .claude/"""
    env = os.environ.get('STUDIO_ROOT')
    if env: return os.path.abspath(env)
    d = os.getcwd()
    while True:
        if any(os.path.exists(os.path.join(d, m)) for m in ('episodes', 'library', 'studio')): return d
        up = os.path.dirname(d)
        if up == d: break
        d = up
    return os.path.dirname(os.path.dirname(os.path.dirname(SKILL)))


ROOT = _project_root()
# the paper engine (papercraft 0.7.0, MIT) is VENDORED inside this skill: nothing outside the skill is needed at run
# time. `./studio vendor-update --from <papercraft dir>` refreshes it (vendor/papercraft/VENDOR.json lists the files).
PAPERCRAFT = os.path.join(SKILL, 'vendor', 'papercraft')
EPISODES = os.path.join(ROOT, 'episodes')
LIBRARY = os.path.join(ROOT, 'library')
VENV_PY = os.path.join(ROOT, '.venv', 'bin', 'python')

# web paths: the local server serves ROOT. A skill installed outside the project (e.g. ~/.claude/skills) is reached
# through a link ROOT/.studio-skill -> the skill folder.
def _web_skill():
    if os.path.commonpath([SKILL, ROOT]) == ROOT: return SKILL
    link = os.path.join(ROOT, '.studio-skill')
    if not os.path.islink(link) or os.path.realpath(link) != os.path.realpath(SKILL):
        if os.path.islink(link): os.remove(link)
        os.symlink(SKILL, link)
    return link


WEB_SKILL_DIR = _web_skill()
WEB_SKILL = '/' + os.path.relpath(WEB_SKILL_DIR, ROOT).replace(os.sep, '/')
WEB_PAPERCRAFT = WEB_SKILL + '/vendor/papercraft'

# ---- the steps ------------------------------------------------------------------------------------------------------
# id, folder, title, deps, implemented
STEPS = [
    ('brief', '01_brief', 'Brief', [], True),
    ('script', '02_script', 'Kịch bản', ['brief'], True),
    ('cast', '03_cast', 'Nhân vật', ['script'], True),
    ('voice', '04_voice', 'Giọng nói', ['script', 'cast'], True),
    ('block', '05_block', 'Dàn cảnh', ['script', 'cast', 'voice'], True),
    ('sets', '06_sets', 'Bối cảnh', ['block'], True),
    ('animatic', '07_animatic', 'Animatic', ['script', 'cast', 'voice', 'block', 'sets'], True),
    ('render', '08_render', 'Render', ['animatic'], True),
    ('post', '09_post', 'Hậu kỳ', ['render'], True),
]
STEP = {s[0]: {'id': s[0], 'folder': s[1], 'title': s[2], 'deps': s[3], 'implemented': s[4]} for s in STEPS}
ORDER = [s[0] for s in STEPS]


class StudioError(Exception):
    pass


def die(msg):
    print(f'error: {msg}', file=sys.stderr)
    sys.exit(1)


# ---- IO -------------------------------------------------------------------------------------------------------------
def load_yaml(path):
    if not os.path.exists(path):
        raise StudioError(f'missing file: {rel(path)}')
    with open(path, encoding='utf-8') as f:
        try:
            return yaml.safe_load(f) or {}
        except yaml.YAMLError as e:
            raise StudioError(f'{rel(path)}: invalid YAML: {e}')


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def rel(path):
    try:
        return os.path.relpath(path, ROOT)
    except ValueError:
        return path


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def digest(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def file_digest(path):
    if not os.path.exists(path):
        return None
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        h.update(f.read())
    return h.hexdigest()[:16]


# ---- episodes -------------------------------------------------------------------------------------------------------
class Episode:
    def __init__(self, ep_id):
        self.id = ep_id
        self.dir = os.path.join(EPISODES, ep_id)
        if not os.path.isdir(self.dir):
            raise StudioError(f'no episode "{ep_id}" (episodes/: {", ".join(list_episodes()) or "empty"})')
        self.state_path = os.path.join(self.dir, 'project.json')
        self.state = load_json(self.state_path, {'id': ep_id, 'steps': {}})

    def path(self, *p):
        return os.path.join(self.dir, *p)

    def step_dir(self, step):
        return self.path(STEP[step]['folder'])

    def save(self):
        save_json(self.state_path, self.state)

    def st(self, step):
        return self.state['steps'].setdefault(step, {'status': 'todo'})

    def brief(self):
        return load_yaml(self.path('01_brief', 'brief.yaml'))

    def script(self):
        return load_yaml(self.path('02_script', 'script.yaml'))


def list_episodes():
    if not os.path.isdir(EPISODES):
        return []
    return sorted(d for d in os.listdir(EPISODES) if os.path.isfile(os.path.join(EPISODES, d, 'project.json')))


# ---- status ---------------------------------------------------------------------------------------------------------
def step_view(ep, step):
    """The data a step's approval stands on: {item_id: data}. Imported lazily (steps imports this module)."""
    import studio_steps
    return studio_steps.VIEWS[step](ep)


def compute_status(ep, step, cache=None):
    """todo | draft | review | approved | stale | blocked; plus the changed items for stale."""
    cache = cache if cache is not None else {}
    if step in cache:
        return cache[step]
    s = ep.st(step)
    info = {'status': s.get('status', 'todo'), 'changed': [], 'blocked_by': []}
    for d in STEP[step]['deps']:
        ds = compute_status(ep, d, cache)
        if ds['status'] != 'approved':
            info['blocked_by'].append(d)
    if info['status'] in ('approved', 'review'):
        try:
            items = step_view(ep, step)
        except StudioError as e:
            items = {'__error__': str(e)}
        old = s.get('items' if info['status'] == 'approved' else 'built', {})
        cur = {k: digest(v) for k, v in items.items()}
        changed = sorted(set(k for k in cur if old.get(k) != cur[k]) | set(k for k in old if k not in cur))
        if changed:
            info['status'] = 'stale' if info['status'] == 'approved' else 'draft'   # review: edited since the build
            info['changed'] = changed
        elif info['status'] == 'approved' and info['blocked_by']:
            info['status'] = 'stale'                                                 # approved on inputs that changed since
            info['changed'] = [f'(upstream: {", ".join(info["blocked_by"])})']
    cache[step] = info
    return info


def require_deps(ep, step):
    cache = {}
    bad = []
    for d in STEP[step]['deps']:
        st = compute_status(ep, d, cache)
        if st['status'] != 'approved':
            bad.append(f'{d} ({st["status"]})')
    if bad:
        raise StudioError(f'step "{step}" needs its inputs approved first: {", ".join(bad)}. Run: studio status {ep.id}')
