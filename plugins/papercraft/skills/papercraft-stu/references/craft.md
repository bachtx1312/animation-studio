# Craft: what makes it read as a paper storybook

The visual and acting rules this pipeline follows. Read only the section the current step points to. The numbers
are starting values, not laws; the brief and the user's word win.

## 1. The paper look (every print, every step)

1. **Flat sheets, never sculpted.** Form comes from layering cards, not from shading a volume.
2. **Dead matte.** No gloss, no reflections; soft light only.
3. **Light from one side, shadows in the world's colour.** One key light 45-65° off the camera axis, a frontal fill
   at 1/4-1/3 of it; shadows take the place's colour (warm amber by day, olive in a forest, lilac on snow, teal under
   water, navy at night), never grey or black. The set's `light` (presets/lights.yaml) carries this.
4. **Every print is a small collage.** A base, then 2-4 cut layers back to front, 3+ value steps, one ornament
   (buttons, stripes, scales, spots), an accent that CONTRASTS with the base (never tone on tone). Nothing thinner than
   ~2-3 % of the piece; motifs big and countable.
5. **Crisp cut edges.** A thin dark line at the silhouette and a pale lip on the lit side only (the kit does this);
   never a white halo all round, never torn unless the brief says so.
6. **Cream, not white; dark ink, not black.** Saturation follows the world (a colourful brief ~0.55-0.75, snow or fog
   far lower).
7. **Stock: coarse construction paper.** Visible fibre and a two-tone speckle (the kit's `skin` / `gradient`
   finishes); clean cuts. Plush fuzz or yarn weave is felt, another material.
8. **Paper moves by turning on pins and replacing parts.** Parts rotate in their plane, slide a little (pupils),
   swap (eyes, mouths); nothing scales, stretches, morphs or fades. Rises: fast with a small overshoot, settled by ~1 s.

## 2. Deriving a palette (brief step)

1. Name the place's materials (stone, timber, moss, fabric, water, metal…); their matte, slightly faded paper versions
   are the subject colours.
2. Pick the ground / floor colour: pale and muted against the characters (about 0.16-0.22 brighter and less
   saturated than the cards), unless the story names a dark floor (night water, black sand), then the pieces are
   lighter than it.
3. One lead family the pieces carry; each piece gets 1-2 accents that contrast with its base; ONE small warm note of
   life or light (a lamp, a window, a flag, a creature).
4. Ink: the darkest subject hue pushed toward umber.
5. Light: the preset that matches the time and place; its `leak` is the world's shadow colour.
6. Write the palette as roles in brief.yaml (`ground`, `wall`, `lead`, `accent`, `ink`, `shadow`…): later steps map
   roles by name.

## 3. Characters (cast step)

**First decide what KIND of character it is**; the build follows from it.

| Kind | Build | Face | Mount |
|---|---|---|---|
| A person | `base: figure` (proportions, build, clothes as params) + kits | from the style | `stand` |
| A creature or a toy | free parts in its own big shapes (body, head, limbs, ears, tail) + head / face kits if they fit | `kit`, `almond`, `printed` | `stand`, or `free` / `hang` if it flies |
| A big creature on two legs (a heavy upper body, a muzzle, fur instead of clothes) | `base: beast` (hunch, shoulders, arms, hands, fur tufts, tail as params) + added parts | `almond`, `printed` | `stand` |
| A face that is a being (a mask, a spirit, a talking statue) | `kit: head` + `kit: face` (+ hair / beard), no body; `view: three_quarter` gives depth | any | `free` or `hang` |
| A thing or an element that is alive (moon, cloud, flame, kettle, house) | the thing's OWN shape, no body added | `printed` or `carved`, or none | `hang` (sky), `free` (drifts), `rod`, `stand` (on the ground) |
| A thing given a body on purpose | the thing as the body, limbs only because the story needs them to act | `printed` or `kit` | `stand` |

A sky or air character never gets a stand or a stem down to the floor: it hangs, rides a rod or floats, and acts with
what it has (parts turn, pulse, drift, bob; its face changes). Scale follows the story's meaning, not the floor.

**Design principles**
- Shape language: circles read soft and friendly, squares steady, triangles and points quick or sly. Build each
  character from 3-5 big shapes, then details.
- Proportions follow the chosen look (a toy-like look: a big head, short limbs; a grown-up look: a smaller head);
  make the cast read apart by size when the story wants it.
- ONE view for the whole cast (front by default); turn with the paper flip, never a profile head on a front body.
- Silhouette first: it must name the character at thumbnail size and differ from every other's (the sheet shows it).
- Colour: one base per character, contrasting with the set and the others; a face a step lighter than the body.
- One costume note, not three. A symmetric front view broken in one place (a tilt, a bent ear, a loose end).
- Layers back to front: far limbs, body, near limbs, arms, head, face parts above it, hats on top; ears and tails
  behind. Pins INSIDE the overlap of a part and its parent. Limbs at least 1/5 of their length wide.
- Hair, manes, flames as paper: few WIDE tapered strips in 3-4 stepped rows swept one way (`character-yaml.md`,
  "Generated parts"); thin even strokes read as wire.
- Something that comes out of a character (steam, a spell, a jet) is `hidden` at rest and shown by a pose with its
  source visible; air is pale and straight, fire warm and rising, water saturated and falling.

**Faces on small heads**: print the head `finish: gradient` (override `head: { print: { finish: gradient } }`); the
speckled `skin` finish reads as dirt at that size. When the user does not like the faces, run a design round on the
FACE only (3-4 kinds: eye style, head outline, brows, nose, ears) applied to every human of the cast on one board, so
the pick is made for the whole cast at once.

**Faces**: eyes ~0.2-0.25 × the head width, about one eye-width apart, a little below the head's middle; open by
default (lids only for an expression); pupils slide ≤ 0.3 of the eye radius; brows small cards (inner ends up = sad,
down = cross); the mouth under the eyes, 0.55-0.75 × their span. Faces of things: fewer, bolder marks set into the
form, where the shape's own centre makes a face. Expressions are poses: lids + brows + mouth + a head tilt + pupils.

**Sheet checks** (before showing it)
- [ ] The look follows `design` (brief and character); `./studio char` warnings explained or fixed.
- [ ] One view across the cast; silhouettes name each character and differ.
- [ ] Eyes read in neutral; every expression reads at half size.
- [ ] Every action of the script has a pose, every prop it names a part (the cast check lists what is missing).
- [ ] No gaps at joints in any pose; nothing cuts through another card; feet on the page.
- [ ] Motion GIFs: no slide or pop, a calm bob.

## 4. Staging a storybook (block and sets steps)

**The set is a closed box of layers**, back to front:
1. A back drop (wall, sky card, forest, a ring of panels for a round space), tall enough that no frame sees past it.
2. Relief on the drop: many small cards (stones, bricks, planks, books, leaves) 0.1-0.5 units proud of it, so every
   one casts a short shadow: that relief is what reads as built paper from the front.
3. Side flats at the frame edges (pillars, curtains, trunks), darker and nearer, partly cut by the frame.
4. The stage floor (printed) and, if the actors stand on something, a ledge in front of their feet.
5. 2-4 front strips across the width just in front of the actors, stepped in value; they overlap the bottom of the
   frame and may sway.
Depth: 1-3 character heights from the back drop to the actors. Too shallow reads as a flat picture; too deep blurs
the drop to mush. The set rises first (the drop already standing), then the actors one by one.

**Camera and framing**: frontal, 5-20° down (a low angle for a moment of awe), lens 22-30°. Shot sizes against the
lead's height: wide (the set, the lead ~25-40 % of the frame), medium (~50 %), close (the head ~40 %). Cut on the
sentences; one gentle move per shot (push in, drift, pull back on a gag), 4-7 s a shot. Focus on whoever speaks; the
drop softly out of focus. Keep the lead off the exact centre in medium shots and faces out of the bottom ~22 %
(captions live there).

**Light**: a key from above and to one side, nearer frontal than a diorama's, fill ~0.35-0.45 of the key so faces never
go grey, the shadow leak in the place's colour, a vignette 0.14-0.22 in the place's dark; a warm practical (lamp,
window) draws the eye to the actors.

## 5. Acting and timing (animatic step)

| Verb | Starting values |
|---|---|
| breathe | 0.5-0.9° at ~0.3 Hz (automatic) |
| blink | every 2.4-5.2 s, ~0.16 s closed in total, a double blink now and then (automatic; none while a pose holds the lids) |
| look | pupils slide ≤ 30 % of the eye radius; eyes lead the head by 0.15-0.25 s |
| head | tilts 4-10°, eased over 0.3-0.5 s, held; a nod 6° down and back in ~0.35 s |
| talk | 6-8 mouth shapes a second inside the voice's spans (automatic from timing.json) |
| hop / startle | 0.1-0.15 of the height, 0.3-0.4 s |
| wave / wiggle | 10-18° at 2-2.5 Hz, eased in and out |
| react | 0.2-0.4 s AFTER the cause, smaller than the lead's action |

One action at a time per character (a look, then a tilt, then a word); hold every pose ≥ 0.4 s; the speaker acts, the
others listen (an idle blink, a look toward the speaker: automatic). Acting stays calm: in-plane turns under ~20°
except arms.

## 6. Voice, music and captions (voice, animatic, post steps)

- Lines: a line every 4-6 s and 8-16 words read well for a told story; dialogue may be quicker, a monologue slower.
- The voice leads the mix; the score and paper sounds sit well under it (the post step's `bed`, `duck`).
- Paper sounds stay soft, warm and sparse; never constant.
- Captions in the bottom band, inside the platform's safe area in a vertical frame; a title in the film is a paper
  card that rises, not a caption.

## 7. Final checks (render and post steps)

- [ ] Every edge of every shot closed by the set (drop, side flats, front strips) in every format; no void, no floor
      edge, no horizon.
- [ ] The lead fills about half the frame height in medium shots; faces clear of the caption band.
- [ ] The back drop is a relief (cards proud of it), not a flat picture.
- [ ] Prints are layered collages with contrasting accents; nothing glossy; shadows in the place's colour.
- [ ] Eyes blink, pupils look, mouths move only on their lines; replacement only, no fades or scaling.
- [ ] Focus on the speaker; the drop soft, not mush.
- [ ] The voice leads the mix; captions readable at phone size; loudness on target.
