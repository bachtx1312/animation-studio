# Step 5 · block (storyboard in greybox)

Goal: framing, positions and shot sizes approved BEFORE any set art. Plain cards at the set contract's sizes, the
real puppets at their marks, one still per shot timed from the real voice. Needs script, cast and voice approved.

1. `./studio scaffold <ep> block` writes, from the approved script and cast:
   - `05_block/sets/<set>.set.yaml` per set the script names, sized from the REAL characters that use it: one mark
     per role spaced by their widths (`center`; `left`/`right`; `left`/`center`/`right`; `pos1…posN`), `back_left` /
     `back_right` for 2+, `off_left` / `off_right` outside the stage for entrances and exits (`walk_to`), `width`,
     `height` (tall enough for the brief's NARROWEST format to hold everyone in a wide shot: a 9:16 film gets a tall
     back drop), `back` (z of the back drop, −6), `front` (z of the nearest front strip, 6). Schema
     `schemas/set_contract.schema.json`. Characters with `mount: hang | rod | free` get marks in the air
     (`sky_left` / `sky_center` / `sky_right`… `[x, z, y]`, plus `sky_off_left` / `sky_off_right`) and are placed
     there; the back drop is made tall enough to hold them. Rename / move / add marks to suit the scene.
   - `05_block/blocking.yaml`: every shot with a guessed camera, the first shot of each scene places its roles.
2. Edit `blocking.yaml` (schema `schemas/blocking.schema.json`):
   ```yaml
   defaults: { camera: { preset: medium, move: push_in } }
   shots:
     s01_sh01:
       camera: { preset: wide, move: push_in }           # wide | medium | close | two_shot
       cast: { hero: { at: center, pose: proud }, friend: { at: left, face: right } }
     s01_sh02:
       camera: { preset: close, on: hero }                # on: the role(s) framed; focus: who is sharp
     s02_sh01:
       exit: [friend]                                     # leaves the stage from this shot
   ```
   Positions and poses carry over to the next shots of the same scene. A shot not listed uses `defaults` and frames
   its speaker (or everyone on stage when nobody speaks). Moves: push_in, pull_back, drift_left, drift_right, none:
   give every shot a gentle move unless the brief wants a locked frame.
3. Script actions are verbs the timeline understands: `hop`, `startle`, `nod`, `shake`, `look_up|down|left|right|center`,
   `look_at:<role>`, `face_left|right`, `walk_to:<mark>` (walks with the character's `walk` motion; the shot lasts
   the walk), `move_to:<mark>` / `fly_to:<mark>` (glides there, in the air too), or any pose / motion name.
4. `./studio build <ep> block` → `review/block.html`: the contact sheet (`05_block/board/storyboard.png`) and the shot
   table (times, camera, who is on stage, lines). Look at the sheet once; fix framing in blocking.yaml, marks in the
   contract. Camera presets adapt to every format (a 9:16 frame crops a wide shot to its focus instead of pulling
   back past the set).

Per-episode tuning (all optional, in `blocking.yaml`; the numbers below are starting values, not rules):

```yaml
defaults:
  camera: { preset: medium, move: push_in, pitch: 8, fov: 26 }   # pitch / fov also per shot (a low angle: pitch -6)
  framing: { wide: 0.36, medium: 0.52, two_shot: 0.5, close: 0.62, min_lead: 0.22, set_fill: 0.8, floor: 0.18 }
  timing: { intro: 2.2, shot_lead: 0.25, min_shot: 2.0, tail: 1.4, walk_speed: 0.55, action_time: 0.8 }
```

`framing`: the share of the frame height the actors fill per preset (close: the frame height in character heights),
`min_lead` the smallest the lead may get, `set_fill` how much of the back drop the frame may show, `floor` where the
feet sit above the frame's bottom. `references/craft.md` section 4 is the reference these start from.
