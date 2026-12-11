# Step 3 · cast

Goal: every role in the script exists as an approved paper character. Characters live in the LIBRARY and are reused
across episodes; the episode only lists who appears.

1. `episodes/<ep>/03_cast/cast.yaml`: `cast: [hero, friend]` (→ `library/characters/<id>.yaml`), or
   `{ id, from: path, role }` when the file lives elsewhere or the script's role id differs.
2. For each character that does not exist yet: read the brief's `design` (and the character's, if it has one),
   decide its KIND (`references/craft.md` section 3), then write `library/characters/<id>.yaml` with
   `references/character-yaml.md`: a `style`, then parts, kits or `base: figure`. Give every prop the script needs a
   part and every action a pose.
3. When the look is not yet clear or the user gives a reference image, run a DESIGN ROUND: 3-4 clearly different
   drafts in `library/characters/drafts/<id>_a.yaml` … (different proportions, cuts, shapes; take a reference's
   ideas, never pixel-copy it), `./studio board <id>_a <id>_b … --poses neutral,<an action>`, the user picks. Refine
   the pick one feature at a time with a before / after board (`--crop x,y,w,h` zooms the face). Move the chosen
   draft to `library/characters/<id>.yaml` when the user says so (back up an existing file first).
   Pick the build from the KIND: `base: figure` for people, `base: beast` for big two-legged creatures, free parts
   for everything else. When no recipe gives the build the user asks for and overriding parts starts to fight the
   recipe, add a recipe instead: `scripts/studio_<name>.py` (params only, colours as roles the character names, no
   story values), registered in `scripts/studio_recipes.py` and in `schemas/character.schema.json` (`base` enum),
   documented in `references/character-yaml.md`; `./studio catalog` then lists it.
4. Iterate on ONE character with `./studio char library/characters/<id>.yaml` (≈10-20 s): it compiles, names errors
   by part / pose, renders `library/.build/<id>/sheet/character_sheet.png`. Look once, fix, repeat; check against
   the sheet checks (`references/craft.md` section 3).
5. `./studio build <ep> cast` renders the whole cast + line-up and writes `03_cast/contracts/<id>.json` (height,
   poses, motions, face parts: what later steps read). Show `review/cast.html` and the GIFs; take notes per cell
   ("<name> · <cell>: <note>"); edit; rebuild; approve on the user's word.

The cast check fails if a script role has no character, and warns about: a missing `design` / `style`, script
actions without a pose, props without a part, locks that read as tentacles, hidden parts too close to the ground's
colour, a style that differs from the brief's.
