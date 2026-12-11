# Step 1 · brief

Goal: one page that fixes the direction: story in a sentence, audience, length, language, formats, mood, setting,
palette, references, must-haves and must-nots. Schema: `schemas/brief.schema.json`.

1. New episode: ask the user for the formats (16:9, 9:16, 1:1, 4:5; several allowed, first = primary), then
   `./studio new <ep> --title "…" --format …`. Episode ids: lowercase, e.g. `ep01-<short-slug>`.
2. Fill `episodes/<ep>/01_brief/brief.yaml` from the user's request. Replace every `TODO` (the check refuses them).
   Ask only about what changes the film (length, audience, tone, language); propose the rest. `time_of_day` seeds each set's light
   preset (presets/lights.yaml); a set may still choose its own.
3. Palette: 4-8 roles (`ground_light`, `lead`, `accent`, `shadow`…) derived from the story's place, season and time
   (`references/craft.md` section 2).
4. References the user gives: list each with `kind` (paper = shows the paper craft itself; concept = shows the subject) and
   what it gives (`takes`). Look at each once.
5. Design direction (`design`): what the user says about how characters and places should look (a style from
   presets/styles.yaml, a sentence for the characters, one for the sets, references, keep / avoid). Ask if they have
   one; if not, leave it out and decide it in the cast step with drafts.
6. `./studio build <ep> brief` → show `review/brief.html`; iterate on notes; approve on the user's word.

Keep it short: the brief is read by every later step.
