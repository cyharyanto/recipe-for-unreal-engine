# Reviewing with fresh eyes

Whoever built a scene sees what they meant. In the first world the builder called a view "indistinguishable from a photograph"; three reviewers who had not seen the work then picked out every render, each time.

## Two ways to hold a world against what was meant

The measure is the person's intent, in `intent.json`. It is looked after in two ways, and neither replaces the other:

- **A program finds what can be measured:** what floats, collides, stands frozen, is missing or has the wrong size. It computes that from shapes, places and times, looks at every thing at every moment, and needs no picture.
- **A reviewer judges what cannot be measured:** whether somebody would believe to be there, know the place, feel the heat.

`intent.md` tells how the wishes are written down, how the checks are written, and how to know that they are any good.

## Asking a reviewer about the intent

What should hold: **the reviewer judges what was meant, and tells it before being told.**

1. **Give them the walk as it is lived.** They are the viewer of the intent, who is there and moves through it, and no inspector of pictures. Two looks find different things, and `film.py walk` makes the sheets for both:
   - **The whole way,** a picture every second and a half, from the first moment to the last. It shows rhythm, repetition, who comes and goes, and what stays the same for too long.
   - **Short runs of about two seconds,** a picture every fifth of a second, at the places where somebody comes close or does something. They show steps, hands and jumps.
   - Close views of what matters come on top. A few good stills, picked by whoever built the place, hide the rest.
2. **Ask the cold questions first,** with the pictures alone: where is this, when, what does it feel like, and where does that break first?
3. **Then give them the rest of the brief,** with the person's words, and ask of each line: holds, fails or unsure, and which picture shows it. Keep how it was made to yourself.
   Ask what happened to them as well: what did you do, who noticed you, what did you believe, and at which second did you begin to doubt?
4. **Ask whether it is better.** Show the last version beside this one, without saying which is new.

```sh
uv run scripts/film.py walk draft ~/look/a           # the whole way
uv run scripts/film.py walk draft ~/look/b 0.2 80 82   # two seconds of it, step by step
```

*For example: a city street went to four reviewers, over two drafts. The two with single stills named smooth clothes, clean paving and hands that hold nothing. One who saw short runs named somebody who seemed to be towed along, because the legs never opened. One who saw the whole way named a crossing where nobody sets out while the viewer waits, customers who keep one pose for six seconds, and that nearly everybody walks in the same direction. Those three take time to see.*

`intent.py brief WORLD` writes the questions, and `intent.py verdict` keeps the answers. An answer from before the last change of the world no longer counts.

## The blind test

This one is a yardstick for places that are to look like photographs. An imagined world has no photograph to stand beside; there the measure is whether it keeps its own rules.


1. Put four or five of your pictures and as many real photographs of similar places into one folder. Give them neutral names and the same size, in mixed order. The whole path is neutral too: a folder inside the project tells its name, and with it the city or the answer. Your own program may hand its helpers notes and instructions too, so ask the reviewer first what they knew before they looked, and read their answer in that light.
2. Give the folder to a reviewer who knows nothing of the project. The `scene-critic` helper is made for this. Ask for each picture: photograph or render, how sure, and what gives it away, strongest first.
3. Keep the person's private photographs on their computer.
4. Work on what gave the pictures away, the strongest reason first.
5. Repeat with a new reviewer, new names and another mix.

One round tells what is wrong. The rounds after it make the place better, so a verdict that is reported and left there has done half its work. Compare each verdict with the one before: a reason that is gone is progress, even while every render is still found. Each reviewer is new and hears nothing of the rounds before, so that a yes is worth something. `SKILL.md` says how many rounds there are and what may pause them, under "When to go on, and when to ask".

## Going through the pieces

Take each close view and each frame of the preview walk, and go from part to part:

- What holds it? What does it touch, and is there a gap, or does it cut through?
- If it carries water, weight or people, where do they come from and where do they go?
- What is it for, and could it do that here? A sign can be read by those it is meant for, a lamp lights something, a seat looks at something, a foot holds what leans.
- Does the material belong to this thing, at this size?
- Is it repeated, evenly spaced, perfectly straight or perfectly clean?
- Does it meet the ground?

## Under the microscope

The look at the whole comes first: is it the right place, light and mood? Then every part is looked at up close, and that is where a scene is won. Two tools share the work.

```sh
uv run scripts/microscope.py PROJECT/Source_Assets/gen joins.json
uv run scripts/film.py spot draft SECOND...
```

- **`microscope.py` measures.** It follows the contacts from part to part and reports whatever is held by nothing, and whatever passes through a solid and comes out behind it. Nobody has to list the parts first. One finely modelled building took a little over a minute on sixteen cores, and a whole street with every cobble in it takes many. `--only CN_Shop,CN_Walk` looks at some meshes, and what they rest on should be among them.
- **`film.py spot` shows.** It renders the moments that you name in full quality and cuts each one into nine views. Open every view.
- **Close every line of both.** Fix it, or write into `joins.json` under `intended` why it is right: a bolt goes through its board.
- **What the microscope cannot see** is what is placed by other means: scanned plants, models, props and people. That is the part of the world's own `scene_checks.py`, which reads the finished level.

## Along the way

A thing that moves is in a different place at every moment, so a check of where it stands says little. What should hold: **whatever moves has a free way for its whole body, along its whole path, at every moment.**

- **Past what stands still.** Planters, kerbs, posts, walls, branches overhead. The inside of a turn is the hard place, because the back of a long vehicle cuts the corner that its front went round.
- **Past what else moves.** Two things that share a road, a crossing or a door are not in the same place at the same second.
- **On the ground that belongs to it.** Wheels stay on the road and in their lane, feet on the pavement, and nothing hovers or sinks where the ground rises.
- **Coming and going.** Nothing appears, vanishes or jumps back to its start where somebody can see it.

How to tell: for every moving thing you can say how near it comes to anything else, when and where. A thing without such an answer has not been checked.

**A check reaches as far as the thing it checks.** It takes the length, the parts and the places from the same facts as the thing itself, and says how much it looked at, as in "247 of 247 seconds". A number written into the check stays behind when the film or the street grows, and the check goes on passing.

*For example: `scene.on_the_way(car, others)` in the world's own checks. It moves the whole shape along its path in steps shorter than the thinnest post, because in half a second a car is past one, and tells how deep it goes into what, where and at which second. `film_sequence.py` sweeps the way of the person who holds the camera, and tells what they would touch and when. Then watch the busiest place for one whole round of the movement, from above and at eye level.*


## Does it make sense?

A picture can look real and still be wrong. Tell the reviewer the place, the year, the season and the hour, and nothing about how it was made. Then ask of every thing, and from one picture to the next:

- Would people there and then have built it, owned it, put it here and hung it so?
- Does it suit the hour and the weather? Candles that burn at noon and lush grass in a dry summer do not.
- Is the sun where it stands at that hour, on that side of the world?
- What changed between two pictures, and who changed it?
- What does it feel like? Ask somebody who does not know what was intended.

A reason can be a better answer than a repair. Candles and a finished photograph on the wall made no sense at noon. Moving the whole film to the evening explained both. Moving only the last shot had made it look like another place.

## Closing the findings

Write each finding down with who saw it, and close it in one of three ways:

- **Fixed**, and looked at again.
- **Disproved** against the scene. Reviewers also report things that are not so, such as a missing gutter that is there.
- **Open**, and on the list that the person gets.

One reviewer once described "a lamp with a plain black body" and expected glass. The finding was neither fixed nor listed, and the person found it again in the film.
