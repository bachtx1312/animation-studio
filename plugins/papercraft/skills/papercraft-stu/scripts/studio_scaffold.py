"""./studio scaffold <ep> <step>: starting files for a step, written from what is already approved, so the AI edits a
filled draft instead of writing it from nothing. Never overwrites an existing file.

Drafts carry STRUCTURE only (sizes from the real characters, marks from the real cast, colours from the brief's
palette, light from the brief's time of day). No place, prop, plant, colour or mood of any other story is put in."""
import hashlib, os

import yaml

import studio_core as C
import studio_steps as S


def dump(path, data, header):
    if os.path.exists(path):
        print(f'  keep {C.rel(path)} (exists)'); return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(header.rstrip() + '\n')
        f.write(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120, default_flow_style=None))
    print(f'  wrote {C.rel(path)}'); return True


def scene_roles(scene, narrator):
    out = []
    for b in S.beats({'scenes': [scene]}):
        if b['who'] and b['who'] != narrator and b['who'] not in out: out.append(b['who'])
    return out


def mark_names(n):
    return {1: ['center'], 2: ['left', 'right'], 3: ['left', 'center', 'right']}.get(n) or [f'pos{i + 1}' for i in range(n)]


def stage_for(roles, size, aspect=16 / 9, flying=()):
    """marks spread for the roles that share a set, spaced by their real widths; plus off-stage marks for entrances.
    The back drop is tall enough for the NARROWEST format of the brief to show everyone in a wide shot."""
    sky = [r for r in roles if r in flying]
    roles = [r for r in roles if r not in flying]               # on the floor
    n = max(1, len(roles))
    widest = max([size.get(r, (4, 3))[1] for r in roles + sky] or [3])
    tallest = max([size.get(r, (4, 3))[0] for r in roles] or [4])
    gap = max(widest * 1.7, tallest * 0.9, 4.0)
    width = round(max(tallest * 4.5, gap * (n + 1) + 6), 1)
    span = gap * (n - 1) + widest + tallest * 2.2                 # what a wide shot of all of them must hold
    need_h = span / aspect / 0.8                                  # frame height for that span, at 80 % of the back drop
    names = mark_names(n)
    xs = [round((i - (n - 1) / 2) * gap, 2) for i in range(n)]
    marks = {nm: [x, 0] for nm, x in zip(names, xs)}
    if n >= 2: marks.update({'back_left': [round(-gap / 2, 2), -2.5], 'back_right': [round(gap / 2, 2), -2.5]})
    marks.update({'off_left': [round(-width / 2 - widest * 1.5, 2), 0], 'off_right': [round(width / 2 + widest * 1.5, 2), 0]})
    height = max(tallest * 3.2, 12, need_h)
    sky_names = []
    if sky:                                                    # marks in the air for hanging / rod / free characters
        big = max(size.get(r, (4, 3))[0] for r in sky)
        y = round((tallest if roles else 0) * 1.35 + big * 0.7, 2)
        k = len(sky)
        sky_names = {1: ['sky_center'], 2: ['sky_left', 'sky_right'], 3: ['sky_left', 'sky_center', 'sky_right']}.get(k) or [f'sky{i + 1}' for i in range(k)]
        sgap = max(big * 1.6, 5)
        for i, nm in enumerate(sky_names): marks[nm] = [round((i - (k - 1) / 2) * sgap, 2), -3, y]
        marks.update({'sky_off_left': [round(-width / 2 - big * 1.5, 2), -3, y], 'sky_off_right': [round(width / 2 + big * 1.5, 2), -3, y]})
        height = max(height, (y + big * 0.6 + 1) / 0.8, (y + big * 0.6 + 1) * 1.25)
    return width, round(height, 1), names, marks, sky_names


def block(ep):
    sc = ep.script(); nar = S.narrator_id(sc)
    cons = S.compile_cast(ep)[1]
    size = {c['role']: (c['height'], c['width']) for c in cons}
    flying = {c['role'] for c in cons if c.get('mount', 'stand') != 'stand'}
    aspects = []
    for f in ep.brief()['formats']:
        a, b = f['aspect'].split(':'); aspects.append(float(a) / float(b))
    narrow = min(aspects)
    by_set = {}
    for scene in sc['scenes']:
        if scene.get('set'): by_set.setdefault(scene['set'], [])
        for r in scene_roles(scene, nar):
            if scene.get('set') and r not in by_set[scene['set']]: by_set[scene['set']].append(r)
    placing = {}
    for sid, roles in by_set.items():
        width, height, names, marks, sky_names = stage_for(roles, size, narrow, flying)
        placing[sid] = (names, sky_names)
        dump(ep.path('05_block', 'sets', f'{sid}.set.yaml'),
             {'id': sid, 'width': width, 'back': -6, 'front': 6, 'height': height, 'marks': marks},
             f'# Khung bối cảnh "{sid}" (contract). Schema: schemas/set_contract.schema.json\n'
             f'# Tính từ kích thước thật của các vai dùng bối cảnh này ({", ".join(roles) or "chưa có vai"}). marks: tên -> [x, z];\n'
             f'# x trái âm / phải dương, z âm = xa; [x, z, y]: mốc trên không (sky_*) cho vai mount hang / rod / free.\n'
             f'# off_left / off_right (sky_off_*): ngoài sân khấu (đi vào / ra bằng walk_to, fly_to).\n'
             f'# Bối cảnh thật (bước 6) phải giữ đúng width / back / front / marks.')
    shots = {}
    for scene in sc['scenes']:
        roles = scene_roles(scene, nar)
        names, sky_names = placing.get(scene.get('set'), (mark_names(len(roles)), []))
        for i, shot in enumerate(scene['shots']):
            spk = []
            for b in S.beats({'scenes': [{'id': scene['id'], 'shots': [shot]}]}):
                if b['text'] and b['who'] != nar and b['who'] not in spk: spk.append(b['who'])
            ent = {}
            if i == 0:
                ent['camera'] = {'preset': 'wide', 'move': 'push_in'}
                ground = [r for r in roles if r not in flying]; air = [r for r in roles if r in flying]
                cast = {r: {'at': names[j % len(names)]} for j, r in enumerate(ground)}
                cast.update({r: {'at': sky_names[j % len(sky_names)]} for j, r in enumerate(air) if sky_names})
                if cast: ent['cast'] = cast
            elif len(spk) == 1: ent['camera'] = {'preset': 'medium', 'on': spk[0], 'move': 'push_in'}
            elif len(spk) >= 2: ent['camera'] = {'preset': 'two_shot', 'on': spk[:2], 'move': 'drift_right'}
            else: ent['camera'] = {'preset': 'wide', 'move': 'drift_left'}
            shots[shot['id']] = ent
    dump(ep.path('05_block', 'blocking.yaml'), {'defaults': {'camera': {'preset': 'medium', 'move': 'push_in'}}, 'shots': shots},
         '# Dàn cảnh (bản nháp đoán từ kịch bản: sửa theo ý đồ của bạn). Schema: schemas/blocking.schema.json\n'
         '# shot: camera { preset: wide | medium | close | two_shot, on, move, focus, pitch, fov } + cast { vai: { at, pose, face } }\n'
         '# defaults: camera / framing / timing cho cả tập (references/steps/05-block.md).')


def palette_pick(pal, keys, used):
    for k in pal:
        if any(w in k.lower() for w in keys) and k not in used: used.add(k); return k
    for k in pal:
        if k not in used: used.add(k); return k
    return next(iter(pal), None)


def sets(ep):
    import studio_film as F
    br = ep.brief(); pal = dict(br.get('palette') or {})
    if len(pal) < 3:
        raise C.StudioError('the brief needs a palette (3+ roles -> #hex, from this story) before sets can be drafted: 01_brief/brief.yaml')
    tod = br.get('time_of_day')
    for sid, c in F.set_contracts(ep).items():
        used = set()
        ground = palette_pick(pal, ('ground', 'floor', 'earth', 'sand', 'nền', 'sàn', 'đất'), used)
        back = palette_pick(pal, ('back', 'wall', 'sky', 'tường', 'trời', 'phông'), used)
        near = palette_pick(pal, ('front', 'near', 'strip', 'gần'), used)
        side = palette_pick(pal, ('side', 'frame', 'dark', 'shadow', 'tối', 'cánh'), used)
        data = {'id': sid, 'name': sid, 'width': c['width'], 'back': c['back'], 'front': c['front'], 'height': c['height'], 'marks': c['marks'],
                'colors': pal}
        if tod: data['light'] = {'preset': tod}
        data['elements'] = [
            {'type': 'ground', 'color': ground},
            {'type': 'backdrop', 'color': back, 'relief': {'kind': 'none'}},
            {'type': 'strip', 'z': c['front'] - 1, 'kind': 'plain', 'color': near, 'height': 1.0},
            {'type': 'strip', 'z': c['front'], 'kind': 'plain', 'color': f'{near}:-0.15', 'height': 0.7},
            {'type': 'flats', 'color': side},
        ]
        dump(os.path.join(C.LIBRARY, 'sets', f'{sid}.yaml'), data,
             f'# Bối cảnh thật "{sid}": bộ KHUNG trung tính, chưa có nội dung. Thiết kế nơi chốn của câu chuyện từ brief\n'
             f'# (references/set-yaml.md: backdrop relief, hills, tree, bush, rock, flower, flat, ledge, scatter, life).\n'
             f'# Giữ width / back / front / marks đúng như 05_block/sets/{sid}.set.yaml.'
             + ('' if tod else '\n# TODO: thêm light: { preset: ... } (brief chưa có time_of_day)'))
        if not tod: print(f'  note: the brief has no time_of_day: add `light: {{ preset: ... }}` to library/sets/{sid}.yaml')


MOOD_WORDS = [  # (score mood, words in the brief's mood, any language listed)
    ('sad', ('sad', 'melanchol', 'grief', 'lonely', 'buồn', 'u buồn', 'cô đơn', 'tiếc')),
    ('tense', ('tense', 'suspense', 'scary', 'mysterious', 'dark', 'hồi hộp', 'căng', 'sợ', 'bí ẩn', 'u ám')),
    ('playful', ('playful', 'funny', 'comic', 'humor', 'humour', 'silly', 'cheerful', 'vui', 'hài', 'nghịch', 'tinh nghịch', 'dí dỏm')),
    ('warm', ('warm', 'tender', 'cozy', 'cosy', 'gentle', 'heartfelt', 'ấm', 'dịu', 'thân thương', 'trìu mến')),
    ('calm', ('calm', 'peaceful', 'quiet', 'serene', 'bình yên', 'yên', 'tĩnh', 'nhẹ nhàng')),
]
KEYS = ['C', 'D', 'Eb', 'E', 'F', 'G', 'A', 'Bb']


def animatic(ep):
    mood = (ep.brief().get('mood') or '').lower()
    hits = [(m, w) for m, ws in MOOD_WORDS for w in ws if w in mood]
    m, why = (hits[0][0], f'"{hits[0][1]}" in the brief\'s mood') if hits else ('calm', 'no mood word matched: a neutral choice, set it yourself')
    key = KEYS[int(hashlib.sha1(ep.id.encode()).hexdigest(), 16) % len(KEYS)]
    dump(ep.path('07_animatic', 'score.yaml'), {'mood': m, 'key': key, 'gain': 0.5, 'seed': int(hashlib.sha1(ep.id.encode()).hexdigest()[:4], 16)},
         f'# Nhạc felt piano tự sinh. Schema: schemas/score.schema.json\n# mood: calm | warm | playful | sad | tense ({m}: {why}); off: true = không nhạc; bells: [{{ beat: <id beat>, note: 77 }}]')
    print(f'  score mood: {m} ({why}), key {key}')
    p = ep.path('07_animatic', 'acting.yaml')
    if not os.path.exists(p):
        with open(p, 'w', encoding='utf-8') as f:
            f.write('# Chỉ ghi NGOẠI LỆ: chớp mắt, thở, khẩu hình, nhìn người đang nói đã tự động.\n# Schema: schemas/acting.schema.json. Dạng:\n'
                    '# <id beat>:\n#   - { who: <vai>, do: <động từ hoặc tư thế>, delay: <giây> }\n{}\n')
        print(f'  wrote {C.rel(p)}')


def post(ep):
    dump(ep.path('09_post', 'deliver.yaml'), {'subtitles': True, 'srt': True, 'font': 'Noto Sans', 'size': 54, 'lufs': -16, 'bed': 14, 'duck': 0.25, 'crf': 20},
         '# Xuất bản cuối. Schema: schemas/deliver.schema.json (chọn theo nền tảng: lufs -14 cho YouTube / mạng xã hội, -16 cho podcast-style...)')


SCAFFOLDS = {'block': block, 'sets': sets, 'animatic': animatic, 'post': post}
