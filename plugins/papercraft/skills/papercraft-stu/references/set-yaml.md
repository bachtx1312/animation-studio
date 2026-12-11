# Set YAML

`library/sets/<id>.yaml` → checked by `scripts/studio_sets.py` → built by `engine/set-builder.js`. Schema:
`schemas/set.schema.json`. Every element names its colours (no defaults) and a set without `light` is an error. The
elements are a vocabulary; the place's look comes from the brief's `design.sets` and the set's own `design`
(intent, references, keep, avoid, decided).

Coordinates: x across the stage (−width/2 … width/2), z toward the camera (the back drop near `back` ≈ −6, actors
around z 0, front strips near `front` ≈ 6), y up. Every element card faces the camera and rises on its hinge.

```yaml
id: <set id>
name: <name>
width: <number>      # = the contract
back: -6             # = the contract
front: 6             # = the contract
height: <number>     # back drop height (= the contract)
marks: { <mark>: [x, z] | [x, z, y], … }                     # = the contract, every one ([x, z, y]: in the air)
colors: { <role>: "#hex", … }                                # this story's palette
light: { preset: <name>, …overrides }                        # presets/lights.yaml; or key, key_dir, fill, leak written out
elements: [ … ]
life: [ … ]                                                  # optional
```

Light presets (`presets/lights.yaml`, by time and place only): morning, day, golden, dusk, night, overcast,
indoor_warm, indoor_cool, underwater, cave. Override any value (`key`, `key_power`, `key_dir`, `fill`, `fill_power`,
`leak`, `vignette`, `exposure`; `sky`, `ground`, `haze`, `shadow_tint`, `vignette_color` derive from the light's own
colours unless named).

Colours anywhere: `#hex`, a name from `colors`, or `name:k` (k −1…1 darker / lighter).

## Elements (`type:` and its keys; optional in brackets)

| type | keys | what it makes |
|---|---|---|
| `ground` | `color` [`colors` (soft washes), `marks` [{kind, color, alpha, size, density}]] | the printed stage floor |
| `backdrop` | `color` [`z`, `width`, `height`, `colors`, `relief: { kind: stones \| bricks \| planks \| leaves \| blocks \| none, colors, size: [w, h], gap, proud }`] | the back wall / sky card with relief cards proud of it |
| `hills` | `colors` (back → front) [`z`, `height`, `width`, `bumps`, `step`, `sway`] | nested hill cards stepped in value |
| `tree` | `x`, `z`, `height`, `trunk`, `crown: [base, light, leaf marks]` [`kind: round \| pine`, `width`, `sway`] | a layered tree card |
| `bush` | `x`, `z`, `width`, `colors` [`height`, `sway`] | a mound with lobes and dots (berries, blossoms) |
| `rock` | `x`, `z`, `width`, `color` [`height`] | a rounded stone with a lit top |
| `flower` | `x`, `z`, `petal`, `center`, `stem` [`height`] | a small stem + petals |
| `flat` | `x`, `z`, `shape`, `print` [`yaw`, `sway`, `scale`, `name`] | ANY card: the character vocabulary (primitives + print, `references/character-yaml.md`); signs, flags, wells, houses, props |
| `strip` | `z`, `color` [`kind: plain \| grass \| waves \| hedge` (default plain), `height`, `width`, `sway`, `accent`] | a front strip across the stage |
| `ledge` | `z`, `color` [`height`, `width`, `accent`] | a low long card the actors stand in front of (a stone shelf, a log, a bank) |
| `flats` | `color` [`width`, `inset`, `z`, `height`, `accent`] | the two side flats closing the frame |
| `scatter` | `item: { type: tree \| bush \| rock \| flower \| flat, … }`, `count`, `x: [a, b]`, `z: [a, b]` [`seed`, `scale: [a, b]`] | a seeded group of one kind |

## Life (`life:`, `vendor/papercraft/lib/paper-life.js`; seen in the final render)

`{ kind: motes, count, colors }` (dust, pollen), `{ kind: fallers, count, cut: leaf | petal | snow, colors }`,
`{ kind: flyers, count, colors }` (butterflies), `{ kind: flock }` (birds crossing), `{ kind: mist }`,
`{ kind: puffs, at: [[x, y, z]] }` (smoke). Small and few: 1-3 kinds per set.

## Tips

- The element types are a vocabulary, not a recipe: a room, a well, a reef, a cave, a street or a field are all
  built from them (walls: `backdrop` + `relief`; distance: `hills` or stepped `flat`s; anything specific: `flat`
  with its own shape and print). Nothing appears unless the YAML puts it there.
- Keep landmarks off the marks' x (or behind them in z) so actors never stand inside a tree.
- Every element is reusable across episodes: a new episode's contract can use the same set as long as the marks match.
