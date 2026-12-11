# Step 8 · render

No AI work. `./studio build <ep> render` renders the film once per format of the brief (`08_render/film_16x9.mp4`,
`film_9x16.mp4`, …) at its full size and the brief's fps on the vendored engine's fixed clock
(`vendor/papercraft/scripts/capture.py timeline=`), with paper sounds, the score and the sets' life; the voice is NOT in these files (step 9 mixes it).
It refuses unless the animatic is approved and nothing upstream changed since.

`review/render.html` plays each format. Check: the set closes every edge in every format, nothing important under
the subtitle band, no frame where a cut and a scene change disagree. Engine changes (engine/*.js) are not tracked
by the change detection: rebuild render after updating the engine.

Time: about 45 s per format for 40 s of film at 1080p on this machine (WebCodecs).
