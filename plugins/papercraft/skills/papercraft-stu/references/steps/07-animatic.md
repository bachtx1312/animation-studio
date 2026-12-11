# Step 7 · animatic

Goal: the whole film moving, with the voice and temp music, small and fast (480p, 12 fps): the last approval before
the full render. Needs block and sets approved.

Everything below is AUTOMATIC from the approved data (no AI work):
- time from the voice (`04_voice/timing.json`): lines at their real length, `gap` between them, pauses, actions;
- cuts at shot starts; camera presets and moves from blocking;
- mouths open and close on the real speaking spans; blinks (not while a pose holds the lids); breathing;
- listeners look toward whoever speaks; poses from the script and blocking; script actions (verbs).

1. `./studio scaffold <ep> animatic` writes `07_animatic/score.yaml` (mood matched from the brief's mood words in
   English or Vietnamese, else `calm` with a note; key derived from the episode id) and an empty `acting.yaml`.
2. `score.yaml` (schema `schemas/score.schema.json`): `mood: calm | warm | playful | sad | tense`, `key`, `bpm`,
   `gain`, `seed`; `bells: [{ beat: <beat id>, note: 77 }]` for an accent; `off: true` for silence; `bars` to write the
   music by hand (`vendor/papercraft/lib/paper-music.js` format).
3. `acting.yaml`: ONLY exceptions, keyed by beat id, times from the beat's start (schema `schemas/acting.schema.json`):
   ```yaml
   <beat id>:
     - { who: <role_b>, do: nod, delay: 1.5 }            # any verb of step 5, or a pose name
     - { who: <role_b>, do: "look_at:<role_a>", delay: 0.4 }
   <beat id>:
     - { who: <role_a>, pose: <pose>, delay: 1.0, blend: 0.15 }
     - { who: <role_a>, rot: { <part>: [[0, 0], [0.3, 15], [1.0, 0]] } }   # raw tracks (deg / [dx, dy])
     - { who: <role_a>, hop: [0.8, 0.35] }                                 # [height, seconds]
   ```
   Acting rules (`references/craft.md` section 5): one action at a time per character, hold poses ≥ 0.4 s,
   listeners react 0.2-0.4 s after the cause and smaller than the lead.
4. `./studio build <ep> animatic` → `07_animatic/animatic.mp4` (voice mixed, subtitles on) and `review/animatic.html`.
   Check a few frames, not the whole video: `ffmpeg -ss <t> -i animatic.mp4 -frames:v 1 x.png` at the moments the
   user mentions.
