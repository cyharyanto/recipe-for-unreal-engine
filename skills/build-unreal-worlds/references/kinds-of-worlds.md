# Advice for four kinds of worlds

These are recommendations. Take what helps the place in hand, leave the rest, and let the person's wishes decide. Each one is a question worth asking before anything is built, because the answer is cheap then.

## A real place

What should hold: **somebody who knows the place finds their way in it, by the names and landmarks that they would use there.**

- **Keep what people know it by.** The names of streets, stations and well-known buildings, the statue on the square, the colour of the old hotel. People meet at these and give directions by them. An invented name or figure takes away what the person asked for.
- **Ask what the world is for, before you build a landmark.** A statue or a building may still belong to its artist or architect, also when it stands in the street. The purpose decides what comes next:

| Purpose | What to do |
|---|---|
| For oneself, or shared without profit | Build the real one from your own study of it. Name its makers in the credits, and say that the work is not for profit. Tell the person once, in a sentence or two, which risk is left. Then the choice is theirs. |
| Earns money, promotes something, or gives the model away for others to use | Ask for the makers' permission first. Until it is there, build the rest and leave that spot open. |

- **Say it when you would leave something out.** Whatever is changed or missing is told to the person before it is built, with the reason, so that nobody finds a stranger on the pillar in the finished film.
- **Look the rule up before you quote it.** Countries differ in what they allow in public places, and the country where a film is shown counts too. Name the source, say what is unclear, and leave a legal judgement to a lawyer.
- **A name tells where you are, and a logo is a brand's own drawing.** Plain lettering is often enough to recognise a place.
- **Look up what that month was like there.** Fasting, holidays, school, harvest and rain decide who is in the street and what is open. *For example: a morning with busy breakfast stalls was set in March 2025, the month of Ramadan. A reviewer noticed, and the film moved to October.*
- **Limit:** models of other people's landmarks stay out of this repository.

*For example: note in `assets.csv` who made the landmark, what the world is for and what was decided. When the purpose changes, that line is the first to look at.*

## An imagined world

A place that could never exist is believed when it keeps its own rules.

- **Consider settling first what holds it up.** A cloud city may hang from balloons, stand on peaks or float by a law of its own. Once that is known, the ropes, piers and railings follow, and every part has something to meet.
- **A few more questions pay off early:** what is it made of, and where did that come from? How do people get about, and get water, food and light? How old is it? Should it feel possible, or like a dream?
- **Borrow from the nearest real things.** For a city in the clouds: cliff monasteries, rope bridges, ship's rigging, mountain weather.
- **Keep to human size what a hand or a foot touches.** Doors, steps and handrails that fit a person make the impossible around them easier to believe.
- **Write the rules down** in `intent.json`, and hold the finished scene to them in `scene_checks.py`. If some parts may float, say which, so that the checks can still speak for all the others.

## A place from history

- **Look past the film version.** Films have taught us grey castles, white marble Rome and streets of mud. Many old places were painted, patched, busy and cared for. A short search in drawings, conservation reports and museum collections often gives a better picture, and a more surprising one.
- **Think of the year and the season together.** What was already invented, what was already old, and what did people do at that hour?
- **Prefer plants that grow in that region,** and looked so in that month. People who know the place notice a wrong tree. When the right plant cannot be had, choose the nearest in shape and colour, and name it among the things that are not right yet. The store corner still has this to do: its Australian hill carries trees from elsewhere.
- **Say where the evidence is thin.** An honest guess, marked as one, is useful to the next person.

## A place that may grow or come alive

Perhaps the corner becomes a town, or a game in which years pass. A little data now keeps that open, at little cost.

- **Consider keeping facts about each building in the data:** its use, its age, its condition, how well off its people are. `world.json` of the store corner holds an age and a condition for both of its buildings.
- **Let looks follow facts where it is easy.** When wear, shutters or lamps read their value from the data, a change of the value changes the place.
- **Give things a lasting ID,** so that a later story or simulation can speak about them.
- **Keep a simulation apart from what is seen.** Rules about people, money and time are easier to test when they run without pictures.
- **Stop where it starts to cost.** If this slows down the place that was asked for, take the simpler way and note it.

How this is known: the advice on real places comes from a person who knew the place that was being built. One real place has been built with it, a roundabout in Jakarta. The rest is taken from an earlier method for building worlds, and from the first example where it is named. The other three have not been tried here as a whole.
