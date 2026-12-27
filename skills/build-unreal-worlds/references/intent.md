# From what the person means to checks that hold it

What should hold: **every wish of the person is looked after by a program, a reviewer or both, and you can show which.** The recipe cannot know what they mean. You can, because you talked with them. So you write the checks for their world, and the recipe brings the helpers and tells whether your checks are any good.

## Write the wishes down

`intent.json` lies in the world folder. `scripts/intent.py` explains every field; the store corner has [one to look at](../../../examples/store-corner/intent.json).

- **Keep their words** beside your reading. A reading can be wrong, and then the words are still there.
- **Split each wish in two.** What can be measured goes under `measured`, in words that name what a program has to find. What only eyes can judge goes under `reviewer`, as questions. Many wishes have both.
- **Show it to them** before you build. Correct your reading, and leave their words as they are.
- **Let it grow.** "The fountain seems still" is a new line, and from then on it is checked each time.
- **Write down how good it is to be.** `aim` holds three answers of the person: `now`, what this version is for, `in_the_end`, and `limits`, what it may take. The reviewer reads the first two, so that a sketch is judged as a sketch. When the aim rises, earlier verdicts no longer count.

A wish such as "a busy street with everyday imperfections" becomes: *measured:* people walk at different paces, some stand, nobody passes through anything, no two stay side by side for the whole walk. *Reviewer:* does the street feel alive, or staged?

## What is each thing for?

A thing can be there, held, still and in nobody's way, and yet it could never have worked like that. People see this at once, because they use such things every day. So go through the kinds of things in your world before you call it finished, and ask of each: **how would this really stand, point and be fixed here, whom does it serve, and could it?** The answer becomes a line of its own.

| Seen by a person | What the thing is for | Measured as |
|---|---|---|
| A pole that runs across the name on its sign | to be read from the pavement | all of the plate can be seen from there: `seen_from` with the other parts of the sign |
| A traffic light that shows its back to the drivers | to stop those who wait | it looks at the stop line: `turned_to` |
| Tube lamps that stick out through the wall of a bus stop | to light the platform, fixed to its ceiling | none is in the wall, each touches the ceiling, also where the building bends |
| A rider who waits with both feet in the air | a foot holds the motorcycle while it stands | one foot is on the ground: `joint` and `below` |
| A bench with its back to the street | to sit and look at the street | its front looks there: `turned_to` |
| Riders who wait and do nothing, sellers with hanging arms | they are there for a reason, and pass the time as people here do | each has something to do: a telephone in the hand, a broom that reaches the ground and moves |
| Fingers that close over the screen of a telephone | to be looked at while it is held | its screen faces the eyes, and nothing covers it |
| Somebody who slides instead of walking | the foot that carries the weight stays where it lands | between two close moments the lower foot moves far slower than the body: `joint` |
| A flag that stands out stiffly while the trees hardly stir | everything here is moved by the same wind | how far the cloth reaches out from its pole, beside what the leaves do |

**Ask it of people too: what is each one doing here, right now?** And ask what the things of one place share. Flags, leaves, smoke, water and clothes tell of one wind; shadows and sky of one sun; coats and puddles of one weather. Each can look right alone and disagree with the rest.

One such fault is a kind, and seldom alone. When the person names one, ask the same question of every other thing before you answer them. After one remark about a rider and a traffic light, an agent found seven more in its street this way, from side stands that were down on moving scooters to signs that faced the wrong people.

A shape that is printed in life, such as the bar on a sign, is flat. One that stands out like a relief shows that it was built. That is for a close look.

## Whose eyes, and which rules

The same way of working serves any world, because the intent says who is there and what holds. A gap counts when this viewer would see it from where they are.

| | A street | Among moons | An ant under a leaf | An eagle over a valley |
|---|---|---|---|---|
| Viewer | walks, eyes at 1.65 m | drifts, comes within 2 m of things | walks, eyes at 2 mm | flies, comes within 30 m, 2 m wide |
| Sees a gap from | 10 mm | 12 mm | 0.01 mm | 18 cm |
| A rule to measure | whatever stands is held by the ground | what is tied stays tied, orbits do not cross | crumbs rest on the leaf; the leaf bends and does not break | the land has no edge and no pattern that repeats |
| Right here, a fault elsewhere | leaves lie across things | everything hangs free | a drop of water stands like a dome | a house hovers by a hand's width |
| For the reviewer | would you know this place? | is it silent, hard-lit and vast? | do you feel small? | do you feel the height? |

`joins.py`, `microscope.py`, the helpers and the film tool take the viewer's size from `intent.json`. Nobody has built one of the last three yet. Unreal may need an ant's world built larger than life; try that early.

## Write the checks

`scene_checks.py` lies beside `intent.json`. Each function looks after one line, asks the scene, and yields what is wrong:

```python
from scene import check

RIGHT_HERE = {"is gone: Grass *": "one tuft among thousands is not missed"}

@check("alive")
def nobody_stands_like_a_statue(scene):
    for person in scene.all("Person *"):
        if person.is_frozen:
            yield scene.finding("stands frozen", person)
```

`scripts/scene.py` holds the helpers and explains each one:

| To ask | Helper |
|---|---|
| Is it there, and how large is it? | `scene.all(...)`, `thing.size`, `scene.box`, `scene.place` |
| Does something carry it? | `held, loose = scene.held(by, among)`, `scene.touch` |
| Is it in something else? | `scene.near` for the pairs, `scene.overlap` for how deep, `scene.buried` |
| Is its way free, at every second? | `scene.on_the_way(mover, others)` |
| Does it move, stir in the wind, or run like water? | `thing.is_frozen`, `thing.stirs`, `thing.runs`, `scene.speeds` |
| Do the feet stay on the ground? | `scene.joint(person, "foot_l", second)` |
| Can it do what it is for? | `scene.turned_to`, `scene.seen_from`, `scene.below`, and `thing.parts` for the parts of one model |
| Would the viewer see it from here? | `scene.notices(where)`, `scene.nearest(thing)`, `scene.eyes` |

A painted plant is called after its actor, its model and its number, as in `InstancedFoliageActor0/grass_large 881`, and `scene.all` also takes the name of a model. Without a film there is one moment, `scene.eyes` is empty, and every gap is judged as if the viewer stood beside it.

They only measure. Whether a thing may hang in the air is for your world to say. It is ordinary Python, so whatever else your world needs, you can compute.

```sh
S=skills/build-unreal-worlds/scripts
uv run $S/scene_check.py read 0.2 "foot_*"   # the finished level, every fifth of a second, with these joints
uv run $S/scene_check.py run                 # your checks
uv run $S/scene_check.py prove               # are they any good?
python3 $S/intent.py show WORLD              # which wishes hold, and which nobody looks after
```

Reading asks the editor for shapes and places; it needs neither a render nor the graphics card. The rest runs outside of Unreal. Read again whenever the level has changed.

## Know that they are any good

A check that looks busy and sees nothing passes every time. So `prove` breaks the scene on purpose, in secret and differently each time: it lifts things into the air, sinks, enlarges, turns and removes them, pushes one into another, stops what moves and puts something in its way. Whatever your checks miss is listed. For each one:

- **Write the check** when the person would have minded.
- **Say why it is right here** in `RIGHT_HERE`, when they would not. The reason is printed each time, so a poor excuse shows.

What has a finding already is not used for this, so mend the world first and prove again afterwards.

*For example: in a city street, `prove` was run with five other seeds. Three of them brought up something that no check had asked about, among them a bush that had sunk into the ground. In the last run the checks noticed 31 of 36, and each of the other five had its reason, such as one plant missing among seventeen thousand.*

It cannot try what only your world has, such as a statue on the wrong pillar. For a line like that, break the scene yourself: `scene.but(things)` is the same scene with other things in it, and `thing.changed(shape=..., places=..., runs=False)` is a thing with something else about it. A place is a row of ten numbers: x, y, z, the four of the turn, and the size along each axis.

**Every finding is looked at.** A check has faults of its own. When a finding surprises you, measure that one thing in another way before you change the world for it, or the check.

## What this cannot see

- **A long film with a crowd in one go.** 496 moments with 130 dressed people filled all the memory that Windows could give, 111 GB, and the editor crashed. Read with longer steps, such as `read 2`, in an editor that was just started, and watch the memory. The [roadmap](https://github.com/cyharyanto/recipe-for-unreal-engine/blob/main/ROADMAP.md) has the repair.
- **People and animals are read in the pose of the first moment,** and moved along with their place. Follow their joints for what the limbs do. A pose may follow its place one frame late when it is read at once: in a street with a crowd, feet seemed to move at 5 to 13 m/s until each pose had time to settle.
- **How far a material moves a surface** is what the material says of itself. Whether it looks like wind is for eyes.
- **Smoke, sparks, light and sky** have no shape here.
- **A painted plant of very many triangles** is read as Unreal's coarse stand-in, and 40 of each kind are looked at.
