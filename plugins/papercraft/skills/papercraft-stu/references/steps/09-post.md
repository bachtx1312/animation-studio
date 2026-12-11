# Step 9 · post

`./studio scaffold <ep> post` writes `09_post/deliver.yaml` (schema `schemas/deliver.schema.json`):

```yaml
subtitles: true      # burn captions (warm cream, umber outline; higher in a vertical frame, above platform UI)
srt: true            # also <ep>.srt
font: Noto Sans
size: 54             # px at 1080
lufs: -16            # final loudness
bed: 14              # music + paper sit this many dB under the voice's loudness (the narration leads)
duck: 0.25           # extra dip while a line is spoken (sidechain)
crf: 20              # H.264 quality
```

`./studio build <ep> post` mixes the approved voice files at their film times into each render, burns the captions
and writes `09_post/out/<ep>_<aspect>.mp4` + `<ep>.srt`, checking the loudness (it trims to the target in a second
pass). `review/post.html` plays the finals; the user approves.
