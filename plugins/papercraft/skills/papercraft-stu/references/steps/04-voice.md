# Step 4 · voice

Goal: every line spoken, cast and approved BEFORE any animation, so the film is timed to the real voice.
Schema: `schemas/voices.schema.json`. Read the script's speakers (`./studio check <ep> voice` lists roles without a
voice) and the contracts' `voice_hint`, not the whole script.

0. Reuse first: `library/voices.yaml` keeps every character's approved voice (written when a voice step is
   approved). A role that `voices.yaml` does not list takes its library voice (the check says which). Cast only the
   new roles.
1. Casting. In `04_voice/voices.yaml` add `audition.candidates` (2-3 per role), then
   `./studio build <ep> voice --audition` → `review/voice.html` plays each candidate on the role's first line (or
   `audition.text`). The user picks; write the pick into `roles`.
2. Voices follow the brief's `language`: `./studio voices --lang <code>` lists them; set `default.voice` and the
   roles (the check refuses a line without a voice and warns on a voice of another language). Some languages have
   few voices (edge-tts Vietnamese: one female, one male): separate roles by `rate` (±%) and `pitch` (±Hz), within
   about ±25 % / ±25 Hz or it sounds synthetic. No two roles may share identical settings (the check warns).
3. `emotions` add rate / pitch offsets per script `emotion`; `lines.<beat id>` overrides one line.
4. `./studio build <ep> voice` synthesises every line (cached: only changed lines are re-made), writes
   `audio/<beat id>.mp3`, `timing.json` and `preview.mp3` (all lines back to back: listen to the story as a radio
   play). The review page lists every line with a player and the provisional total length.
5. Notes come back as "s01_sh02_b1: chậm hơn" → `lines: { s01_sh02_b1: { rate: "-12%" } }`; wording notes go back to
   script.yaml (then the script step is stale: rebuild and re-approve it first).

Approving the voice step adds the episode's new role voices to `library/voices.yaml` (never overwrites).

`timing.json` (the contract for steps 5-9): per line `duration`, `speech` [start, end] inside the clip, `spans`
(speaking intervals for the mouth), `words` (t0, t1, text), `voice` settings, `provisional_start`. The service
sometimes refuses a rate / pitch for a moment: the line is made with the default and a warning appears; build again
to retry (fallbacks are never cached).
