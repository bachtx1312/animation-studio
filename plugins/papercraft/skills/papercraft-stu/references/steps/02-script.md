# Step 2 · script

Goal: the story as scenes → shots → beats; the single source every later step reads. Schema:
`schemas/script.schema.json`. Read the brief (not other files) before writing.

## Structure

```yaml
title: "…"
narrator: narrator                 # the narrator's role id: speaks, needs no paper character
scenes:
  - id: s01                        # ids: lowercase, digits, _ ; unique across the script
    set: set_a                     # the set id this scene plays in (step 5 / 6 build it)
    summary: "…"
    shots:
      - id: s01_sh01
        desc: "what we see, a camera idea"
        beats:                     # ONE thing per beat, in order
          - { who: narrator, line: "…", emotion: calm }
          - { who: hero, action: look_up }            # an action
          - { who: hero, pose: proud }                # a named pose from the character's contract
          - { who: hero, line: "…", emotion: proud, pose: talk }
          - { pause: 0.8 }                            # silence, seconds
          - { id: shout, who: hero, line: "…", sub: false }     # fixed id; sub: false = no subtitle
```

Beat ids default to `<shot>_b<n>`. Give a beat its own `id` when you expect to insert beats before it, so its voice
and later acting stay attached.

## Craft (storybook mode)

- Starting values (`references/craft.md` section 6): a line every 4-6 s, 8-16 words, one shot per
  sentence or two. The brief's audience and tone may call for others (a monologue, rapid dialogue, silence).
- A narrator is optional (`narrator` names the role that needs no paper character; a film may have none).
  Each scene has one clear beat of change.
- `emotion` words are reused by the voice step (voices.yaml `emotions`): keep a small vocabulary (calm, excited, sad,
  angry, whisper, proud…).
- `who` must be the role ids the cast will use (lowercase, `[a-z0-9_]`).
- `./studio build <ep> script` prints the estimated length; aim within ±35 % of `duration_target`.

Show `review/script.html` (the text storyboard); approve on the user's word.
