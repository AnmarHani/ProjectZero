# Pictures and clips

The pictures of the README, the guides and the feature page, and the clips in Help, all come from one made-up company. Nothing from a real installation is ever in them.

Build the web app and the test image first, as the [browser tests](../README.md) need them, and the image `projectzero-live`. Then, in `packages/projectzero-e2e`:

```sh
export PZ_LANGUAGE=en
docker compose -f compose.yaml -f pictures/compose.yaml up -d --wait     # fills the company, about 4 minutes
node pictures/take.ts en                                                 # all pictures, or name some: take.ts en timeline
node pictures/record.ts en                                               # the clips. They change the company, so pictures come first
node pictures/stills.ts en                                               # a still of the screen for each Help article without a clip
docker compose -f compose.yaml -f pictures/compose.yaml down
node pictures/slides.ts en                                               # the presentation as a PDF. Needs no server
```

Do the same with `ar`. The company is at http://127.0.0.1:18090 while it runs. Sign in as `layla@marsa.example` with the password `Sample-Harbour-38`.

- `shots.ts` lists the pictures: who looks at which page.
- `clips.ts` lists the clips: what the pointer does.
- `help-shots.ts` lists the stills: who opens which page and what they do there. Without a step of its own, a still follows the article and clicks what it names in bold, but never a button that changes something. Light pictures are all taken before dark ones, so what a step changes shows in every later picture.
- `take.ts en --all-sizes --into=/tmp/look` takes every page also in the dark theme and on a phone, to look through after a change.
- A clip is shown in Help when an article names it: `clip` in `apps/api/projectzero/ai/assistant/help/catalogue.json`. `python3 scripts/projectzero/make_guides.py --check` says which files are missing, and without `--check` it puts the GIFs into the guides.
