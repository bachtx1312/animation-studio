"""Review pages: one static HTML page per step in episodes/<ep>/review/, plus an index. Open them straight from disk."""
import html, json, os

import studio_core as C

CSS = '''
body { font: 16px/1.5 "Noto Sans", system-ui, sans-serif; background: #f4efe4; color: #3a2a1a; margin: 0; }
main { max-width: 1180px; margin: 0 auto; padding: 24px 28px 80px; }
h1 { font-size: 28px; margin: 0 0 4px; } h2 { font-size: 21px; margin: 30px 0 10px; border-bottom: 2px solid #d9cdb8; padding-bottom: 4px; }
h3 { font-size: 17px; margin: 18px 0 6px; }
a { color: #8a4a1a; } .muted { color: #8a7a64; } .small { font-size: 13px; }
nav { background: #3a2a1a; color: #f4efe4; padding: 10px 28px; font-size: 14px; } nav a { color: #f4c64a; margin-right: 14px; text-decoration: none; }
table { border-collapse: collapse; width: 100%; background: #fbf8f1; } td, th { border: 1px solid #e0d5c0; padding: 6px 9px; text-align: left; vertical-align: top; }
th { background: #ede4d2; font-weight: 600; } code, .id { font-family: ui-monospace, monospace; font-size: 13px; color: #6a4a2a; }
.badge { display: inline-block; padding: 1px 9px; border-radius: 10px; font-size: 13px; font-weight: 600; }
.todo { background: #e6ddcc; } .draft { background: #f3e0a8; } .review { background: #f4c64a; } .approved { background: #a9c98a; } .stale { background: #f2a7a4; } .blocked { background: #d6cfc2; color: #8a7a64; } .planned { background: #ece6da; color: #a09480; }
.card { background: #fbf8f1; border: 1px solid #e0d5c0; border-radius: 8px; padding: 12px 16px; margin: 10px 0; }
.who { font-weight: 600; } .line { font-size: 17px; } .action { color: #6a7a4a; font-style: italic; } .warn { color: #a8402a; }
img.sheet { max-width: 100%; border: 1px solid #d9cdb8; border-radius: 6px; } .gifs img { width: 220px; margin: 4px; border: 1px solid #d9cdb8; border-radius: 6px; }
audio { height: 32px; vertical-align: middle; } pre { background: #fbf8f1; border: 1px solid #e0d5c0; padding: 12px; overflow: auto; font-size: 13px; }
.swatch { display: inline-block; width: 18px; height: 18px; border-radius: 4px; vertical-align: middle; border: 1px solid #0002; margin-right: 6px; }
'''


def font(size, bold=False):
    from PIL import ImageFont
    names = (['NotoSans-Bold.ttf', 'DejaVuSans-Bold.ttf'] if bold else []) + ['NotoSans-Regular.ttf', 'DejaVuSans.ttf']
    for d in ('/usr/share/fonts/noto', '/usr/share/fonts/truetype/noto', '/usr/share/fonts/TTF', '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/dejavu'):
        for n in names:
            if os.path.exists(os.path.join(d, n)): return ImageFont.truetype(os.path.join(d, n), size)
    return ImageFont.load_default()


def esc(s):
    return html.escape(str(s if s is not None else ''))


def page(ep, step, title, body):
    rdir = ep.path('review')
    os.makedirs(rdir, exist_ok=True)
    links = ' '.join(f'<a href="{s}.html">{C.STEP[s]["title"]}</a>' for s in C.ORDER if os.path.exists(os.path.join(rdir, f'{s}.html')) or s == step)
    doc = f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>{esc(title)} · {esc(ep.id)}</title><style>{CSS}</style></head>
<body><nav><a href="index.html">◂ {esc(ep.id)}</a> {links}</nav><main>{body}
<p class="muted small" style="margin-top:40px">Duyệt: <code>./studio approve {esc(ep.id)} {esc(step)}</code> · Ghi chú: <code>./studio note {esc(ep.id)} {esc(step)} "…"</code></p></main></body></html>'''
    path = os.path.join(rdir, f'{step}.html')
    with open(path, 'w', encoding='utf-8') as f: f.write(doc)
    return path


def index(ep, statuses):
    rows = ''
    for s in C.ORDER:
        st = statuses[s]
        name = st['status'] if C.STEP[s]['implemented'] else 'planned'
        link = f'<a href="{s}.html">{esc(C.STEP[s]["title"])}</a>' if os.path.exists(ep.path('review', f'{s}.html')) else esc(C.STEP[s]['title'])
        extra = ''
        if st['changed']: extra += 'đổi: ' + ', '.join(f'<code>{esc(c)}</code>' for c in st['changed'][:12])
        if st['blocked_by']: extra += ' chờ: ' + ', '.join(st['blocked_by'])
        rows += f'<tr><td>{C.ORDER.index(s) + 1}</td><td>{link}</td><td><span class="badge {name}">{name}</span></td><td class="small">{extra}</td></tr>'
    notes = ''
    np = ep.path('notes.md')
    if os.path.exists(np):
        with open(np, encoding='utf-8') as f: notes = f.read().strip()
    body = f'<h1>{esc(ep.id)}</h1><table><tr><th>#</th><th>Bước</th><th>Trạng thái</th><th></th></tr>{rows}</table>'
    if notes: body += f'<h2>Ghi chú</h2><pre>{esc(notes)}</pre>'
    path = os.path.join(ep.path('review'), 'index.html')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>{esc(ep.id)}</title><style>{CSS}</style></head><body><main>{body}</main></body></html>')
    return path


def brief(ep, b, warnings):
    pal = ''.join(f'<div><span class="swatch" style="background:{esc(v)}"></span><code>{esc(k)}</code> {esc(v)}</div>' for k, v in (b.get('palette') or {}).items())
    fm = ', '.join(f'{f["aspect"]}' + (f' {f["size"]}' if f.get('size') else '') + (' (chính)' if f.get('primary') else '') for f in b['formats'])
    rows = ''.join(f'<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in [
        ('Logline', b['logline']), ('Ngôn ngữ', b['language']), ('Khán giả', b.get('audience')), ('Độ dài', f'{b["duration_target"]} s'),
        ('Định dạng', fm), ('fps', b.get('fps', 30)), ('Chế độ', b.get('mode', 'storybook')), ('Không khí', b.get('mood')), ('Bối cảnh', b.get('setting')),
        ('Phải có', '; '.join(b.get('must_have') or [])), ('Không được', '; '.join(b.get('must_not') or []))])
    def ref_item(r):
        p = r['path']
        full = next((q for q in (ep.path(p), os.path.join(C.ROOT, p), p) if os.path.exists(q)), None)
        img = ''
        if full and p.lower().rsplit('.', 1)[-1] in ('jpg', 'jpeg', 'png', 'webp', 'gif'):
            img = f'<br><img src="{esc(os.path.relpath(full, ep.path("review")))}" style="max-width:360px;max-height:240px;border:1px solid #d9cdb8;border-radius:6px;margin-top:6px">'
        return f'<li><code>{esc(p)}</code> ({esc(r.get("kind", "?"))}): {esc(r.get("takes", ""))}{img}</li>'
    refs = ''.join(ref_item(r) for r in b.get('references') or [])
    body = f'<h1>{esc(b["title"])}</h1><p class="muted">Brief</p><table>{rows}</table>'
    if pal: body += f'<h2>Bảng màu</h2>{pal}'
    if refs: body += f'<h2>Tham khảo</h2><ul>{refs}</ul>'
    if b.get('notes'): body += f'<h2>Ghi chú</h2><p>{esc(b["notes"])}</p>'
    body += warn_block(warnings)
    return page(ep, 'brief', 'Brief', body)


def warn_block(warnings):
    if not warnings: return ''
    return '<h2>Cảnh báo</h2><ul>' + ''.join(f'<li class="warn">{esc(w)}</li>' for w in warnings) + '</ul>'


def script(ep, sc, est, warnings):
    body = f'<h1>{esc(sc.get("title") or ep.id)}</h1><p class="muted">Kịch bản · storyboard chữ · ước lượng {est["total"]:.0f} s (mục tiêu {est["target"]} s), {est["lines"]} câu, {est["shots"]} shot</p>'
    for scene in sc['scenes']:
        body += f'<h2>{esc(scene["id"])}' + (f' · bối cảnh <code>{esc(scene["set"])}</code>' if scene.get('set') else '') + '</h2>'
        if scene.get('summary'): body += f'<p>{esc(scene["summary"])}</p>'
        for shot in scene['shots']:
            body += f'<div class="card"><h3><span class="id">{esc(shot["id"])}</span> <span class="muted small">~{est["per_shot"][shot["id"]]:.1f} s</span></h3>'
            if shot.get('desc'): body += f'<p class="muted">🎥 {esc(shot["desc"])}</p>'
            for b in shot['beats']:
                if b.get('pause') is not None and not b.get('line') and not b.get('action'):
                    body += f'<div class="action">… lặng {b["pause"]} s</div>'; continue
                parts = []
                if b.get('action') or b.get('pose'): parts.append(f'<span class="action">[{esc(b.get("who", ""))} {esc(b.get("action") or "")} {esc(b.get("pose") or "")}]</span>')
                if b.get('line'):
                    emo = f' <span class="muted small">({esc(b["emotion"])})</span>' if b.get('emotion') else ''
                    parts.append(f'<span class="who">{esc(b.get("who"))}</span>{emo}: <span class="line">{esc(b["line"])}</span>')
                body += f'<div><span class="id">{esc(b["id"])}</span> ' + ' '.join(parts) + '</div>'
            body += '</div>'
    body += warn_block(warnings)
    return page(ep, 'script', 'Kịch bản', body)


def cast(ep, contracts, sheet_rel, gifs, warnings):
    body = f'<h1>Nhân vật</h1><p class="muted">{len(contracts)} nhân vật</p>'
    if sheet_rel: body += f'<img class="sheet" src="{esc(sheet_rel)}">'
    if gifs: body += '<h2>Chuyển động</h2><div class="gifs">' + ''.join(f'<figure style="display:inline-block;margin:0"><img src="{esc(g)}"><figcaption class="small muted">{esc(os.path.basename(g))}</figcaption></figure>' for g in gifs) + '</div>'
    body += '<h2>Quy ước (contract)</h2><table><tr><th>id</th><th>Tên</th><th>Cao × rộng</th><th>Tư thế</th><th>Chuyển động</th><th>Nguồn</th></tr>'
    for c in contracts:
        body += f'<tr><td class="id">{esc(c["id"])}</td><td>{esc(c["name"])}</td><td>{c["height"]} × {c["width"]}</td><td class="small">{esc(", ".join(c["poses"]))}</td><td class="small">{esc(", ".join(c["motions"]))}</td><td class="small"><code>{esc(c["source"])}</code></td></tr>'
    body += '</table>'
    body += warn_block(warnings)
    return page(ep, 'cast', 'Nhân vật', body)


def voice(ep, timing, auditions, warnings, target=None):
    body = '<h1>Giọng nói</h1>'
    if auditions:
        body += '<h2>Nghe thử (casting)</h2><p class="muted small">Chọn một ứng viên cho mỗi vai rồi ghi vào <code>roles</code> trong voices.yaml.</p>'
        for role, lst in auditions.items():
            body += f'<div class="card"><h3>{esc(role)}</h3>'
            for a in lst:
                s = a['settings']
                note = f' <span class="warn small">{esc(a["note"])}</span>' if a.get('note') else ''
                body += f'<div>#{a["n"]} <audio controls preload="none" src="../04_voice/{esc(a["file"])}"></audio> <code>{esc(s["voice"])} rate {esc(s["rate"])} pitch {esc(s["pitch"])}</code>{note}</div>'
            body += f'<p class="small muted">“{esc(lst[0]["text"])}”</p></div>'
    if timing:
        tot = timing['provisional_total']
        body += f'<h2>Toàn bộ thoại</h2><p>Nghe liền mạch: <audio controls preload="none" src="../04_voice/preview.mp3"></audio> <span class="muted">~{tot:.1f} s' + (f' (mục tiêu {target} s)' if target else '') + '</span></p>'
        body += '<table><tr><th>id</th><th>Vai</th><th>Câu</th><th>Nghe</th><th>Dài</th><th>Giọng</th></tr>'
        for L in timing['lines']:
            s = L['voice']
            emo = f'<br><span class="muted small">{esc(L["emotion"])}</span>' if L.get('emotion') else ''
            body += f'<tr><td class="id">{esc(L["id"])}</td><td class="who">{esc(L["who"])}{emo}</td><td>{esc(L["text"])}</td><td><audio controls preload="none" src="../04_voice/{esc(L["file"])}"></audio></td><td>{L["duration"]:.2f}s</td><td class="small"><code>{esc(s["voice"].replace("Neural", ""))}<br>{esc(s["rate"])} {esc(s["pitch"])}</code></td></tr>'
        body += '</table>'
    body += warn_block(warnings)
    return page(ep, 'voice', 'Giọng nói', body)


def shot_table(film):
    acts = {a['key']: a for a in film['actors']}
    body = '<table><tr><th>Shot</th><th>Thời gian</th><th>Camera</th><th>Trên sân khấu</th><th>Thoại</th></tr>'
    for s in film['shots']:
        on_stage = sorted({a['role'] for a in film['actors'] if a['scene'] == s['scene'] and any(v and t <= s['t0'] + 0.01 for t, v in a['on'])})
        lines = ''.join(f'<div><span class="who">{esc(L["who"])}</span>: {esc(L["text"])}</div>' for L in film['lines'] if s['t0'] - 1e-6 <= L['start'] < s['t1'])
        on = ', '.join(acts[k]['role'] for k in s['on'] if k in acts)
        body += (f'<tr><td class="id">{esc(s["id"])}<br><span class="small muted">{esc(s["set"])}</span></td><td class="small">{s["t0"]:.1f}–{s["t1"]:.1f}s<br>({s["t1"] - s["t0"]:.1f}s)</td>'
                 f'<td class="small">{esc(s["preset"])} · {esc(s["move"])}<br>nhắm: {esc(on)}</td><td class="small">{esc(", ".join(on_stage))}</td><td>{lines or "<span class=muted>—</span>"}</td></tr>')
    return body + '</table>'


def film_board(ep, step, title, film, sheet, still_dir, warnings):
    rel = lambda p: os.path.relpath(p, ep.path('review'))
    body = f'<h1>{esc(title)}</h1><p class="muted">{len(film["shots"])} shot · {film["duration"]:.1f} s · {esc(film["format"]["aspect"])}</p>'
    if sheet: body += f'<img class="sheet" src="{esc(rel(sheet))}">'
    body += '<h2>Các shot</h2>' + shot_table(film)
    body += warn_block(warnings)
    return page(ep, step, title, body)


def film_video(ep, step, title, film, videos, warnings, stills=None):
    body = f'<h1>{esc(title)}</h1><p class="muted">{film["duration"]:.1f} s · {len(film["shots"])} shot</p>'
    for label, src in videos:
        body += f'<h3>{esc(label)}</h3><video controls preload="metadata" style="max-width:100%;max-height:70vh;border-radius:6px" src="{esc(src)}"></video>'
    body += '<h2>Các shot</h2>' + shot_table(film)
    body += warn_block(warnings)
    return page(ep, step, title, body)
