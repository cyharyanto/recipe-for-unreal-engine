---
name: build-unreal-worlds
description: Build a believable place in Unreal Engine from a plain-language description, and carry it on until it holds - research, layout as data, generated geometry, materials, planting, light, sound, walking, blind review and a filmed walk. Use when someone wants a street, building, village, landscape, film set, architectural walkthrough, game level or any other world in Unreal, wants an Unreal scene to look real, or wants a film or stills of one, even if they only say "build me a place". Use it as well at every later step of such work, before you answer - a remark about something in the place, a review that came in, an import, check or render that ran, or the question whether it is finished.
license: MIT
compatibility: Needs Unreal Engine 5.8 or newer on Windows, WSL with Python 3.10+, uv, and a graphics card with hardware ray tracing. The agent has to be able to look at images. Tested only with Unreal 5.9, WSL2, an RTX 3090 and Claude Code.
metadata:
  repository: "https://github.com/cyharyanto/recipe-for-unreal-engine"
  version: "0.0.0"
---

# Build worlds in Unreal Engine

The person describes a place. You build it, check it, and show it. They judge how it feels; everything technical is yours.

Paths are relative to this skill's folder. A finished world to learn from is `examples/store-corner` in the repository named above.

## How to take this advice

This recipe has opinions, and the person decides what good is.

- **An outcome is what to aim for.** It stands under "what should hold". When the person wants something else, their wish becomes the outcome: a frightening film may need a camera that shakes.
- **A way to reach it is our suggestion.** Tools, numbers and examples are where we would start, because they worked once. Take another way when it serves this world better, and check it against the same outcome.
- **Say what you would choose, and why.** A clear suggestion helps the person more than a list of possibilities.
- **Limit:** the person's computer, their privacy, other people's rights and an honest report are promises. No style changes them.

## What makes a place believable

Belief breaks where things join. Of the faults that people named in the first world built with this method, most were joins: a boundary without a break, paving that met on a diagonal, a pipe that stopped short of its gutter. Light and resolution were fine each time. So ask of every part: **who made this, how did they fix it, and what does it touch?**

- **Research how things are built, as well as how large they are.** How pavers take a corner, how a fence ends at a wall, how water leaves a roof.
- **Give wear a cause.** Water runs down, feet polish a threshold, dirt gathers where a broom does not reach.
- **Give the landscape the care of the building.** Reviewers name a smooth hill with evenly spread plants before anything on the house.
- **Prefer uneven, dirty and slightly wrong** over smooth, regular and clean.

## Two eyes: far, then near

A scene needs both, in this order, at every stage and again before every long render. Each one finds what the other cannot.

| | Far: the whole | Near: every part |
|---|---|---|
| Asks | Is it the right place, hour and mood? Does it make sense, and does it feel as it was meant to? | What holds this? What does it touch? Does it go through something? Would it move? |
| Looks at | the draft film, the overview, the eye-level views | each rest of the camera in full quality, cut into close views |
| Tools | `film.py render ... preview`, `look.py`, fresh eyes | the world's own `scene_checks.py`, `joins.py`, `microscope.py`, `film.py spot` |
| Has found | two lights that read as two places, a sad mood, a post behind a head | an arm through a board, a lantern held by nothing, candles beside their twigs |

**What moves is looked at over time as well.** A car, a walker and an animal's head can be right in every picture that you took, and wrong between two of them. `references/reviewing.md` says what should hold, under "Along the way".

**Far comes first,** because a new light or another path undoes work on details. **Near is not optional,** because a scene that passed from afar still had some hundred faults up close. Anyone can place models in an engine. The care for the last centimetre is what people see, often without knowing why.

## The way of working

### 1. Agree on the place

Look at any reference pictures first. Then ask one short round of questions, at most four, each with concrete choices and your suggestion first. Ask what would send the work another way:

1. **What is it, and what matters most in it?** The one building, the view, the crowd.
2. **How real?** Like a photograph, like a painting, like a toy; as the place is, or as it could be.
3. **How good, first and in the end?** The table below has the choices.
4. **What may it take, and how do you want to take part?** An evening or a week, and whether they look at every version or hear from you when it is done.

What they have said already is not asked again. How worn a wall is, or how many people there are, is easier to say with something to look at, so keep such questions for step 4. Write down what was chosen and what was left to you.

| How good | What it is for | What you make | What it leaves out, and you say so |
|---|---|---|---|
| **A sketch** | to find out whether the idea is right | the whole place in true sizes and plain colours, and a walk through it | materials, wear, small things, the blind review |
| **A draft** | to feel the place, and to decide what deserves more | the main materials, the light, what moves, a first review | the last centimetre, full quality |
| **Finished** | to be shown | everything in this guide, as far as this computer goes | nothing that you know of and have not named |

**A first version is a sketch or a draft, also when the end is to be the best that this computer can do.** Each one builds on the one before, so nothing is lost by starting small. When a sketch is all they want, it is finished as a sketch. The answer goes into `intent.json` under `aim`, and it may change at any time.

**Write down what they mean, in their own words.** `intent.json` in the world folder holds each wish as it was said, how you understood it, what a program has to measure about it, and what a reviewer has to judge. It also says who is there and what rules the world keeps: a person on a street, an ant under a leaf, an eagle, somebody adrift among moons. Show them your reading, because a wrong one is cheapest to correct now. `references/intent.md` tells how, with four worlds as examples. Everything you check later is held against this, and whatever they notice later becomes a new line.

Settle what "finished" means, because it decides when you may stop. When the person has said it, as in "until somebody who grew up there would recognise it", it is a line of the intent:

| Purpose | Finished means | Known so far |
|---|---|---|
| Architecture | the space, its light and its materials read as real at walking pace | built once |
| Film or stills | the frames that will be shown hold up, far and near, also in motion | filmed in two places |
| Game | it plays well at its frame rate, with clear routes and solid ground | open: ask more, promise less |

Reference pictures set the mood. Invent an original place, unless the person owns or asks for a real one. A real place keeps the names and landmarks that people know it by, and what the world is for decides whose permission is needed first.

For a real place, an imagined world, a place from history, or one that may grow into a living city, `references/kinds-of-worlds.md` has advice worth a look at this point. It recommends and does not require.

### 2. Make the project

`references/setup.md` has the commands. The world's facts stay in a world folder, and the heavy Unreal project lies elsewhere. Use the project's own editor, on its own control port, so that an editor the person has open stays untouched.

### 3. Write the place as data

- `intent.json` holds what the person means, from step 1.
- `world.json` holds what stands where: streets, buildings, boundaries, sun, views. Everything has an ID.
- `dimensions.json` holds every size in millimetres, with how it is known: `sourced` (you opened the document), `derived` or `estimated`.
- `joins.json` holds what must meet what.
- `assets.csv` holds every asset with its author, licence and origin. Read `references/assets.md` before you add one.

Research only the sizes this place needs. When a short search finds no good source, estimate, and say so.

### 4. Find the place together, in rough versions

What should hold: **the person sees the whole place early and often, while a change still costs minutes.** Nobody can say everything they mean beforehand. They see it when something stands before them, and each time they see something else. So these rounds are how the wish is found out, and a remark is what they are for.

1. **Start in grey.** Generate plain shapes at true size and go through them as the viewer does: for a person on foot at eye level, 1.65 m. Look for proportion: a street of 4.2 m was reasonable on paper and a plaza at eye level; 3.5 m read as a street. Show it, and wait for their word.
2. **Then make the whole of it rough, before any part is fine.** The way from beginning to end, with first colours, light and whatever moves, as a quick film that runs, or to walk through. Stills hide what a walk shows.
3. **Say what is rough on purpose,** in a line: "the people are placeholders, look at the route and the light". Then their remarks go where they help.
4. **Ask one or two open questions:** what is most unlike the place you have in mind? What is missing? "Do you like it?" brings a yes and little else.
5. **Write each remark down as a line of the intent,** in their words. Look for the same thing elsewhere before you answer, because one remark mostly stands for a kind.
6. **Show the next version soon,** and say what changed because of them. A few hours of work between two versions is much. Gather small repairs, and load and place again only what changed: in one city street the setting up took longer than all the rendering.

**Go on to step 5 when the remarks turn from what the place is to how well it is made,** or when they say so. When they have asked you to carry on by yourself, make the same versions and send each one, keep it as a point to return to, and go on without waiting. These rounds do not count against the review budget.

*For example: in a city street that an agent built, it came up after half an hour how real the place should be, and after fourteen hours that it should go to the limit of the graphics card. The person saw a first short film after eight hours, and asked after eighteen for a rough one of the whole walk. Each version they watched brought remarks that no question had: people who slide, riders with nothing to do, a flag that did not fit the wind.*

### 5. Finish it, one step at a time

Work through ground, buildings, boundaries, planting, props, light and sound. After each step:

1. **Check** the geometry: the world's own checks, then `scripts/joins.py`.
2. **Import** it, and look with `scripts/look.py`: from above, at eye level and close up. `references/building.md` tells how a world gets into Unreal, and what its level has to hold.
3. **Measure the finished scene against the intent.** You write the code for it, in the world's own `scene_checks.py`, because only you know what was meant. `scripts/scene_check.py` reads the level as it stands and moves, runs your checks, and then breaks the scene in secret to see whether they notice. Nothing is rendered for this. `scripts/microscope.py` looks at the parts within a model.
4. **Go through the picture part by part.** For each visible thing: what holds it, what feeds it, does its material belong to it? Whom does it serve, and could it, the way it stands and points? Judging the picture as a whole hides faults that are in plain sight.
5. **Write down** each finding, and close it: fixed, disproved or open.

**One agent changes the scene.** Others research, write and review.

As soon as the first detailed pieces stand, render a preview walk with `scripts/film.py`. It takes about a minute and passes close to nearly everything.

**Let fresh eyes see it at that point too,** on three or four stills, while a wrong direction is still cheap to change. That is the first round of step 6. From then on, work through what they name before you add new things, and look at the same place again after each repair. Hours of new work on top of an unseen fault carry the fault along.

`references/building.md` tells how the pieces are made and what goes wrong.

### 6. Let fresh eyes judge

Read `references/reviewing.md`. Give a reviewer who has not seen the work your pictures mixed with real photographs, and ask which are which. Expect to be caught, and take the reasons as your list. Then let one walk through it, with the pictures in order as the viewer would see them, from `scripts/film.py walk`, and the brief that `scripts/intent.py brief` writes: first, cold, where this is and what it feels like; after that the person's own words, one by one. Write each answer down with `intent.py verdict`.

The list is the next round of work: take the worst first, and go back to step 5. "When to go on, and when to ask" below says when the rounds end.

### 7. Show it honestly

When the reviewer or the person is satisfied, deliver the pictures or the film, how to walk through it, and three short lists: what was tested and how, what still looks fake with the worst first, and what is only estimated. Then the person decides what comes next.

## When to go on, and when to ask

What should hold: **the work goes on until it is good, the person always knows where it stands, and they are asked only what they alone can answer.**

**The work is finished when a reviewer with fresh eyes, or the person, is satisfied** that the intent from step 1 holds, as well as its `aim` asks. A sketch is done when the person knows what they wanted to find out. `scripts/intent.py show` tells for each line who has looked after it since the last change, and which one nobody looks after. Until then a failed review is the start of the next round. Besides a word from the person and their look at the grey shapes, only two things pause it, and you say which one it is:

- **A limit is reached:** the review budget, another limit that the person set, or one of the computer, such as a disk that is nearly full.
- **Everything that is left needs the person.** As long as something else is open, ask your question and work on that.

**The review budget is three rounds, unless the person sets another.** One round is a review by fresh eyes and the work on what it found. Tell them the budget at the start. They can name another number, a time, or no limit at all, and change it on the way. When the third round is done, a last review tells where the place stands. If it still fails, pause: show how the verdict changed from round to round, what is still in the way, and what more rounds would work on. The person decides whether to add some.

**When a round changes nothing, change the way.** The same reasons twice in a row mean that the method is at its end, and the work is not. Look up how others do it, take another model, material or light, or build that part anew.

**Tell the person how it goes** after every round, and in between when a round is long. The work goes on while they read:

- **Done:** what is new since the last report, with a picture.
- **Not yet done:** what is still open, the worst first, and what you are working on now.
- **Is it getting better?** Say which round this is, as in "round 2 of 3", and compare with the one before: which reasons of the reviewer are gone, which remain, which are new. When nothing has moved, say so, and say what you will try instead.

**When the person says stop, stop in a state that works.** Start nothing new. Bring the step in hand to its nearest safe end, or take it back to the last state that worked. Then the project opens, the facts and the scene agree, everything is saved, and no render or helper is left running. Say what is in, what is half done and where to go on. When they need it to end at once, end at once, and say what was left open. The same holds for every pause. Save such a state after every step, so that a crash or a full conversation costs one step at most.

| Decide, do it, and tell it afterwards | Ask first |
|---|---|
| the order of the work, and which fault comes next | what the place is, when two answers would make two different worlds |
| looking whether a tool or a model is there and would work | installing, buying, signing in, accepting terms |
| switching on a part of the engine that is already installed, in this project | settings of the computer, or anything in the person's own editor |
| sizes, colours and places that one number changes back | deleting or replacing what the person made |
| another round, another review, another preview | publishing, or sending something out of the computer |

- **Bring questions together,** each with what you would choose. Then do what needs no answer.
- **"Shall I go on?" answers itself** when the check still fails. So does a list called "next" that holds only your own work.
- **An aim that is out of reach is still a direction.** Say once how far you expect to come, then go as far as you can.

## The tools

Every tool explains itself with `--help`, or at the top of its file.

| Tool | What it does |
|---|---|
| `scripts/doctor.py` | checks what the computer has and says how to get what is missing |
| `scripts/new_project.py` | makes an Unreal project, with the walking template copied from the user's own engine |
| `scripts/ue.py` | starts the editor, runs Python inside it and calls its tools; a command that changes the editor is refused in another project, and does not start while somebody plays |
| `scripts/fetch_assets.py` | downloads the Poly Haven assets in `assets.csv` and checks them |
| `scripts/asset_list.py` | checks origin, label, training consent, and the original and prompt behind AI media |
| `scripts/kit/` | meshes with named pieces, stones, timber and pipes |
| `scripts/joins.py` | measures whether the parts that belong together meet |
| `scripts/microscope.py` | finds parts that nothing holds and parts that go through others |
| `scripts/editor/import_meshes.py`, `import_scans.py`, `plant.py` | bring the generated meshes and the scans into Unreal, and plant them |
| `scripts/editor/visitor.py` | turns the template's character into somebody who walks quietly through the place |
| `scripts/restart_check.py` | compares the level before and after a restart of the editor, and names what Unreal forgot |
| `scripts/monitor.py` | records the card and the memory during renders, and `report` tells how the last one went |
| `scripts/look.py` | pictures of the views in `world.json`, side by side |
| `scripts/film.py` | a walk or several shots, filmed once and cut to 16:9 and 9:16 |
| `scripts/editor/check_moving_materials.py` | finds what moves without saying how far, before pieces of it vanish; runs before every film |
| `scripts/light_check.py` | measures how much brighter the shade is with global illumination than without |
| `scripts/editor/frame_rate.py` | frames per second at each eye-level view |

When you do a job by hand for the second time, make it a tool with a test. **Before a long job starts,** know which question it answers, how long it takes, and that a cheaper look could not have answered it.

## What to read when

- `references/setup.md`: before the first command, and when the editor does not answer.
- `references/kinds-of-worlds.md`: when the place is real, imagined, historical or meant to grow. Advice, to use as it fits.
- `references/building.md`: before you generate geometry, plant or make materials.
- `references/assets.md`: before you use anything you did not make, and before you make any media with AI.
- `references/reviewing.md`: before you call a stage finished.
- `references/filming.md`: before the first preview walk, and before you put people from a photograph into a scene.
- `references/time-and-hardware.md`: before the first long render, and when something takes longer than it should.
- `references/lessons.md`: at the start of a session. Add to it what surprises you.
