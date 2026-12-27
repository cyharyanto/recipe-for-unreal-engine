# Build worlds in Unreal Engine with an AI assistant

*For AI assistants: open [`skills/build-unreal-worlds/SKILL.md`](skills/build-unreal-worlds/SKILL.md) and follow it.*

![A rendered general store with a timber verandah, on a cobbled street that bends round it towards a green hill](docs/images/corner.jpg)

*The first world built with this recipe: a store on a street corner, in an invented village. The place was described in words. The street, the buildings, the sign and the sound were made in code, the plants and props are free scans, and Unreal Engine rendered it.*

## What this is, in plain English

You describe a place. Your AI assistant plans it with you, builds it in Unreal Engine, checks it, and shows it to you. You can walk through it, take pictures, or have a walk filmed.

- **You decide what the world is, and how good it has to be.** The assistant asks one short round of questions: a quick sketch to try an idea, or the best that your computer can do? Then it shows you rough versions early, from plain grey shapes to a first walk, and you say what is not yet as you meant it. It finishes the place once it is the right one. Ask it to carry on by itself, and it does. It has opinions, says why, and leaves the choice to you. A real place keeps the names and landmarks that people know it by.
- **Your words are the measure.** The assistant writes down what you said and how it understood you, and holds the world against that to the end. A wish that nobody looks after yet is shown as such.
- **Programs find what can be measured.** Every pipe reaches its gutter, nothing hangs in the air that should not, no car drives through a planter at any second of the walk, and a sign can be read by those it is meant for. The assistant writes these checks for your world, and the recipe breaks the scene in secret to see whether they notice.
- **Fresh eyes judge the rest.** A critic who has not seen the work goes through the walk picture by picture, as somebody who is there, and says where this is and how it feels, and then whether it is what you asked for. You hear the verdict, also when it is bad.
- **It keeps going, and you know where it stands.** It works in rounds until the critic or you are satisfied. After each round it says what is done, what is not, and whether it is getting better. After three rounds it stops and asks, unless you set another limit. Say stop at any time, and it leaves everything saved and working.
- **Your own editor stays yours.** The assistant works in an editor window of its own, and waits while somebody plays.
- **It tells you what still looks fake,** what it has only estimated, and what nobody has tested.

It is meant to grow into a recipe for any world: architecture, films and games, real or dreamed, seen by a person, an ant or an eagle, from one quiet corner to a whole city that you can get lost in. Today it has finished one corner and filmed it twice, and an agent new to the project has finished a second place, a city street with a crowd. [ROADMAP.md](ROADMAP.md) shows what comes next.

Everything learned on the way is here, mistakes included. Take it, and build something bigger than we did.

## The second place: a morning in Jakarta

![A porridge cart with customers on red and blue stools, motorcycles waiting at the lights beside it, and towers behind](docs/images/jakarta-porridge.jpg)

*Bundaran HI, the roundabout in the middle of Jakarta. An agent that had never seen this project built it with the recipe, and a person who knows the place told it what was not right yet.*

| Up from the trains | The roundabout | Breakfast on the pavement |
|---|---|---|
| ![People come up the steps of an underground station beside a row of shops](docs/images/jakarta-station.jpg) | ![Two people photograph a fountain across a road full of motorcycles, with a column wrapped in scaffolding behind it](docs/images/jakarta-roundabout.jpg) | ![Customers sit at a food stall under a red and white umbrella while traffic passes](docs/images/jakarta-breakfast.jpg) |

These are frames of a film of four minutes, a walk from the station to the old hotel. More than a hundred people and hundreds of vehicles are on their way in it. It took 57 hours on one computer from the first message to the finished film, and for 12 of them nothing ran. The statue on the column is covered on purpose: its banner says that it waits for permission.

## What this adds to Unreal

**Unreal gives an agent the tools. This recipe adds the discipline.**

Since version 5.9, Unreal can connect agents such as Claude Code directly to the editor. They can build levels, run renders and look at screenshots there ([Epic's announcement](https://forums.unrealengine.com/t/unreal-engine-5-9-released/2880274)). This recipe stands on that work and drives Unreal through the engine's own control server. The two complement each other:

| With Unreal, an agent can | The discipline says |
|---|---|
| build almost anything | agree first on what the place is, and find out how such things are really built |
| look at the scene | look after every step, from above, at eye level and close up, and measure the whole scene over time |
| place and change objects | measure that every part meets what holds it, and stop when it does not |
| keep a project | keep the facts as data, so that the world can be checked, changed and built again |
| generate images and models | label what an AI model made, and keep its original and its prompt |
| render for hours | find faults with the cheapest look first, and stop when something is broken |
| finish quickly | hold it against what was asked for, line by line, and say what does not hold yet |

### Every fault teaches twice

What is not right yet is mended in this world. When it could happen anywhere, it also becomes a better guide or a better tool, so the next world starts further on.

```mermaid
flowchart TD
    wish["What you have in mind"] --> agent["AI agent"]
    agent --> tools["Tools that build"]
    tools --> world["The world"]
    world --> checks["Programs measure it"]
    world --> critic["Fresh eyes review it"]
    world --> you["You walk through it"]
    checks --> faults["What is not right yet"]
    critic --> faults
    you --> faults
    faults --> repair["Mend this world"]
    faults --> guides["Better guides for every world"]
    faults --> better["Better tools for every world"]
    repair --> world
    guides --> agent
    better --> tools
```

The way back into the guides and tools is a pull request, with a check wherever a program can hold the lesson. A person decides what goes in. *For example: one material that was broken without anybody noticing was mended in its street, and since then the film tool stops at the first one and names it.*

As the tools get better, the same discipline can build better worlds. It has now carried an agent that had never seen this project to a finished place, once, on a busy city street. The person had to steer all the way, and critics still found every render. In a first [comparison on small situations](evals/README.md), a good model found planted faults as well without the recipe, and asked better questions at the start with it. Comparing whole worlds comes first on the [roadmap](ROADMAP.md).

## About AI and art

The assistant writes sources: code, 3D shapes, layouts. Ordinary tools turn them into the picture and the sound, and anyone can open those sources, correct them and run them again.

Images, films and sound that come straight out of an AI model are a different thing. You may use them, for example for a dream world of your own. Generative AI is also welcome for what is derived, such as a voice from your text, or the way an animal walks from your footage. The file itself carries a label, and its original, its prompt and its tool are kept beside it, so anyone can review it or make it again. This repository contains none.

People's work is used to train AI only with their recorded yes. The licence of this repository is MIT, which leaves others free in what they do with its code; this is the wish that goes with it.

## What you need

- **Windows** with [Unreal Engine](https://www.unrealengine.com/download) 5.8 or newer
- **Templates and Feature Packs**, an option of the engine in the Epic Games Launcher; the walking person comes from there
- **WSL2** (Linux inside Windows) with Python 3.10 or newer and [uv](https://docs.astral.sh/uv/), which fetches everything else
- **git 2.42 or newer** in WSL, to clone this repository; it uses the newer SHA-256 format
- **A graphics card** of any maker with hardware ray tracing. 8 GB of memory or more is our advice; with less, start small
- **20 GB** free on a Windows drive for the example
- **An AI assistant** that runs commands and can look at images. Bring the one you like, with the model you like: the guides are plain text, and the tools are ordinary programs

Let the recipe look for itself. This checks your computer, says how to get what is missing, and changes nothing:

```sh
python3 skills/build-unreal-worlds/scripts/doctor.py
```

**Tested only on** Windows with WSL2, Unreal 5.9, an RTX 3090 and Claude Code. Other setups are untested.

## Start

1. In WSL, clone this repository and open its folder.
2. Start your assistant there and describe a place, for example: "Build me a small harbour at dusk, with one boathouse that I can believe in." Or start with the street you grew up in, and keep going.

To see the example first, follow [its page](examples/store-corner/README.md).

| Round the bend | Looking back |
|---|---|
| ![A field gate between a stone wall and the side of the shop, with a hill behind](docs/images/gate.jpg) | ![The verandah on the left, and a weatherboard shed across the street](docs/images/back.jpg) |

## How good is it?

Good at a glance and in motion, and not yet good enough for a hard look. Three reviewers were shown pictures of the corner mixed with real photographs, and they found every render. What gave it away most was the hill. The [list of what still looks fake](examples/store-corner/README.md#how-believable-is-it) is part of the example, and so are the [lessons](skills/build-unreal-worlds/references/lessons.md), mistakes included.

In Jakarta, reviewers knew the place at once, and found every render in each blind test, at least 95% sure. The finished film itself has had no blind test. Hair that sits like a cap, thick headscarves, people who hold one pose and thin, tidy traffic give it away.

**What is missing most is not control of the engine.** In that street the agent could work Unreal. What it lacked was the eye that notices, the craft of hair, cloth and people, and a quick way from a remark to the next look. A person saw a broken kerb that 55 checks and three rounds of reviewers had passed. A larger graphics card would allow more pixels and a denser crowd, and the hair would still sit like a cap. This is our reading of one street.

## For technical users

| Folder | What it is |
|---|---|
| `skills/build-unreal-worlds/` | the method and its tools, as an [Agent Skill](https://agentskills.io). `.claude/skills` and `.agents/skills` link to it |
| `examples/store-corner/` | a complete world: facts as data, and the generators that turn them into geometry |
| `agents/`, `prompts/`, `judges/`, `SYSTEM.md` | the default agent, the critic, starting points, rubrics, and the rules for every run, as a [recipe](https://github.com/introspection-org/recipes/blob/main/docs/recipe-format.md) |
| `evals/` | small situations for an agent with and without this recipe, and [what came out](evals/README.md) |
| `scripts/check.sh` | every check that works without Unreal. CI runs the same |

The geometry is generated in Python, outside the engine. So it is built in seconds, its checks run in CI, and the same facts always give the same shapes. Unreal is driven through its own control server and its Python.

## Contributing

Reports and pull requests are welcome, from people and their agents alike. [CONTRIBUTING.md](CONTRIBUTING.md) explains how, and [AGENTS.md](AGENTS.md) holds the standards. There is no contributor agreement to sign. Especially useful: other assistants, models and computers, better landscapes, and worlds of your own, however large.

## Thanks

The scans and textures of the example come from [Poly Haven](https://polyhaven.com), which gives them to everyone under CC0. Powered by Poly Haven. The authors are listed in [`assets.csv`](examples/store-corner/assets.csv).

The street in Jakarta follows map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the ODbL. Its people are MetaHumans by Epic Games in clothes made in code, and many of its textures, trees and props come from Poly Haven. Buildings, vehicles, signs and sound were made in code. The names and buildings belong to their owners, who have no part in this. The world itself stays with the person who had it built.

This is an unofficial project. Unreal and Unreal Engine are trademarks of Epic Games, which has no part in it. No file of Epic's is in this repository.

## License

[MIT](LICENSE).
