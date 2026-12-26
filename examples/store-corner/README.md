# The store corner

A street corner in an invented village of the 1800s in southern Australia: a cobbled street that climbs and bends round a rendered general store, a weatherboard shed opposite, a rail fence with two broken lengths of dry-stone wall, and a hill behind. It is just after midday in summer, and somebody has only now stepped away.

It is the first world built with this recipe, and it tests one question: can a person believe that they are standing there?

![The general store from the street, with its verandah, a bench, a barrel and flower pots](../../docs/images/shop.jpg)

## Build it

You need what the [main README](../../README.md#what-you-need) lists.

```sh
python3 skills/build-unreal-worlds/scripts/new_project.py /mnt/e/StoreCorner
python3 examples/store-corner/build.py --project /mnt/e/StoreCorner
```

On the tested computer this takes about 20 minutes, plus the download of about 1.7 GB. Every step prints what it did and stops the job when something is wrong; `build.py --help` lists the steps.

Then press Play in the editor. Walk with W, A, S, D and the mouse, hold Shift to go faster, and press Esc to leave.

A walk on film, in 16:9 and 9:16:

```sh
export WORLD_PROJECT=/mnt/e/StoreCorner
F=skills/build-unreal-worlds/scripts/film.py
uv run $F path examples/store-corner
uv run $F render take1
uv run $F encode take1 examples/store-corner
uv run $F check
```

Without Unreal, `build.py --out FOLDER check` makes the geometry and checks it.

To hold the finished level against what was asked for, with the editor open for the first line only:

```sh
C=skills/build-unreal-worlds/scripts/scene_check.py
uv run $C read 2
uv run $C run
uv run $C prove
```

## What is where

| File | Holds |
|---|---|
| `intent.json` | what was asked for, how it was understood, and who looks after it |
| `scene_checks.py` | what that means in numbers for the finished level |
| `world.json` | what stands where: street, buildings, boundary, sun, props, views |
| `dimensions.json` | every size in millimetres, and how it is known |
| `joins.json` | what must meet what |
| `assets.csv` | the third-party assets, their authors and licences |
| `surfaces.json`, `scans.json` | how surfaces look, and how plants are tinted and move in the wind |
| `scan_sizes.json` | the measured size of each scanned model, so that planting can be worked out without Unreal |
| `film.json` | the walk that is filmed |
| `place/` | `layout.py` with everything that follows from the facts, the generators for the grey-box, street, shop, shed, roofing, litter, planting, sign and sound, and the checks |
| `editor/` | materials, level and walk test, which run inside Unreal |

Mesh names begin with `GB_` for the grey-box and `CN_` for the finished piece. The generators are written as formulas with short names; the docstrings say what each one is for.

## How believable is it?

Three reviewers who had not seen the work were given its pictures mixed with real photographs. They picked out every render, at 96 to 99% confidence. The shop front was named the most convincing.

What still looks fake, worst first:

1. **The hill.** Shrubs and trees are spread too evenly, bare soil is smooth, and a few trees repeat.
2. **The dry-stone wall.** The stones are stacked rather than fitted.
3. **The grass** is more saturated than in photographs.
4. **The shed.** Its shaded side is flat and bluish.
5. **The wear on the shop** is an even mottle, without cracks or patches.
6. **The windows** show a painted curtain and a painted dark room.
7. **The sky** is an empty gradient.
8. **The sound** is wind and a distant sea made in code. It has no birds and no footsteps, and nobody has reported listening to it.

What its own checks found in the finished level, and nobody had seen before. All of it is open:

- **Trees stand beyond the edge of the land,** 1 to 3 m past it, some 160 m from the corner.
- **The basket hangs 1 cm above its crate.**
- **The flowers hang in empty pots:** there is no soil, and the stems touch nothing.
- **The bench stands backwards.** Whoever sat down on it would look at the wall. The picture at the top shows its back.
- **A broom goes 36 mm into the boards** that it stands on.
- **Some weeds and flowers beside the shop** have their foot above the ground, and two tufts of grass are three times as large as their kind.

Only the size of the paving stones comes from a document. Most other sizes are estimates, and `dimensions.json` marks them so.
