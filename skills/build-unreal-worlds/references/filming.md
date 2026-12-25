# Filming a walk

```sh
uv run scripts/film.py path WORLD              # check the pace, clear the path, put the camera in the level
uv run scripts/film.py render preview preview  # about a minute
uv run scripts/film.py sheet preview
uv run scripts/film.py render take1            # about two frames a second
uv run scripts/film.py encode take1 WORLD
uv run scripts/film.py check
```

- **One camera, two formats.** The camera is square. The wide and the tall film are cut from the same frames, so they show the same moment.
- **Plan in seconds and metres.** In `film.json`, `path` says where the walker is and `look` what they look at. A calm walk is about 1 to 1.4 m/s, with a pause where there is something to see.
- **The path is tested in the level.** `path` puts the eye 1.65 m above the real ground and reports anything that a shoulder would hit.
- **Spend the time on what is good.** Turn towards the strongest view, and pass the weakest one quickly.
- **Use the preview as an inspection.** Go through its sheet part by part before the long render.
- **Watch the first frames.** Plants and textures need time to load; the renderer warms up for that.
- **`brighten`** opens the exposure a little in deep shade, as a camera would: when it starts and is full, when it fades and ends, and how much.
- **The film looks better than the live scene,** because every frame gets twelve samples. Say so when you show it.
- The sound is the world's own. Add footsteps only when they are good.

## A film of several shots

Write one plan for each shot, beside `film.json`, and render each under its own name. A plus sign joins them with cuts.

```sh
uv run scripts/film.py path WORLD shot_a.json && uv run scripts/film.py render a
uv run scripts/film.py path WORLD shot_b.json && uv run scripts/film.py render b
uv run scripts/film.py encode a+b WORLD
```

- **Set the scene for each shot.** What stands there, the light and the exposure may differ, so a small script in the world sets them before the path is made.
- **Keep the story whole between shots.** What was there before the cut is still there after it, unless the story moved it. When something must have changed, let time pass: a later sun and a slow fade explain it.
- **Put a formal picture on a tripod.** `"tripod": true` in the plan takes away the steps and the unsteadiness of the hand. A walk keeps them.
- **Choose the mood with care, and ask somebody how it feels.** Sepia, scratches and a slow tune were meant as old and tender; to a viewer they felt sad. Warm colour and a lively tune told the same story happily.

## People from a photograph

A cut-out photograph lets real people stand in a scene. It is flat, so it holds for one kind of shot:

- **The camera faces it squarely,** on a tripod, and moves straight in.
- **The light of the place matches the light of the photograph.** A studio picture is lit softly from the front. It looks pasted into hard sun, and at home in the open shade of a porch.
- **Look behind every head.** A post, a branch or an edge that seems to grow out of a head is the first thing a viewer sees. Move the people, or the camera.
- **Something real stands before the feet,** such as straw, a step or a hedge, so that they meet the ground.
- **Take the cut-out away for every other shot,** and count that none is left. Hiding it can leave its shadow or its reflection.
- **Limit:** photographs of people are private. They stay on their owner's computer and out of every repository.
