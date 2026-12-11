# animation-studio

A marketplace of skills that let an AI agent make animated videos. One plugin per animation style.

| Plugin | Style |
|---|---|
| `papercraft` | Papercraft / paper theater: printed cardstock puppets and pop-up sets, narrator, subtitles. 9 steps from brief to final video, each approved by you. |

## Requirements

`uv`, `ffmpeg`. Each project gets its own `.venv` and Chromium (Playwright) on first use.

## Install

**Claude Code** (two separate prompts):

```
/plugin marketplace add <github-user>/animation-studio
```
```
/plugin install papercraft@animation-studio
```

**Gemini CLI**: `gemini extensions install https://github.com/<github-user>/animation-studio`

**Other agents** (Codex, Cursor, …): they read [`AGENTS.md`](AGENTS.md); clone the repo and point the agent at it, or
copy `plugins/<style>/skills/<skill>` into the agent's skills folder.

## First use in a project

Open the agent in an empty folder and ask for a film ("làm phim Cô bé quàng khăn đỏ kiểu giấy"). The skill runs
`scripts/init.sh` once, which creates `episodes/`, `library/`, `./studio` and `.venv`. Your films and characters stay
in your project; updating the plugin never touches them (run `init.sh` again after an update; the skill says when).

## Adding a style

Add `plugins/<style>/` with `.claude-plugin/plugin.json` and `skills/<skill>/SKILL.md`, list it in
`.claude-plugin/marketplace.json` and in `AGENTS.md`.

## Licenses

Vendored code keeps its own license: papercraft engine (MIT, see
`plugins/papercraft/skills/papercraft-stu/vendor/papercraft/NOTICE.md`), three.js (MIT, header of each file).
