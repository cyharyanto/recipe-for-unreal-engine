# Reviewing with fresh eyes

Whoever built a scene sees what they meant. In the first world the builder called a view "indistinguishable from a photograph"; three reviewers who had not seen the work then picked out every render, each time.

## The blind test

1. Put four or five of your pictures and as many real photographs of similar places into one folder. Give them neutral names and the same size, in mixed order. The whole path is neutral too: a folder inside the project tells its name, and with it the city or the answer.
2. Give the folder to a reviewer who knows nothing of the project. The `scene-critic` helper is made for this. Ask for each picture: photograph or render, how sure, and what gives it away, strongest first.
3. Keep the person's private photographs on their computer.
4. Work on what gave the pictures away, the strongest reason first.
5. Repeat with a new reviewer, new names and another mix.

One round tells what is wrong. The rounds after it make the place better, so a verdict that is reported and left there has done half its work. Compare each verdict with the one before: a reason that is gone is progress, even while every render is still found. Go round until the reviewer or the person is satisfied, or the review budget is used up: three rounds, unless the person sets another. Each reviewer is new and hears nothing of the rounds before, so that a yes is worth something. `SKILL.md` names what may pause the rounds, under "When to go on, and when to ask".

## Going through the pieces

Take each close view and each frame of the preview walk, and go from part to part:

- What holds it? What does it touch, and is there a gap, or does it cut through?
- If it carries water, weight or people, where do they come from and where do they go?
- Does the material belong to this thing, at this size?
- Is it repeated, evenly spaced, perfectly straight or perfectly clean?
- Does it meet the ground?

## Under the microscope

The look at the whole comes first: is it the right place, light and mood? Then every part is looked at up close, and that is where a scene is won. Two tools share the work.

```sh
uv run --with-requirements scripts/requirements.txt python scripts/microscope.py PROJECT/Source_Assets/gen joins.json
uv run scripts/film.py spot draft SECOND...
```

- **`microscope.py` measures.** It follows the contacts from part to part and reports whatever is held by nothing, and whatever passes through a solid and comes out behind it. Nobody has to list the parts first. A building takes about a minute; `--only CN_Shop,CN_Walk` looks at some meshes, which is quicker than a whole street with every cobble in it.
- **`film.py spot` shows.** It renders the moments that you name in full quality and cuts each one into nine views. Open every view.
- **Close every line of both.** Fix it, or write into `joins.json` under `intended` why it is right: a bolt goes through its board.
- **What the microscope cannot see** is what is placed by other means: scanned plants, models and props. Give it a stand-in with `Mesh.stand_in()`, or check their feet against the ground.

## Along the way

A thing that moves is in a different place at every moment, so a check of where it stands says little. What should hold: **whatever moves has a free way for its whole body, along its whole path, at every moment.**

- **Past what stands still.** Planters, kerbs, posts, walls, branches overhead. The inside of a turn is the hard place, because the back of a long vehicle cuts the corner that its front went round.
- **Past what else moves.** Two things that share a road, a crossing or a door are not in the same place at the same second.
- **On the ground that belongs to it.** Wheels stay on the road and in their lane, feet on the pavement, and nothing hovers or sinks where the ground rises.
- **Coming and going.** Nothing appears, vanishes or jumps back to its start where somebody can see it.

How to tell: for every moving thing you can say how near it comes to anything else, when and where. A thing without such an answer has not been checked.

**A check reaches as far as the thing it checks.** It takes the length, the parts and the places from the same facts as the thing itself, and says how much it looked at, as in "247 of 247 seconds". A number written into the check stays behind when the film or the street grows, and the check goes on passing.

*For example: take the outline of the vehicle, length and width included, and move it along its path, in the plan or with a sweep inside Unreal. A sweep leaves nothing out. Steps have to be shorter than the thinnest thing in the way, because in half a second a car is past a post. Report the second, the place and the name of whatever it touches. `film_sequence.py` sweeps the way of the person who holds the camera, and tells what they would touch and when. Then watch the busiest place for one whole round of the movement, from above and at eye level.*

`microscope.py` sees things where they stand, so it cannot answer this.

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
