# Filming a walk

```sh
uv run scripts/film.py path WORLD              # check the pace, clear the path, put the camera in the level
uv run scripts/film.py render draft preview    # game quality, nearly as fast as it plays
uv run scripts/film.py sheet draft
uv run scripts/film.py spot draft 2 14.5 30    # these seconds in full quality, cut into close views; --size 2880 looks closer
uv run scripts/film.py render take1            # about two frames a second; add 3840 for 4K
uv run scripts/film.py render take1 --in-sections 20    # the same for a long film: a crash costs 20 seconds of it, and not the night
uv run scripts/film.py encode take1 WORLD
uv run scripts/film.py check
```

- **Three stages, and the long render comes last.** The *draft* answers for movement, story, light and timing. The *spot check* answers for every part, at each moment where the camera rests. The *final* runs once, when both have passed and the person is content.
- **One camera, two formats.** The camera is square. The wide and the tall film are cut from the same frames, so they show the same moment. **Look at every rest in each format.** What stands in the middle of the tall picture may lie below the edge of the wide one.
- **Plan in seconds and metres.** In `film.json`, `path` says where the walker is and `look` what they look at. A calm walk is about 1 to 1.4 m/s, with a pause where there is something to see.
- **Know early how long it takes.** `render` tells every minute how long the rest takes. When that is far more than a small trial promised, end the render with `film.py stop NAME` and find out why.
- **Every material compiles before a long render.** Unreal goes on without one that does not, and draws something plain in its place. It names it only in its log. `render` and `spot` read that log and stop at the first one, so a `spot` of the places with new materials is the cheap way to know.
- **The path is tested in the level.** `path` puts the eye above the real ground, as high as the viewer's, and reports anything that a shoulder would hit.
- **Spend the time on what is good.** Turn towards the strongest view, and pass the weakest one quickly.
- **Aim at where things really stand.** A generator or a planting tool may move a thing to the nearest free spot. Read its place from what was made, and not from what was asked for, or the camera rests on empty ground.
- **Nobody keeps the camera company by chance.** Somebody who walks the same way at the same pace stays in the picture for the whole film, and the viewer waits for a story about them. Give them another pace or another way.
- **Watch the first frames.** Plants and textures need time to load; the renderer warms up for that.
- **The film looks better than the live scene,** because every frame gets twelve samples. Say so when you show it.
- The sound is the world's own. Add footsteps only when they are good. For more than that, see the part on sound below.

## A long film, rendered in sections

**What should hold:** a crash costs one section, and nobody who watches the film can tell where the sections join.

`render NAME --in-sections SECONDS` closes the project's editor and starts it again before each section, because an editor wears out. It keeps every section that is finished, tries again after a crash, and goes on where it ended when the same command is given again. It stops at once when a material is broken or somebody plays. `film.py stop NAME` ends it and keeps what is there.

- **Everything that moves reads the clock of the film.** Unreal's own time starts from zero with every render. Flags, leaves, water and screens that follow it jump at each join. In a material, use `in_editor.film_clock(material)` in place of the node `Time`, and keep people and traffic inside the film's own sequence. The tool names the materials that still keep a time of their own before it renders the first section. A world from before this change gets it for its plants with `import_scans.py remake`.
- **What simulates cannot be joined.** Cloth, hair and sparks that Unreal works out from one frame to the next begin anew. Move them by a function of time, or put the join where they are out of the picture.
- **The first pictures after a start are thrown away.** Shapes are coarse in them and people stand in their rest pose, so each section begins half a second early.
- **Look at the joins before the long night.** Render a draft of the whole film with `preview --in-sections`, and look at the last picture of each section beside the first of the next. Look at the one part of the picture that moves the most.
- **Between two runs of one film the scene stays as it is.** The tool refuses frames that are older than the camera path or have another size. It cannot see that a wall was moved.
- **Choose the length by what you can spare.** Each section costs a start of the editor and the loading of the world, some minutes in a large one. A section of half an hour's rendering keeps that share small.

## How the camera moves

**What should hold:** the film is smooth to watch, and the point of view changes steadily over time. At every moment the viewer knows where they are, what they are looking at, and how they came there.

How to tell:

- **Every movement has a reason** that you can say in a few words: it shows, it follows, it comes closer, it reveals.
- **Speed grows and fades.** Nothing starts, stops or turns with a jerk, unless the story wants one.
- **The eye has time.** Somebody who sees the draft for the first time can say what each part showed, and can draw the way roughly on a plan.
- **Time runs evenly within a shot.** The walk, the wind and the people keep one pace. Where time jumps or slows, the viewer can tell that it was meant.

The basic movements of cinema are proven ways to get there. Choose the one that says what this moment needs, mix them, or find your own:

| Movement | Good for | In the plan |
|---|---|---|
| Resting | letting the eye explore, a formal picture | the same place twice in `path`, and `"hand": 0` for a tripod |
| Turning on the spot (pan, tilt) | showing how things lie to each other, looking up at a tower | `path` rests, and `gaze` goes from point to point |
| Coming closer, or drawing back | drawing attention to one thing, or showing where it belongs | `path` leads to the thing or away from it, and `gaze` stays on it |
| Passing alongside | a row of shops, a feeling of depth as near things pass before far ones | `path` runs beside, and `look` runs with it |
| Going round | the shape of a statue or a tree | `path` curves round, and `gaze` stays on it |
| Walking as a visitor | being there | `hand` between 0.2 and 1 |
| Rising or sinking | arriving, leaving, the size of a place | for a viewer who flies or drifts, `path` holds the height too: `[seconds, x, y, z]`. A walker keeps the height of the eyes above the ground |

One movement at a time is easiest to follow.

### Where we would start

A plan can say how the camera moves. Without these it walks like a person with a camera in the hand. The last column made a calm film; a chase or a dream will want other numbers.

| In the plan | Meaning | A calm film |
|---|---|---|
| `hand` | how much it moves by itself: 1 in the hand, 0 on a tripod | 0.2 |
| `rest` | how alive somebody is who stands and looks: weight, breath, a drifting head | 1 |
| `gaze` | in place of `look`: `[from, until, x, y, z]`, a point on which the eyes rest while the feet walk | one point for every thing worth seeing |
| `ease` | seconds over which a start, a stop or a turn is softened | 0.6 |
| `shutter` | the part of each frame that the shutter is open; more is softer | 0.75 |
| `brighten` | opens the exposure in deep shade, as a camera would: when it starts and is full, when it fades and ends, and how much | a little, and only where the shade needs it |

- **Sixty pictures a second are smoother and take twice as long.** Set `"fps": 60`, and keep the time for which each picture is exposed: half of a frame at 30 lasts as long as a whole one at 60, so `"shutter": 0.5` becomes `1`. A film at 30 comes out of the same render when every second picture is left out.
- **Stop where there is something to see.** Give each main thing two to four seconds in which the place and the look both rest. The eye needs them more than it needs another view.
- **Turn slowly.** Below about 50 degrees a second a turn reads as looking; at 97 it was only a blur. `path` prints the fastest one.
- **Turn on the way.** A turn hides well in a walk, and a stop is for looking.

## What moves in the picture

- **What can move is seen to move.** Flags and leaves that hang dead still in a wind are noticed at once, and so are animals that only breathe. Judge it in the picture and not in the settings: take the camera's own movement out, and measure what is left. A nod of two centimetres was there in every frame, moved four pixels, and nobody saw it.
- **It moves the way its body allows.** Something is held and something is free. *For example: paint into the mesh how freely each point hangs, nothing at the root and most at the tip, and let the wind move it. Give an animal a joint at the neck, so that it looks, holds, and looks elsewhere, each at its own pace. A flame leans and flickers, and so does its light.*
- **It stays whole while it moves,** at the far end of the movement too. Unreal leaves out what it thinks is covered, and judges that by the place where a thing was before it moved. `film.py path` stops when a moving material does not say how far it goes.
- **Look at the ends of every movement up close,** and not only at its middle. `film.py spot` takes the seconds at which things are turned or bent the most.
- **One clock for everything that moves.** A still, a draft and the final show the same moment, with the same car at the same corner. Only then does a fault that was seen in the draft lie at the same second of the film, and a repair can be compared. *For example: make the sequences of the traffic and the people a part of the film's own sequence, and switch off their own start while a render runs. Bind the steps to each person by themselves, because parts with the same name in many people were once merged into one, and only one person walked.*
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

Write one plan for each shot, beside `film.json`, and render each under its own name. A plus sign joins them.

```sh
uv run scripts/film.py path WORLD shot_a.json && uv run scripts/film.py render a
uv run scripts/film.py path WORLD shot_b.json && uv run scripts/film.py render b
uv run scripts/film.py encode a+b WORLD
```

- **Plan each shot from its own first second.** `encode` takes `fps` and `brighten` from `film.json`, and counts `brighten` over the joined film.
- **Set the scene for each shot.** What stands there, the light and the exposure may differ, so a small script in the world sets them before the path is made.
- **Keep the story whole between shots.** What was there before the cut is still there after it, unless the story moved it. When something must have changed, let time pass: a slow fade can say so.
- **Put a formal picture on a tripod.** `"hand": 0` in the plan takes away the steps and the unsteadiness of the hand.
- **Keep one light for one walk.** Midday outside and evening at home felt like two different places, although only the sun had moved. When time has to pass, show that it does; otherwise light every shot alike.
- **Choose the mood with care, and ask somebody how it feels.** Sepia, scratches and a slow tune were meant as old and tender; to a viewer they felt sad. Warm colour and a lively tune told the same story happily.

## Passing from one shot into the next

**What should hold:** the viewer is carried from one shot into the next. They know why they are somewhere else, and nothing in the join pulls them out of the story.

Four things make that true, whatever the transition:

- **It has a reason in the story.** Something leads there: a look, a doorway, a photograph that is taken, an hour that passes. Without a reason, stay in one shot.
- **The eye keeps its place.** What the viewer looks at before the join and what they see after it lie at the same spot of the picture.
- **The movement goes on.** Direction and speed are the same on both sides. A movement starts from rest and comes to rest, with no jerk between.
- **It says the right thing about time.** Something quick reads as "now", something slow as "later".

Then choose a way that serves this moment, or invent one. These are examples:

| Way | Serves | How |
|---|---|---|
| A plain cut | a change of view that needs no comment | `encode a+b` |
| A join inside a fast turn of the head | one walk that is made in parts, and should look like one | end one part and begin the next in the same turn |
| A flight into one thing and out of another | a leap that the story itself makes | `spin`, below |
| A slow fade, or a circle that closes | time that has passed, or an ending | not in the film tool yet |

**See whether it held.** Compare the frames around the join: the picture should change there no more than between any two frames beside it. Then ask somebody who does not know where the join is.

### An example: a flight with a turn

In one film a portrait is taken, and the photograph takes the viewer along: the camera flies into the old camera's glass, turning, and comes out of its lens into the street. The join lies in the middle, where everything is a blur.

```json
"spin": {"into":   [-0.42, 4.5, 1.46], "from": 2.0, "fastest": 2.5, "until": 3.3, "turn": 270, "near": 0.17, "along": [1, 0, 0]}
"spin": {"out_of": [-0.82, 4.5, 1.43], "from": -0.5, "fastest": 0, "until": 0.8, "turn": 270, "near": 0.13, "along": [-1, 0, 0]}
```

- **The first line belongs to a shot that ends at 2.5 seconds,** the second to the shot after it. Both describe the same movement, each counted from the start of its own shot, with `fastest` on the join. The tool then gives both one speed.
- **`near`** is how close the camera comes, in metres, and **`along`** the side from which the thing is met squarely. When the thing fills the picture, the join is hidden.
- **Let the real camera make the flight.** Turning finished pictures was tried first. It put the middle in the wrong place, and had no depth and nothing beyond the edge of the picture.

## People from a photograph

A cut-out photograph lets real people stand in a scene. It is flat, so it holds for one kind of shot:

- **The camera faces it squarely, and rests.** Any movement, even straight in, shifts the things around a flat picture against it.
- **The light of the place matches the light of the photograph.** A studio picture is lit softly from the front. It looks pasted into hard sun, and at home in the open shade of a porch.
- **Look behind every head.** A post, a branch or an edge that seems to grow out of a head is the first thing a viewer sees. Move the people, or the camera.
- **Something real stands before the feet,** such as straw, a step or a hedge, so that they meet the ground.
- **Take the cut-out away for every other shot,** and count that none is left. Hiding it can leave its shadow or its reflection.
- **Limit:** photographs of people are private. They stay on their owner's computer and out of every repository.
