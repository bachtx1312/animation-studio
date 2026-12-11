"""Voice step: TTS providers (edge-tts first), the per-line voice settings, the cache, timing and speech spans.

Every line is synthesised ONCE per (provider, voice, rate, pitch, volume, text): the cache lives in
episodes/<ep>/04_voice/.cache, so changing one line re-synthesises one file. timing.json is the contract later steps
read: each line's real duration, where the speech starts and ends inside its clip, its words and its speaking spans
(mouth movement), plus a provisional back-to-back placement to judge the film's length.
"""
import asyncio, hashlib, json, os, re, shutil, subprocess, time

import studio_core as C

DEFAULT_VOICE = {'rate': '+0%', 'pitch': '+0Hz', 'volume': '+0%'}   # no voice: voices.yaml names it for the brief's language


# ---- settings -------------------------------------------------------------------------------------------------------
def _num(s, unit):
    m = re.match(r'^([+-]?\d+)' + re.escape(unit) + '$', s or '')
    return int(m.group(1)) if m else 0


def _add(a, b, unit):
    v = _num(a, unit) + _num(b, unit)
    return f'{"+" if v >= 0 else "-"}{abs(v)}{unit}'


def settings_for(voices, line):
    """role voice <- emotion offsets (added) <- per-line override (replaces)."""
    s = dict(DEFAULT_VOICE)
    s.update(voices.get('default') or {})
    role = (voices.get('roles') or {}).get(line['who'])
    if role: s.update(role)
    emo = (voices.get('emotions') or {}).get(line.get('emotion') or '')
    if emo:
        for k, unit in (('rate', '%'), ('pitch', 'Hz'), ('volume', '%')):
            if k in emo: s[k] = _add(s[k], emo[k], unit)
        if 'voice' in emo: s['voice'] = emo['voice']
    s.update((voices.get('lines') or {}).get(line['id']) or {})
    if not s.get('voice'): raise C.StudioError(f'line {line["id"]} ({line["who"]}): no voice (set roles.{line["who"]}.voice or default.voice in voices.yaml)')
    return s


# ---- providers ------------------------------------------------------------------------------------------------------
class EdgeTTS:
    name = 'edge-tts'

    def synth(self, text, s, out_mp3):
        """-> (words [{t0, t1, text}] in seconds, the settings really used); writes out_mp3"""
        import edge_tts
        tries = [(s['rate'], s['pitch'])] * 3 + [(s['rate'], '+0Hz'), ('+0%', '+0Hz')]
        last = None
        for attempt, (rt, pt) in enumerate(tries):
            async def go():
                com = edge_tts.Communicate(text, s['voice'], rate=rt, pitch=pt, volume=s.get('volume', '+0%'), boundary='WordBoundary')
                audio, words = bytearray(), []
                async for ch in com.stream():
                    if ch['type'] == 'audio': audio += ch['data']
                    elif ch['type'] == 'WordBoundary':
                        t0 = ch['offset'] / 1e7; words.append({'t0': round(t0, 3), 't1': round(t0 + ch['duration'] / 1e7, 3), 'text': ch['text']})
                return bytes(audio), words
            try:
                audio, words = asyncio.run(go())
                if len(audio) > 2000:
                    with open(out_mp3, 'wb') as f: f.write(audio)
                    return words, dict(s, rate=rt, pitch=pt)
            except Exception as e:      # network hiccups, rate limits, refused combinations
                last = e
            time.sleep(1.2 * (attempt + 1))
        raise C.StudioError(f'edge-tts failed for "{text[:50]}" ({s["voice"]}): {last}')

    def list_voices(self, lang=None):
        import edge_tts
        vs = asyncio.run(edge_tts.list_voices())
        return [v for v in vs if not lang or v['Locale'].lower().startswith(lang.lower())]


PROVIDERS = {'edge-tts': EdgeTTS}


def provider(voices):
    name = voices.get('provider', 'edge-tts')
    if name not in PROVIDERS: raise C.StudioError(f'unknown voice provider "{name}" (have: {", ".join(PROVIDERS)})')
    return PROVIDERS[name]()


# ---- audio measurement ----------------------------------------------------------------------------------------------
def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True)
    return round(float(r.stdout.strip()), 3)


def silence_spans(path, dur):
    """speaking spans [[a, b], ...] from ffmpeg silencedetect (the fallback when the provider gives no words)."""
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', path, '-af', 'silencedetect=noise=-38dB:d=0.12', '-f', 'null', '-'], capture_output=True, text=True)
    sil, cur = [], None
    for ln in r.stderr.splitlines():
        m = re.search(r'silence_start: ([\d.]+)', ln)
        if m: cur = float(m.group(1))
        m = re.search(r'silence_end: ([\d.]+)', ln)
        if m and cur is not None: sil.append((cur, float(m.group(1)))); cur = None
    if cur is not None: sil.append((cur, dur))
    spans, t = [], 0.0
    for a, b in sil:
        if a - t > 0.05: spans.append([round(t, 3), round(a, 3)])
        t = b
    if dur - t > 0.05: spans.append([round(t, 3), round(dur, 3)])
    return spans


def word_spans(words, join=0.16):
    spans = []
    for w in words:
        if spans and w['t0'] - spans[-1][1] < join: spans[-1][1] = w['t1']
        else: spans.append([w['t0'], w['t1']])
    return [[round(a, 3), round(b, 3)] for a, b in spans]


# ---- synthesis ------------------------------------------------------------------------------------------------------
def synth_cached(prov, text, s, cache_dir):
    key = hashlib.sha1(json.dumps([prov.name, s, text], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    mp3, meta = os.path.join(cache_dir, f'{key}.mp3'), os.path.join(cache_dir, f'{key}.json')
    os.makedirs(cache_dir, exist_ok=True)
    fresh = False
    old = C.load_json(meta) if os.path.exists(mp3) else None
    if not old or old.get('fallback'):           # a fallback (the service refused the settings) is tried again
        words, used = prov.synth(text, s, mp3)
        dur = duration(mp3)
        spans = word_spans(words) if words else silence_spans(mp3, dur)
        fb = None if (used['rate'], used['pitch']) == (s['rate'], s['pitch']) else {'rate': used['rate'], 'pitch': used['pitch']}
        C.save_json(meta, {'words': words, 'duration': dur, 'spans': spans, 'fallback': fb})
        fresh = True
    return mp3, C.load_json(meta), fresh


def fallback_note(s, meta):
    fb = meta.get('fallback')
    return f'{s["voice"]} từ chối rate {s["rate"]} / pitch {s["pitch"]}, tạm dùng {fb["rate"]} / {fb["pitch"]}; build lại để thử lần nữa' if fb else None


def build_lines(ep, lines, voices):
    """synthesise every line, copy it to audio/<id>.mp3, write timing.json; returns the timing data."""
    prov = provider(voices)
    vdir = ep.step_dir('voice')
    cache, adir = os.path.join(vdir, '.cache'), os.path.join(vdir, 'audio')
    os.makedirs(adir, exist_ok=True)
    gap = float(voices.get('gap', 0.35))
    out, t, made, warns = [], 0.0, 0, []
    keep = set()
    for L in lines:
        if L.get('pause'):
            t += L['pause']; continue
        if not L.get('text'):
            t += L.get('action_time', 0); continue
        s = settings_for(voices, L)
        mp3, meta, fresh = synth_cached(prov, L['text'], s, cache)
        made += fresh
        note = fallback_note(s, meta)
        if note: warns.append(f'{L["id"]}: {note}')
        dst = os.path.join(adir, f'{L["id"]}.mp3'); keep.add(os.path.basename(dst))
        if not os.path.exists(dst) or C.file_digest(dst) != C.file_digest(mp3): shutil.copyfile(mp3, dst)
        spans = meta['spans']
        speech = [spans[0][0], spans[-1][1]] if spans else [0, meta['duration']]
        out.append({'id': L['id'], 'scene': L['scene'], 'shot': L['shot'], 'who': L['who'], 'text': L['text'], 'emotion': L.get('emotion'),
                    'sub': L.get('sub', True), 'voice': s, 'file': f'audio/{L["id"]}.mp3', 'duration': meta['duration'],
                    'speech': speech, 'spans': spans, 'words': meta['words'], 'provisional_start': round(t, 3)})
        print(f'  {"new " if fresh else "    "}{L["id"]:<16} {meta["duration"]:5.2f}s  {L["who"]:<10} {L["text"][:60]}')
        t += meta['duration'] + gap
    for f in os.listdir(adir):                       # lines that no longer exist
        if f.endswith('.mp3') and f not in keep: os.remove(os.path.join(adir, f))
    timing = {'provider': prov.name, 'gap': gap, 'provisional_total': round(t, 2), 'lines': out, 'warnings': warns}
    C.save_json(os.path.join(vdir, 'timing.json'), timing)
    print(f'  {len(out)} lines, {made} synthesised now, provisional length {t:.1f} s')
    preview(vdir, out)
    return timing


def preview(vdir, lines):
    """one MP3 of every line at its provisional start: listen to the whole story as a radio play"""
    if not lines: return
    out = os.path.join(vdir, 'preview.mp3')
    cmd = ['ffmpeg', '-y', '-v', 'error']
    for L in lines: cmd += ['-i', os.path.join(vdir, L['file'])]
    parts = [f'[{i}:a]aresample=24000,adelay={int(L["provisional_start"] * 1000)}:all=1[a{i}]' for i, L in enumerate(lines)]
    parts.append(''.join(f'[a{i}]' for i in range(len(lines))) + f'amix=inputs={len(lines)}:normalize=0:duration=longest[out]')
    cmd += ['-filter_complex', ';'.join(parts), '-map', '[out]', '-b:a', '96k', out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0: print(f'  warning: preview.mp3 failed: {r.stderr[-400:]}')


def build_auditions(ep, lines, voices, roles):
    """auditions/<role>_<n>.mp3 for every candidate voice of every role (voices.yaml audition.candidates)."""
    prov = provider(voices)
    vdir = ep.step_dir('voice')
    cache, adir = os.path.join(vdir, '.cache'), os.path.join(vdir, 'auditions')
    if os.path.isdir(adir): shutil.rmtree(adir)
    os.makedirs(adir)
    aud = voices.get('audition') or {}
    cands, texts = aud.get('candidates') or {}, aud.get('text') or {}
    result = {}
    for role in roles:
        lst = cands.get(role)
        if not lst: continue
        text = texts.get(role) or next((L['text'] for L in lines if L.get('who') == role and L.get('text')), None)
        if not text: continue
        result[role] = []
        for i, cand in enumerate(lst, 1):
            s = dict(DEFAULT_VOICE); s.update(voices.get('default') or {}); s.update(cand)
            if not s.get('voice'): raise C.StudioError(f'audition {role} #{i}: no voice')
            mp3, meta, _ = synth_cached(prov, text, s, cache)
            dst = os.path.join(adir, f'{role}_{i}.mp3'); shutil.copyfile(mp3, dst)
            note = fallback_note(s, meta)
            result[role].append({'n': i, 'file': f'auditions/{role}_{i}.mp3', 'settings': s, 'text': text, 'duration': meta['duration'], 'note': note})
            print(f'  {role}_{i}: {s["voice"]} rate {s["rate"]} pitch {s["pitch"]}' + (f'  ({note})' if note else ''))
    C.save_json(os.path.join(adir, 'auditions.json'), result)
    return result
