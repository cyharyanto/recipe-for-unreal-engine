# Where this goes next

Each entry says what should be true for the person who builds a world. The ways to get there are examples; a better one is welcome. Pick one, and open a pull request as [AGENTS.md](AGENTS.md) describes.

## Where the gap is

Two places are finished, and the second was built by an agent new to the project. Looking back over both, the agent's skill with Unreal's tools held it up least. In this order, as far as two places can tell:

1. **Noticing.** People still name what every check and reviewer has passed. Each find becomes a check or a question, and the next one is of a kind that nobody had thought of.
2. **Craft.** Hair, cloth, faces, people who wait, and ground with a history. Reviewers name these first.
3. **The way from a remark to the next look.** In the second place, setting up the level took more hours than rendering, often all of it again after a small change.
4. **The engine.** It forgets some settings at a restart, wears out over hours, and reads a large level slowly. Better versions will help everyone.
5. **The computer.** More memory on the card means more pixels and a denser crowd. It mends none of the first two.

## Next

**The recipe shows whether it helps.** What should hold: an agent with the recipe leaves fewer faults behind and knows better what it has missed, also in its worst run. Small situations have been tried, and [the result](evals/README.md) is mixed: a good model finds small planted faults without the recipe too, and with it asks better questions at the start. Nobody has measured whole worlds yet. An agent that is new to the project has finished a city street, with a person who steered. That shows that it can be done, and not what the recipe added, because nobody built the same street without it. *For example, in `evals/`, from cheap to dear:*

- *Long work. The same faults among thousands of things, after hours of other work, when nobody asks for them. That is where people found what agents had passed.*
- *Situations from others, because ours were written by the people who wrote the recipe, and a smaller model that goes on by itself after a failed review.*
- *Worlds. One small street, built several times each way within the same limits, and judged by people and by the critic. The worst results are compared, and how often "done" was said while faults were left.*
- *Fairness. Each agent runs in a fresh box that holds only what it was given. Leaks are blocked where that is possible, and otherwise detected and counted. The pass mark is written down first, and the result is published either way.*

**The skill alone takes a new world from its facts to a level that can be walked.** Today the sun, the views and the shared material that the tools count on are made by scripts of the first example, and a new world starts from a copy of them. *For example: a level builder and the shared surface material move into the skill, and what differs between worlds becomes data.*

**A small change reaches the level in a minute.** In a city street about 16 of 57 hours went into setting it up in Unreal, by the agent's own rough count, and often everything was placed again for one repair. *For example: each thing in the level knows from which facts it was made, and only what differs is loaded and placed again.*

**The level says what weighs.** Memory, triangles and textures are known for each thing, beside how large it ever gets in the picture. *For example: a report that names the heaviest things that the viewer sees least, as `references/time-and-hardware.md` advises by hand.*

**The checks of a finished scene see all of it, for any viewer.** They have carried the store corner and a city street of 2,438 things over 258 seconds, where they noticed 31 of 36 planted faults, and the agent gave a reason for each of the other five. Still open: 116 pieces of clothing whose shape could not be read, the pose of a walker at every moment, and a real world seen by somebody very small or very large. *For example: clothes on moving people are read in their pose.*

**A long street with a crowd can be read without filling the memory.** Reading 496 moments with 130 people took 111 GB and crashed the editor. The agent there read the shapes once and the moments in portions, let a frame go by after each and cleaned up after every ten, and then the memory fell. *For example: `scene_check.py read` does the same, tried on a street of that size.*

**A reviewer who is told what was meant finds more of what the person finds.** That is the reason for the new questions, and nobody has measured it yet. *For example: give one film to reviewers with the old questions and with the new ones, and count how many of the person's own finds each brings.*

**Every change is looked at up close before it gets in.** The close check is still too slow to run on the whole example each time. *For example: a faster check, or one that looks only at what changed.*

**Work goes on over many sessions and with several agents.** Each one finds what was decided, what is done and what is open. *For example: notes for the next session, and a folder plan for projects with several scenes.*

**A hillside holds up as well as a house.** The landscape is the weakest part of the first example. *For example: plants that grow where water, wind and grazing would let them, soil with stones and roots, and more species.*

**A dry-stone wall looks laid instead of heaped.** *For example: courses, through stones and copes, fitted face to face.*

**A window shows a room.** Today the curtain and the dark behind it are painted on the glass.

**A walk sounds like a walk.** Footsteps by surface, birds with a place to sit, and a person's ear on all of it.

## More kinds of worlds

**The same way of working serves a game.** Routes, collision, frame rate and packaging are checked as strictly as looks. Nobody has tried it here yet. In the city street with its crowd, nobody has walked freely or measured the frame rate.

**A film moves like a film.** One shot can carry the viewer into the next, with a cut or a flight so far. Still open: other transitions, such as fades, music in the film tool, lenses for each shot, light that a plan sets for each shot, framing for each format, things that move, and colours, lens and sound that belong to the plan and not to the tool.

**A place can be entered.** Interiors to the same standard as the street.

**One corner becomes a town.** Buildings come from rules that take a plot, a use, a wealth, an age and a condition, so that a street of twenty is twenty different houses.

**People and animals live in it.** A crowd that is seen from all sides has walked, eaten and waited in one city street, and holds at walking distance. Close up, hair, headscarves and long waits give it away. Animals that move, and models that may be published, are still open.

**Dream worlds are welcome.** A place may be made of jellybeans. Its joins, its light and its labels are held to the same standard.

## More setups

**Someone without this exact computer can build too.** Tested so far: Windows with WSL2, Unreal 5.9, an RTX 3090 and Claude Code.

- It runs on Windows without WSL, on Linux and on macOS.
- It runs on smaller graphics cards, and says what is lost.
- It works with other agents.
