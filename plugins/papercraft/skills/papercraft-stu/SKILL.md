---
name: papercraft-stu
description: Staged production pipeline for papercraft animated films (storybook / paper theater) in this project. Use for any work on an episode or the shared library — brief, script, characters (character YAML), voices (TTS, timing), blocking / storyboard, sets (set YAML), animatic, render, post / delivery — and whenever the user mentions an episode, a step, a review, an approval, ./studio, or episodes/ or library/. Each step writes small data files (YAML), a tool builds them, the user approves, and the final video is rendered only after every earlier step is approved. Self-contained: the paper engine is vendored inside the skill, no other skill is needed.
---

# papercraft-stu: the animation studio

A film is made in nine steps. Each step writes DATA (YAML); `./studio` turns it into pictures, sound and video; the
user approves; the next step reuses it. The paper engine is vendored in `vendor/papercraft/` (papercraft 0.7.0,
MIT), so the skill needs nothing outside its folder. Visual and acting rules: `references/craft.md`.

## Rules

1. **Data, not code.** Characters, sets, blocking, acting, music are YAML. Write JS only for a genuinely new
   mechanism, as a small reusable function in `library/custom/`. Never reimplement what `./studio` does.
2. **Read little.** `./studio status` says where an episode is and what changed. Load only the current step's
   reference (`references/steps/<nn>-<step>.md`) and what it points to. Later steps read the contracts
   (`03_cast/contracts/*.json`, `04_voice/timing.json`, `05_block/sets/*.set.yaml`), not the sources or the engine.
3. **Scaffold, build, show.** `./studio scaffold` drafts a step from what is approved; edit it. `./studio build`
   makes the review page: show it (one contact sheet per build; single video frames only where it matters), keep the
   user's notes with `./studio note`, iterate.
4. **The user approves.** Run `./studio approve` only on the user's word. A problem seen later is fixed in the step
   that owns it; `./studio status` then lists what went stale downstream.
5. **No invented content.** The tools hold no story values: a missing colour, voice, light or design choice is an
   error, never a default. Every look comes from THIS story's brief and the user's choices.
6. **The look is the user's, and it is written down.** Before designing, read the brief's `design` and the
   character's / set's `design`. If nothing says how it should look, ask or run a design round (3-4 different
   drafts on one `./studio board`, the user picks, then refine one feature per round). Write every decision into
   `design` (keep, avoid, decided) the same turn. What the user approves must be rebuildable from the YAML alone.

## Steps

| # | Step | You write | `./studio build` makes | Reference |
|---|---|---|---|---|
| 1 | brief | `01_brief/brief.yaml` | review page | `steps/01-brief.md` |
| 2 | script | `02_script/script.yaml` | text storyboard, length estimate | `steps/02-script.md` |
| 3 | cast | `03_cast/cast.yaml` + `library/characters/<id>.yaml` | character sheets, GIFs, contracts | `steps/03-cast.md`, `character-yaml.md` |
| 4 | voice | `04_voice/voices.yaml` | auditions, `audio/*.mp3`, `timing.json` | `steps/04-voice.md` |
| 5 | block | `05_block/sets/<set>.set.yaml`, `blocking.yaml` (scaffold) | greybox storyboard, shot table | `steps/05-block.md` |
| 6 | sets | `library/sets/<id>.yaml` (scaffold) | storyboard with the real sets | `steps/06-sets.md`, `set-yaml.md` |
| 7 | animatic | `score.yaml`, `acting.yaml` (scaffold) | 480p / 12 fps film with voice + music | `steps/07-animatic.md` |
| 8 | render | — | full-size film per format | `steps/08-render.md` |
| 9 | post | `09_post/deliver.yaml` (scaffold) | mixed voice, captions, `.srt`, loudness | `steps/09-post.md` |

A step builds only when its inputs are approved (script ← brief; cast ← script; voice ← script, cast; block ←
script, cast, voice; sets ← block; animatic ← all before; render ← animatic; post ← render).

## Commands (from the project root)

```
./studio new <ep> --title "…" --format 16:9 [--format 9:16]   ask the user for the formats first (first = primary)
./studio status [<ep>]            states, what changed since approval, the next action
./studio scaffold <ep> <step>     starting files for block, sets, animatic, post (never overwrites)
./studio check <ep> [<step>]      validate only
./studio build <ep> <step>        outputs + episodes/<ep>/review/<step>.html   (voice: --audition; cast: --no-render)
./studio approve <ep> <step>      only on the user's word
./studio note <ep> <step> "…"     keep a review note (episodes/<ep>/notes.md)
./studio reopen <ep> <step>
./studio char <file.yaml>         compile + render ONE character (library work, no episode needed)
./studio board <id|yaml>... --poses neutral,talk [--crop x,y,w,h]   characters side by side (one PNG)
./studio catalog                  styles, kits, recipes, generators (written from the code)
./studio voices --lang <code>     the TTS voices of a language
./studio doctor                   check the environment (run first on a new machine)
./studio vendor-update --from <papercraft skill dir>
```

## Layout

```
studio                          CLI wrapper (→ .venv python → scripts/studio.py)
<this skill's folder>           scripts/ (CLI, compilers, mix), engine/ (JS builders), schemas/, presets/
                                (styles, lights), templates/episode/, references/, vendor/ (papercraft, three.js)
.studio-skill                   link to the skill folder when it lives outside the project (made by the CLI)
library/characters/<id>.yaml    reusable characters; drafts/ (design rounds); parts/ (ready-made parts)
library/sets/<id>.yaml          reusable sets;  library/voices.yaml: approved voices;  library/custom/: JS hooks
episodes/<ep>/                  01_brief … 09_post, review/, notes.md, project.json (state: do not edit)
```

Generated, never edit by hand: `project.json`, `03_cast/{build,sheet,contracts}`, `04_voice/{audio,auditions,.cache,
timing.json,preview.mp3}`, `*/build/`, `*/board/`, `07_animatic/animatic.mp4`, `08_render/*.mp4`, `09_post/out/`,
`review/`, `library/.build/`.

The project root is `$STUDIO_ROOT` (set by `./studio`) or the nearest folder up with `episodes/`, `library/` or a
`studio` wrapper.

Setup (once per project, and again after a plugin update): if the project has no `./studio`, or `./studio` says the
skill was not found, run `bash <this skill's base directory>/scripts/init.sh` from the project root. It creates
`episodes/`, `library/`, the `./studio` wrapper, `.venv` (uv, Python 3.12, Chromium for Playwright) and runs
`./studio doctor`. Needs `uv` and `ffmpeg` on PATH.
