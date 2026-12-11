# Character YAML

`library/characters/<id>.yaml` → compiled by `scripts/studio_characters.py` → built by `engine/character-builder.js`
into a paper puppet. Schema: `schemas/character.schema.json`. `./studio catalog` lists every style, kit, recipe and
generator with its params (written from the code). Iterate with `./studio char <file>`.

A character is made of **parts** (cards on pins). Write them yourself, or let **kits** (head, face, hair, beard,
moustache, hat) and the **recipe** `figure` (a human body) write some of them; then add, override or remove anything.

## Coordinates

Scene units, y up, centred on x = 0, front view. A standing character (`mount: stand`, the default) stands on
y = 0. A character that hangs, rides a rod or floats (`mount: hang | rod | free`) is drawn round (0, 0) and placed at
a mark in the air; it gets no floor fold and no contact shadow. Scale is free: the stage, marks and camera adapt to
the measured height and width (the contract reports them).

## The file

```yaml
id: hero                 # lowercase, = file name
name: Hero               # shown on the sheet
style: round             # presets/styles.yaml: the defaults kits and recipes read
design:                  # the direction the user chose (read it first; add to it when they decide)
  intent: "…"
  references: [library/characters/refs/hero.png]
  keep: ["…"]
  avoid: ["…"]
  props: [lantern]       # things the story needs it to have (checked against part names)
  decided: ["2026-12-11: …"]
mount: stand             # stand | hang (thread from above) | rod (rod from below) | free (floats)
thread: true             # hang: show the thread;  rod: `rod: true / false` shows the rod
seed: 12                 # print randomness (optional)
colors: { skin: "#…", … }          # names usable everywhere
base: figure             # optional recipe, with its params
params: { … }
kits: [ … ]              # optional composed pieces
parts: [ … ]             # free parts
add: [ … ]               # same as parts (reads better next to a base)
remove: [browL]          # drop parts (names before or after mirroring); "eyes" / "mouth" drop the face
override: { head: { … } }          # deep-merge into a part by name (a new `shape` replaces the old one)
eyes: { … }  mouth: { … }          # the face (kits / recipes set them; override any field)
poses: { … }  motions: { … }  sheet: { … }
voice_hint: "…"          # read by the voice step
```

## Colours

`"#rrggbb"`, a name from `colors`, or `name:k` / `#hex:k` (k −1…1: negative darker toward warm umber, positive
lighter toward warm white). Avoid pure black and white. A part without `print.base` is an error. Eyes and mouth take
their skin from the part they sit on and their ink from a darker shade of it, unless named. Kits derive `iris`,
`brow`, `lips` from `skin` unless you name them.

## Parts

```yaml
- name: arm              # letters, digits, _
  parent: body           # exactly one part has no parent (the root)
  pivot: [0.82, 2.0]     # the pin it turns about: INSIDE the overlap with the parent
  layer: 3               # front-to-back order (higher = in front); negative = behind the root
  rest: 0                # resting angle, degrees (counter-clockwise +)
  mirror: true           # write the RIGHT side (x > 0): makes armL (mirrored) and armR; children follow their side
  repeat: { count: 6, dx: 0.4, dy: 0, rot: 5 }   # name_1 … name_6, each shifted
  hidden: true           # not there at rest; a pose `show`s it
  toggle: true           # there at rest; a pose `hide`s it
  shape: [ …primitives… ]            # their union is the cut outline (must overlap into ONE piece)
  print: { … }
```

Primitives (scene units):

| key | value |
|---|---|
| `ellipse` | `[cx, cy, rx, ry, rot_rad?]` |
| `circle` | `[cx, cy, r]` |
| `capsule` | `[x0, y0, x1, y1, width]` |
| `rect` | `[x, y, w, h, corner_r?]` (x, y = lower-left) |
| `poly` | `[[x, y], …]` |
| `curve` | `{ points, width }`: a smooth stroke of even width |
| `strip` | `{ points, width, end, curl, side }`: a tapered strip; `end` tip width (default 15 % of width), `curl` 0.3 a hook … 1 a spiral, `side` 1 / −1. `cut: angular`: straight segments, sharp corners, a pointed tip, a folded hook; angular only: `profile: [root, peak, hold]` (width along the strip), `spiral: { turns, step, turn, shrink }`, `facet` (lit half lighter) |

## Print (the card's illustration)

```yaml
print:
  base: skin                      # base colour (required)
  finish: skin                    # skin (lit two-tone + speckle + inner shade, default) | gradient | flat
  angle: 0.3                      # light gradient angle
  spots: { count: 4, color: skin_dark }           # skin finish only
  layers:                         # cut-paper layers, back to front: each gets a lip and a short shadow
    - { shape: [{ ellipse: [0, 2.9, 0.6, 0.4] }], color: "skin:0.4", lip: 0.5, shadow: 0.4, mirror: false }
  marks: [{ kind: scale, color: "skin:-0.3", alpha: 0.5, size: 0.08, density: 1 }]
                                  # dot dab leaf tick scallop scale wave hatch brick panel rivet stripe
  lines: [{ points: [[0.45, 2.9], [0.95, 2.95]], width: 0.035, color: "skin:-0.5", alpha: 0.55, mirror: true }]
  dots: [{ at: [[0.2, 1.3], [0.2, 0.9]], r: 0.07, color: accent, mirror: true }]
  shade: 0.3                      # extra inner shade (0 = off)
  custom: my_print                # library/custom/my_print.js: export function print(P, ctx) {…}
  params: { … }                   # ctx = { colors, base, params, P2, colorOf }
```

`mirror: true` on a layer / line / dot prints it on both sides of x = 0. Layers draw only inside the part's outline.

## Face

```yaml
eyes:  { at: [0, 3.55], gap: 1.1, r: 0.32, parent: head, layer: 5, iris: iris, skin: skin, white: "#f6f1dc" }
mouth: { at: [0, 2.86], w: 0.52, parent: head, layer: 5, teeth: false, ink: "#3a2420" }
```

`eyes.style`: `kit` (round cartoon eyes with whites and highlights), `almond` (almond whites, a lash line, a small
iris; `tilt` turns the outer corners up + / down −), `printed` (dark dots set on the thing; `shine`, `ink`),
`carved` (cut-in eyes). `mouth.style`: `kit` (tongue / teeth) or `printed` (lines and a dark oval). No face: omit
both. Every style creates the parts `eLW eLP eLL eRW eRP eRL` (white, pupil, lid) and `mouth` with the same states,
so blinks, looks and talk work the same. Lids: half, sleepy, closed, happy. Mouth: closed, smile, talk, open, o,
frown, pucker (pursed lips, pushed toward `facing`; `lip` its colour, `pucker: [dx, dy]` its place).

## Poses

```yaml
poses:
  proud: { eyes: half, mouth: smile, look: [0.06, 0], rot: { head: 6, armR: 20 }, move: { head: [0, 0.05] }, lift: 0.1, lean: 3 }
  hold_up: { use: point, show: [lantern], mouth: open }
```

`eyes` → both lids; `mouth` → mouth state; `look: [dx, dy]` → both pupils (≤ 0.3 × eye radius); `rot` (deg per part,
counter-clockwise +); `move` ([dx, dy]); `states` (any part's replacement state); `show` / `hide` (switchable parts,
names or `prefix_*`); `lift` (whole puppet up); `lean` (deg); `use` (start from other poses: one name or a list;
rot / move / states merge, show / hide add up). `neutral` is the rest pose. Every pose states where each switchable
part is, so the film never keeps one by mistake; never hide a part by tucking it behind another card.

## Motions (looping poses)

```yaml
motions:
  walk:  { preset: biped_walk, hz: 2.2, step: 0.18, arm_swing: 17, sway: 2.3, bob: 0.08, feet: [footL, footR], arms: [armL, armR] }
  wave:  { preset: wave, part: armR, base: 105, amp: 18, hz: 2.3, pose: { eyes: happy, mouth: smile } }
  sway:  { preset: wiggle, parts: ["fin_*"], amp: 12, hz: 1.5, phase_step: 0.4 }
  float: { preset: bob, height: 0.12, hz: 1.2, lean: 2 }
  turn:  { preset: spin, part: rays, speed: 12, wobble: 3 }
  glow:  { preset: pulse, parts: ["ray_*"], amp: 4, hz: 0.6 }
  roam:  { preset: drift, x: 0.3, y: 0.15, hz: 0.15, lean: 2 }
  puff:  { preset: puff, parts: [cheekL, cheekR], dx: 0.12, hz: 1.2 }
  odd:   { preset: custom, custom: my_cycle }     # library/custom/my_cycle.js: export function cycle(puppet, t, params, w) {…}
```

A motion may carry a `pose` held while it loops. The sheet shows each motion as a GIF.

## Sheet

`sheet: { expressions: [neutral, happy, talk, sad], actions: [point], motions: [walk] }`. Default: every pose under
expressions, every motion under motions.

## Composing: style, kits, recipe

**Style** (`style:`, presets/styles.yaml): a way of cutting and printing (outline, eyes, mouth, brows, nose, strip
cut, printed planes). Kits and recipes read their defaults from it; any param overrides it. Add a style there when
the project needs another. Characters of one cast may differ when the story means it.

**Kits** (`kits:`) sit on a part (`on`) and take their place and size from it. They run in a fixed order (head,
face, hair, beard, mustache, hat), whatever order they are listed in. Full params: `./studio catalog`.

```yaml
kits:
  - { kit: head, view: front, w: 1.2, h: 1.5 }               # or three_quarter + facing: right | left
  - { kit: face, on: head, nose: ridge, lip: true }          # eyes, brows, nose, mouth (+ lip, ears)
  - { kit: hair, on: head, colors: [h_back, h_mid, h_front], toward: 160 }
  - { kit: beard, on: head, colors: [b_back, b_front] }
  - { kit: mustache, on: head, color: b_front }
  - { kit: hat, on: head, type: brim, color: hat }           # brim | cap | pointed | hood; pose hat_off
```

- `head`: a head card (`shape: oval | angular | square | long`, `jaw: square | pointed | round`, `planes`). In
  `three_quarter` it is drawn facing right; `facing: left` mirrors everything, so write every angle as if it faced
  right.
- `face`: replaces brow / nose parts already on that head. `nose: button | ridge | none` (a card in three-quarter),
  `brows: soft | angular | heavy | none`, `eyes: { style, size, tilt, white, iris }`, `mouth: kit | printed`.
  Poses: neutral happy talk angry sad surprised sleep.
- `hair`, `beard`: generated strands (below), one row per colour back to front when swept (`toward`). `hair.crest`
  adds locks over the hairline. Motions `hair_flow`, `beard_flow`.
- `mustache`: two strips under the nose; in three-quarter the mouth moves under it.

Anything else the story needs (a garment, a tool, an effect, ears, a tail) is a part of your own, or a ready-made
part from `library/parts/`.

**Recipe `figure`** (`base: figure`): a human body, front view, standing on y = 0, with the head and face kits on
it. Everything about the person is a param:

```yaml
base: figure
params:
  heads: 6.0                    # height in head heights (~3 toy-like … ~7.5 realistic)
  head: { h: 0.62, w: 0.5, view: front, … }     # h sets the scale; any head-kit key
  build: average                # slim | average | broad | round | petite
  shoulders: 1.0                # width multipliers over the build (also waist, hips)
  segments: 2                   # 1: one card per limb | 2: elbows and knees
  hands: mitten                 # mitten | round
  stoop: 0                      # 0..1: the head sinks between the shoulders
  top: { type: shirt, color: <c>, accent: <c>, sleeves: long }   # shirt | tunic | jacket | vest; long | short | none
  bottom: { type: trousers, color: <c> }                         # trousers | shorts | skirt | robe
  belt: { color: <c> }
  shoes: <c>
  face: { … }                   # face-kit params, or false
```

Parts: body (root, pinned at the hips), neck, head, armL/R (+ forearmL/R), handL/R, legL/R or thighL/R + shinL/R,
footL/R, skirt / robe. Poses: neutral happy talk surprised sad angry sleep point cheer shrug hug_self hands_on_hips
bow; motions: walk, wave. Arms turn at the shoulder (`armR: +` raises the right arm), forearms at the elbow.

**Recipe `beast`** (`base: beast`): a big creature on two legs, front view, on y = 0: a heavy upper body, a muzzle,
fur cut as jagged shards. Use it when `figure` cannot give the build (a hunch, a hump of shoulders, a barrel chest,
long heavy arms, fur instead of clothes); overriding many `figure` parts to fake it reads as a person in a costume.

```yaml
base: beast
params:
  head: { h: 0.8, w: 0.88 }     # h is the unit of the whole build (scale the creature with it)
  snout: 0.8                    # 0 short flat … 1 long narrow
  ears: 0.7                     # ear height in heads (0: none)
  hunch: 0.6                    # 0 upright … 1 head sunk low between a high hump of shoulders
  legs: 2.4                     # hip height, in head half-heights
  torso: 3.4                    # hip to shoulder line, in head half-heights
  shoulders: 1.0                # width multipliers (also chest, waist)
  arms: 1.0                     # length (1: hands hang to mid-thigh)
  limbs: 1.0                    # thickness
  hands: long                   # fingers (fingers + thumb) | long (furry back, shaggy cuff, knuckles, long two-jointed
                                #   fingers in `paw` colour) | paw (a round mitt with toe lobes)
  fingers: 4                    # per hand (fingers | long)
  hand_size: 0.72               # (long)
  claws: 0                      # per hand / foot, 0: none
  fur: [mane, shoulders, elbows, cheeks, hips, knees]     # where shaggy tufts grow
  tail: 1.0                     # size; curls up from the hip (0: none)
  face: { eyes: { style, size, tilt }, mouth: printed }   # default: the style's
```

Colours are roles the character must name (`colors` are #hex only): `fur`, `belly`, `dark`, `claw`, `nose`, `iris`;
optional `ear` (default from `nose`) and `paw` (the bare fingers of `hands: long`, default from `dark`; a step darker
than `fur` keeps the hand one piece with the arm, a far darker one makes the fingers pop). Parts: body, mane, head,
earL/R, armL/R, forearmL/R, handL/R, thighL/R, shinL/R, footL/R, tail. Poses: neutral happy talk sly surprised sad angry
roar prowl sleep point; motions: walk, sway. Props, clothes and costumes are parts you `add` on its parts.

## Costumes and changes of look

A character that changes clothes, puts on a disguise, or swells / shrinks during the story keeps ONE file: the extra
pieces are `hidden` parts sharing a name prefix (`<prefix>_gown`, `<prefix>_sleeve` with `mirror: true`, …), placed
on the parts they dress (a sleeve on `arm`, a cuff on `forearm`, a garment on `body`), and the poses of that stretch of
the story `show: [<prefix>_*]`. Rules that keep it readable:

- Layer the costume between the body and what should stay visible through it (mane, tail, hands, ears poking out
  tell the audience who is inside).
- Every pose used while the costume is on shows it, including the ones after the main beat (sleeping, waking,
  leaving), or the costume flickers off between beats. A garment that must bulge gets its own hidden bulge part in
  the garment's colour, shown instead of the bare one.
- Name the script poses for that stretch after the state (`<state>_talk`, `<state>_sleep`), so the script says
  which look each beat has.
- A costume copied from another character uses the same colour values; when the cast check warns that hidden parts
  are too close to the paper, change the colour on BOTH characters, not just the copy.

## Generated parts (`generate:`)

One entry makes many parts, each pinned at its root (`wiggle` on `<name>_*` sways them one by one).

**`kind: strands`**: locks from a root line or arc (hair, a mane, feathers, fronds, flames).

```yaml
- name: mane
  parent: head
  layer: -1
  generate:
    kind: strands
    root: { arc: [0, 0.1, 1.5, 165, 15] }    # [cx, cy, r, from°, to°] | [cx, cy, rx, ry, from°, to°] | [[x0, y0], [x1, y1]]
    angle: radial                 # away from the arc's centre, or [from°, to°] spread over the roots
    count: 9
    rows: 2                       # or a LIST back to front: { count, length, width, color(s), arc, inset, layer, curl }
    length: [1.2, 1.9]
    width: [0.7, 1.1]
    curl: [0.0, 0.25]
    colors: [m_dark, m_mid, m_light]
    cut: smooth                   # smooth | angular (straight shards, two-tone facets, pointed tips)
```

Other keys: `flow`, `row_scale`, `row_inset`, `end` / `tip`, `bend`, `side`, `jitter`, `seed`, `highlight`, `facet`,
`mix`, `profile`, `mass`. Swept one way: `toward` (deg) with `lean`, `fan`, `wave`.

How locks read: long wide bands swept one way in 3-4 stepped values (back row darkest, longest) read as hair; many
thin locks radiating read as tentacles; strong curls everywhere read as noodles; short wide blades stacked tight read
as scales. Prefer few, wide locks with little curl.

**`kind: stream`**: a fan of strips leaving one point in one direction, plus speed lines (steam, smoke, a jet, a
spell, sparks). Its parts are `hidden` at rest; a pose shows them (`show: [<name>_*]`).

```yaml
- name: jet
  parent: body
  layer: 6
  generate: { kind: stream, from: [1.2, 2.0], direction: 0, length: 3.6, spread: 24, count: 5,
              width: [0.29, 0.6], colors: [j_mid, j_light, j_pale], spirals: 2, speed_lines: 3, wave: 0.03, cut: smooth }
```

A stream reads by its visible source (an open hand, a spout, pursed lips), its colour and its direction: give it a
pose where the source shows, and colours that stand out from the ground.

## Ready-made parts (`library/parts/<name>.yaml`)

A file with `parts:` (and optional `colors:`) drawn at its own origin, used from any character:

```yaml
add:
  - { use: <part file>, name: tail, with: { offset: [0, 0.4], scale: 1.2, parent: body, layer: -1, colors: { … } } }
```

## When it fails

The compiler names the part / pose / colour at fault (unknown parent, a pose turning a missing part, a colour not in
`colors`, shapes below y = 0). The sheet page warns when a part's primitives do not overlap (two pieces: the smaller
is dropped) or run off their box.
