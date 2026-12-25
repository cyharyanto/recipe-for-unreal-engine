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
