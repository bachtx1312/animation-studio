"""Mix the approved voice lines into a rendered video at their film times, duck the score and paper under the voice,
bring the mix to a loudness target, burn storybook subtitles and write an .srt. The mixing recipe is the
papercraft skill's storybook post-production, fed with the voice step's own audio (nothing is synthesised again)."""
import json, os, shutil, subprocess, tempfile

import studio_core as C


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0: raise C.StudioError(f'ffmpeg failed: {" ".join(cmd[:8])} …\n{r.stderr[-2500:]}')
    return r.stdout


def probe(path):
    out = json.loads(sh(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height,nb_frames', '-of', 'json', path]))
    v = next((s for s in out['streams'] if s['codec_type'] == 'video'), {})
    return {'duration': float(out['format']['duration']), 'w': v.get('width'), 'h': v.get('height'), 'audio': any(s['codec_type'] == 'audio' for s in out['streams'])}


def sub_times(lines):
    """caption spans: from the speech start to its end + 0.35 s, never into the next caption"""
    subs = [L for L in lines if L.get('sub', True)]
    out = []
    for i, L in enumerate(subs):
        a, b = L['speech'][0], L['speech'][1] + 0.35
        if i + 1 < len(subs): b = min(b, subs[i + 1]['speech'][0] - 0.05)
        out.append((a, max(a + 0.6, b), L['text']))
    return out


def ass_time(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'


def srt_time(t):
    t = max(0, t); ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def write_srt(lines, path):
    with open(path, 'w', encoding='utf-8') as f:
        for i, (a, b, text) in enumerate(sub_times(lines), 1):
            f.write(f'{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n\n')
    return path


def mix(video, lines, out, *, subs=True, font='Noto Sans', size=54, lufs=-16.0, duck=0.25, crf=18, bed=14.0):
    """bed: dB the music + paper bed sits under the voice's loudness (the narration leads); duck: extra dip while
    a line is spoken"""
    info = probe(video)
    W, Hh, dur = info['w'], info['h'], info['duration']
    tmp = tempfile.mkdtemp(prefix='studio_post_')
    try:
        vf = []
        if subs:
            k = min(W, Hh) / 1080
            ass = os.path.join(tmp, 'subs.ass')
            with open(ass, 'w', encoding='utf-8') as f:
                f.write(f'[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {Hh}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n')
                f.write('[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n')
                margin_v = round((36 if W >= Hh else 300) * k)   # a vertical frame keeps captions above the platform UI
                f.write(f'Style: Story,{font},{round(size * k)},&H00E8F6FB,&H00E8F6FB,&H00101A2A,&H8C000000,0,0,0,0,100,100,0.5,0,1,{2.6 * k:.1f},{1.2 * k:.1f},2,{round(90 * k)},{round(90 * k)},{margin_v},1\n\n')
                f.write('[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')
                for a, b, text in sub_times(lines):
                    text = text.replace('\\', '\\\\').replace('{', '(').replace('}', ')')
                    f.write(f'Dialogue: 0,{ass_time(a)},{ass_time(b)},Story,,0,0,0,,{{\\fad(180,220)}}{text}\n')
            vf = ['-vf', f"subtitles='{ass}'"]
        voiced = [L for L in lines if L.get('file') and os.path.exists(os.path.join(C.ROOT, L['file']))]
        cmd = ['ffmpeg', '-y', '-v', 'error', '-i', video]
        if voiced:
            for L in voiced: cmd += ['-i', os.path.join(C.ROOT, L['file'])]
            parts = [f'[{j + 1}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(round(L["start"] * 1000))}:all=1[v{j}]' for j, L in enumerate(voiced)]
            parts.append(''.join(f'[v{j}]' for j in range(len(voiced))) + f'amix=inputs={len(voiced)}:normalize=0:duration=longest,apad=whole_dur={dur:.3f},asplit=2[vo][sc]')
            if info['audio']:
                ratio = max(1.5, min(20, 1 / max(0.05, duck)))
                v_lu = [x for x in (loudness(os.path.join(C.ROOT, L['file'])) for L in voiced) if x is not None]
                b_lu = loudness(video)
                gain = 0.0
                if v_lu and b_lu is not None:
                    v = 10 * __import__('math').log10(sum(10 ** (x / 10) for x in v_lu) / len(v_lu))
                    gain = round((v - bed) - b_lu, 2)
                parts.append(f'[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain}dB[bg];[bg][sc]sidechaincompress=threshold=0.015:ratio={ratio:.1f}:attack=25:release=450:makeup=1[bgd]')
                parts.append(f'[bgd][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I={lufs}:TP=-1.5:LRA=11[aout]')
            else:
                parts.append(f'[sc]anullsink;[vo]loudnorm=I={lufs}:TP=-1.5:LRA=11[aout]')
            cmd += ['-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[aout]']
        else:
            cmd += ['-map', '0:v'] + (['-map', '0:a'] if info['audio'] else [])
        cmd += vf + ['-c:v', 'libx264', '-profile:v', 'high', '-preset', 'medium', '-crf', str(crf), '-pix_fmt', 'yuv420p',
                     '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                     '-t', f'{dur:.3f}', '-movflags', '+faststart', out]
        sh(cmd)
        got = loudness(out)                       # a one-pass loudnorm held back by peaks: trim the gain once more
        if got is not None and abs(got - lufs) > 0.5:
            fixed = os.path.join(tmp, 'fixed.mp4')
            sh(['ffmpeg', '-y', '-v', 'error', '-i', out, '-c:v', 'copy', '-af', f'volume={lufs - got:.2f}dB,alimiter=limit=0.84:level=false',
                '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', fixed])
            shutil.move(fixed, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    o = probe(out)
    return {'path': out, 'duration': o['duration'], 'size': f'{o["w"]}x{o["h"]}', 'audio': o['audio'], 'voiced': len(voiced)}


def loudness(path):
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', path, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True)
    import re
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else None
