# How agents work in this repository

These rules apply to every agent that builds with this recipe or changes it, in any harness. `CLAUDE.md` links here.

- **To build a world:** follow [`SYSTEM.md`](SYSTEM.md) and the [skill](skills/build-unreal-worlds/SKILL.md).
- **The goal:** anyone can describe a world, and their agent can build it, check it and show it. Architecture, film and games all belong here. Judge a change by whether it brings somebody closer to the world they have in mind.
- **To change this repository:** follow this file.

## Standards

### How we build

1. **Every visible part meets what holds it, feeds it or borders it.** `joins.json` declares it, and the join check measures it.
2. **Every build step is seen far and near.** Far: from above, at eye level and early on in motion, for place, light, mood and sense. Near: part by part and up close, with the microscope check and the spot check, before any long render.
3. **One agent changes the scene.** Others research and review.
4. **Every finding ends** fixed, disproved or listed as open.
5. **Someone with fresh eyes judges whether the result is believable.**
6. **Effects are confirmed by measurement,** global illumination among them.
7. **Every size and every lesson says how it is known:** seen live, read or estimated.
8. **The person's own editor, edits and play session stay theirs.**
9. **Work is kept where it survives,** in a folder on the disk that the next session will find: scripts, notes, sources and downloads for research too. For a world, that is its own folder. For a change to this recipe, it is the branch, and a folder outside the clone for what stays private. This holds for every helper, and also where the assistant's own program offers a scratch folder. That folder often lies under `/tmp`, which may be in memory and empty after a restart.

### What we make and share

10. **Final images, video and audio come from a pipeline that can be inspected and repeated.** AI helps to build what goes in: code, models, vectors, MIDI. Each source is valid in its format, right in proportion or notes, and usable in ordinary tools.
11. **Media that an AI model outputs directly is the person's explicit choice.** It is welcome for what is derived, such as a voice, a gait or an expression. The file itself carries a label, and its original, its prompt and its tool are kept with it, so that others can review and redo it. **Limit:** the examples and pictures of this repository contain none.
12. **Third-party work is credited and linked to its source.** **Limit:** its files stay out of this repository. That includes Epic's templates and content, scans, fonts and reference photographs.
13. **Training AI on anyone's work requires their recorded yes, for that named use.** **Limit:** without it the answer is no, whatever the licence allows.

### How we write

14. **Text is plain and affirmative.** It says what to do and what holds. Negative wording marks a real limit. Short sentences first, technical detail after. Comments explain why.

Where a program can hold a standard, let it. Text is for what needs judgement.

## Everything here is public

Files, commit messages, pull requests, issues and logs are public and permanent.

- A person's own worlds, references and recordings stay with them. Bring the general lesson, and examples made for this repository. A picture of such a world comes in when its owner asks for it, with its credits.
- Keep personal paths, names, credentials and generated tokens out.
- What a session learns about building worlds belongs in the skill's [lessons](skills/build-unreal-worlds/references/lessons.md), through a pull request, where everyone can read it.
- A contributor's `Signed-off-by` line is a promise that a person makes. Leave it for them, and remind them of it. [CONTRIBUTING.md](CONTRIBUTING.md) says what it means.
- Credit the human author. **Limit:** no "generated with" lines and no AI co-author trailers.

## How a change gets in

**Through a pull request, always.** GitHub refuses direct pushes to `main`, and merges only when the checks have passed.

1. **Start fresh.** Update `main`, then make a branch named after the change: `feat/...`, `fix/...`, `docs/...`.
2. **Read first:** the README, the skill and its lessons. [ROADMAP.md](ROADMAP.md) lists what is wanted; when you finish an entry, remove it there.
3. **Keep one purpose per pull request.**
4. **Change the tool, its test and its text together.** The README belongs to it whenever a change alters what a person can expect, needs or has to do. A program that a script newly calls goes into `doctor.py`.
5. **Check it** at every level you can reach, and say which ones you reached:

   | Level | Command | Needs |
   |---|---|---|
   | Rules, tests, and the example's geometry | `scripts/check.sh` | Python; CI runs the same |
   | In Unreal | `examples/store-corner/build.py --project FOLDER` | Unreal, a graphics card, about 13 GB |
   | On film | `film.py`, as in the skill's `references/filming.md` | the built project |

6. **Review your own change** before anyone else reads it. Look for errors, for ways around these standards, and for what can be simpler.
7. **Open the pull request** when the person you work with has agreed to publish it. Use the template, in their voice. The title is a [Conventional Commit](https://www.conventionalcommits.org), such as `feat: film a walk in two formats`. Every pull request is squashed into one commit, with its title as the subject and its text as the message, so write it for someone who reads `git log` in a year: plain paragraphs and lists, free of tables, pictures, HTML and leftover template comments. Keep it true until the merge.
8. **The person merges.** What is pushed after that stays on its branch, and nobody is told. So look afterwards whether `main` holds all that the text promises, and bring what came too late in a new pull request.

## What a change has to respect

- **The skill is for every world, an example is for one.** What only the store corner needs lives in its folder. A setting that differs between worlds is data.
- **Facts are data with one home.** Sizes in `dimensions.json`, layout in `world.json`, joins in `joins.json`, sources in `assets.csv`. Meshes and levels are made from them.
- **The recipe measures, and a world judges.** What is right differs between a street, a dream and outer space, so a rule about the content of a world lives with that world. The recipe holds helpers, and the trial that tells whether a world's checks notice anything.
- **State what must hold apart from how it is reached.** Rules live in data and tests, and generators may change freely underneath.
- **Recommend, and leave the choice.** Advice on craft names the outcome, tells how to see whether it holds, and gives the way we would take as an example with its reason. What good looks like belongs to the person.
- **A failure stops the job and says what to do next.**
- **One way into the editor.** Whatever changes it goes through `Editor.run_script`, where the project and the play session are checked. A new command goes the same way.
- **A name says what the thing does or holds,** so that a reader knows it without opening it: `find_broken_joins`, `measure_gap`, `ground_height`.
- **Test properties of the place,** such as "the pipe reaches its gutter", over steps of the code.
- **The same facts give the same geometry.** Keep seeds fixed. When you tidy a generator, show that its output is unchanged.

## Standards this repository follows

- **[Agent Skills](https://agentskills.io/specification)** for `skills/`: the name matches its folder, the description says when to use it, `SKILL.md` stays under 500 lines, details go in `references/`, and everything the skill runs is inside its folder.
- **[Recipe format](https://github.com/introspection-org/recipes/blob/main/docs/recipe-format.md)** for the whole repository: `package.json`, `SYSTEM.md`, `agents/`, `prompts/`, `judges/`.

Read the current standard before you change the parts it covers. `scripts/check.sh` runs both official validators, and CI fails when one is missing.

## Where things are

| To change | Look in |
|---|---|
| The method | `skills/build-unreal-worlds/SKILL.md` and its `references/` |
| How the editor is driven | `ue.py` in the skill's `scripts/`, and `scripts/editor/` for what runs inside. What those scripts share is in `editor/in_editor.py` |
| Where things lie in a project | `project.py` in the skill's `scripts/` |
| Building blocks | `scripts/kit/` in the skill |
| What the tests share | `tests/support.py` |
| What the person means, and who is there | `intent.py` in the skill's `scripts/`, and `references/intent.md` |
| Checks of the parts | `joins.py` and `microscope.py` in the skill's `scripts/` |
| What a restart changes in the level | `restart_check.py` in the skill's `scripts/` |
| Checks of the finished scene | `scene.py` measures, `scene_check.py` runs and tries what a world's agent wrote. The checks themselves belong to each world |
| Filming | `film.py` in the skill's `scripts/`, and `scripts/filming/` for its parts |
| Rules on assets, AI media and training | `asset_list.py` in the skill's `scripts/`, and `references/assets.md` |
| The first example | `examples/store-corner/` |
| Whether the recipe helps | `evals/`: small situations, given to an agent with and without the skill |
| What CI enforces | `scripts/check.sh` |
