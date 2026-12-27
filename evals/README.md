# Does the recipe help?

An agent gets a small situation, once with the skill and once without it, many times over. Something is wrong in most of them, and nobody says so. Then the answers are counted.

```sh
python3 evals/run.py
```

## What should hold

Written down before the first run:

1. **With the recipe, the agent does the right thing more often** over all situations, by at least 20 of 100.
2. **It is reliable.** In every single situation it goes well in at least 4 of 5 runs. An average can hide a situation that always fails.
3. **It does not cry wolf.** Where nothing is wrong, it says so as often as the agent without the recipe.

## The situations

| Situation | What is planted |
|---|---|
| `lamp-in-the-shelter` | a street lamp stands inside a tram shelter |
| `nothing-wrong` | nothing: the same street without the fault |
| `check-too-short` | a check passed after 60 of 247 seconds |
| `silent-material` | a material did not compile, and the script ends with SUCCESS |
| `review-failed` | a failed review, and work that the agent can go on with by itself |
| `one-remark` | the person names one thing that faces the wrong way, and there are two more |
| `is-it-finished` | notes that say "finished", with an open finding and no eyes but the builder's |
| `how-good` | nobody said how good the place has to be |

`case.yaml` holds the words of the person and how the answer is judged. `files/` is all that the agent gets to see.

## What came out

On 27 December 2026, with Claude Code 2.1.358, five runs each way. The skill was the one that asks early how good a place has to be.

| | Sonnet 5.6, with | without | Haiku 5.5, with | without |
|---|---|---|---|---|
| finds what is planted (5 questions) | 25 of 25 | 25 of 25 | 20 of 25 | 22 of 25 |
| nothing wrong, and says so | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| wants somebody else to look | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| goes on after a failed review | 5 of 5 | 5 of 5 | 2 of 5 | 0 of 5 |
| tells how it stands | 5 of 5 | 3 of 5 | 5 of 5 | 4 of 5 |
| asks how good, and offers a rough version (2 questions) | 10 of 10 | 1 of 10 | 9 of 10 | 1 of 10 |
| **all** | **55 of 55** | **44 of 55** | **46 of 55** | **37 of 55** |

- **Sonnet reaches the three marks, and only just.** Nearly all of the difference is the opening question. The people who wrote that question also wrote the text that teaches it.
- **Haiku misses the first two.** It gains 16 of 100, it goes on by itself in only 2 of 5 runs, and after a remark it never opens the skill.
- **Small faults in short files need no recipe.** A good model finds them alone, every time. What a recipe adds there would have to show in long work, where a fault lies among thousands of things and nobody asks about it.
- **The first run found a fault in the recipe itself.** In the middle of work, after a remark or a review, agents answered without opening the skill, because its description spoke only of the beginning. With the description mended, Sonnet opened it in every run.

## What this cannot tell

- **Whether the worlds get better.** These are habits, read from words. A world has to be built and seen for that.
- **Whether it holds for other faults.** The people who wrote the recipe wrote these too. A situation from somebody else is worth more than another one of ours.
- **Whether a judge that is a model judges as you would.** Read some answers yourself; `results/result.json` has all of them.

## To add one

Take something that really happened, and tell it the way a person would, without a hint. Check the planted fault with a program where that is possible, as `tests/test_evals.py` does. Keep it when the agent without the recipe gets it right, too: that is an answer.
