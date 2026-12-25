# Filming a walk

```sh
uv run scripts/film.py path WORLD              # check the pace, clear the path, put the camera in the level
uv run scripts/film.py render draft preview    # game quality, nearly as fast as it plays
uv run scripts/film.py sheet draft
uv run scripts/film.py spot draft 2 14.5 30    # these seconds in full quality, cut into close views; --size 2880 looks closer
uv run scripts/film.py render take1            # about two frames a second; add 3840 for 4K
uv run scripts/film.py encode take1 WORLD
uv run scripts/film.py check
```

- **Three stages, and the long render comes last.** The *draft* answers for movement, story, light and timing. The *spot check* answers for every part, at each moment where the camera rests. The *final* runs once, when both have passed and the person is content.
- **One camera, two formats.** The camera is square. The wide and the tall film are cut from the same frames, so they show the same moment. **Look at every rest in each format.** What stands in the middle of the tall picture may lie below the edge of the wide one.
- **Plan in seconds and metres.** In `film.json`, `path` says where the walker is and `look` what they look at. A calm walk is about 1 to 1.4 m/s, with a pause where there is something to see.
- **The path is tested in the level.** `path` puts the eye 1.65 m above the real ground and reports anything that a shoulder would hit.
- **Spend the time on what is good.** Turn towards the strongest view, and pass the weakest one quickly.
- **Watch the first frames.** Plants and textures need time to load; the renderer warms up for that.
- **`brighten`** opens the exposure a little in deep shade, as a camera would: when it starts and is full, when it fades and ends, and how much.
- **The film looks better than the live scene,** because every frame gets twelve samples. Say so when you show it.
- The sound is the world's own. Add footsteps only when they are good. For more than that, see the part on sound below.

## Moving like a film

A plan can say how the camera moves. Without these it walks like a person with a camera in the hand.

| In the plan | Meaning | A calm film |
|---|---|---|
| `hand` | how much it moves by itself: 1 in the hand, 0 on a tripod | 0.2 |
| `rest` | how alive somebody is who stands and looks: weight, breath, a drifting head | 1 |
| `gaze` | in place of `look`: `[from, until, x, y, z]`, a point on which the eyes rest while the feet walk | one point for every thing worth seeing |
| `ease` | seconds over which a start, a stop or a turn is softened | 0.6 |
| `shutter` | the part of each frame that the shutter is open; more is softer | 0.75 |

- **Stop where there is something to see.** Give each main thing two to four seconds in which the place and the look both rest. The eye needs them more than it needs another view.
- **Turn slowly.** Below about 50 degrees a second a turn reads as looking; at 97 it was only a blur. `path` prints the fastest one.
- **Turn on the way.** A turn hides well in a walk, and a stop is for looking.

- **See that what can move does, and measure it.** A swing towards the camera hardly shows, so look for the change in the picture and not in the settings. Flags and leaves that hang dead still in a wind are noticed at once. Paint into the mesh how freely each point hangs, nothing where it is held and most at the tip, and let the wind of the plants move it. Scanned animals gain life from a slow breath in the flanks and a small nod, moved the same way. A candle flame leans, stretches and flickers, and so does the light it throws.
- **Let a light in the picture be a light in the scene.** A camera flash made with a real point light threw the people's shadows on the wall behind them. A white fade over the picture had never convinced.

## Sound

- **Four layers, each at its own distance.** A voice in front, music, sounds that belong to something in the picture, and the air of the place. What is far away is quiet and has lost its high notes.
- **Let a sound answer what is seen.** The sheep bleats while the sheep is in view, from its side of the picture.
- **Ambience is felt more than heard.** It fills the pauses and stays well under the music. A close recording of surf becomes a distant sea when it is dulled, evened out and turned down.
- **Leave air at the end.** After the last word the picture rests for two or three seconds before it closes.
- **Free recordings exist for most things.** Wikimedia Commons and BigSoundBank have many in the public domain. Read the licence of each: share-alike would put its terms on the whole film.
- **Compare the levels after every change.** A label added to a sound file was once mixed in as noise, and only the changed peak gave it away.
- **Say who has listened.** Measurements show clipping and balance, and never whether it moves anybody.

## A film of several shots

Write one plan for each shot, beside `film.json`, and render each under its own name. A plus sign joins them with cuts.

```sh
uv run scripts/film.py path WORLD shot_a.json && uv run scripts/film.py render a
uv run scripts/film.py path WORLD shot_b.json && uv run scripts/film.py render b
uv run scripts/film.py encode a+b WORLD
```

- **Set the scene for each shot.** What stands there, the light and the exposure may differ, so a small script in the world sets them before the path is made.
- **Keep the story whole between shots.** What was there before the cut is still there after it, unless the story moved it. When something must have changed, let time pass: a slow fade can say so.
- **Put a formal picture on a tripod.** `"hand": 0` in the plan takes away the steps and the unsteadiness of the hand.
- **Keep one light for one walk.** Midday outside and evening at home felt like two different places, although only the sun had moved. When time has to pass, show that it does; otherwise light every shot alike.
- **Choose the mood with care, and ask somebody how it feels.** Sepia, scratches and a slow tune were meant as old and tender; to a viewer they felt sad. Warm colour and a lively tune told the same story happily.

## People from a photograph

A cut-out photograph lets real people stand in a scene. It is flat, so it holds for one kind of shot:

- **The camera faces it squarely, and rests.** Any movement, even straight in, shifts the things around a flat picture against it.
- **The light of the place matches the light of the photograph.** A studio picture is lit softly from the front. It looks pasted into hard sun, and at home in the open shade of a porch.
- **Look behind every head.** A post, a branch or an edge that seems to grow out of a head is the first thing a viewer sees. Move the people, or the camera.
- **Something real stands before the feet,** such as straw, a step or a hedge, so that they meet the ground.
- **Take the cut-out away for every other shot,** and count that none is left. Hiding it can leave its shadow or its reflection.
- **Limit:** photographs of people are private. They stay on their owner's computer and out of every repository.
