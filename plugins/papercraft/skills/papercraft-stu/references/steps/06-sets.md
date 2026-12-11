# Step 6 · sets

Goal: the real paper set for every set contract, keeping its width, `back`, `front` and EVERY mark, so the approved
blocking stays valid. Sets live in the library (`library/sets/<id>.yaml`) and are reused across episodes.

1. `./studio scaffold <ep> sets` writes `library/sets/<id>.yaml` for each set (never overwrites): the contract's
   numbers and marks, the brief's palette as `colors` (it refuses a brief without one), a NEUTRAL frame only (ground,
   plain back drop, two plain front strips, side flats) and `light: { preset: <brief time_of_day> }`. No place,
   plant, prop or creature is drafted: the place is designed from the brief.
2. Read the brief's `design.sets` and the set's `design` first (the direction the user chose; ask when there is
   none). Design THIS story's place with `references/set-yaml.md` (the element vocabulary). Build back to front: back drop
   (a relief for walls), distance layers, the landmarks the story needs, groups of small pieces, a ledge if the
   actors stand on something, front strips, side flats. Colours from the brief's palette; one light per set; `life`
   only if the place has it.
3. `./studio build <ep> sets` checks the contract (width / back / front / marks) and renders every shot with the real
   sets (poses only) → `review/sets.html`. Look at the contact sheet once, fix, rebuild.

Rules that matter here (`references/craft.md` section 4): the set closes every edge of the frame; relief cards
stand proud of the back drop; front strips overlap the bottom of the frame; depth 1-3 character heights from back
drop to the actors.
