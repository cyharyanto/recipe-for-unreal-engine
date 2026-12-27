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

## What this cannot tell

- **Whether the worlds get better.** These are habits, read from words. A world has to be built and seen for that.
- **Whether it holds for other faults.** The people who wrote the recipe wrote these too. A situation from somebody else is worth more than another one of ours.
- **Whether a judge that is a model judges as you would.** Read some answers yourself; `results/result.json` has all of them.

## To add one

Take something that really happened, and tell it the way a person would, without a hint. Check the planted fault with a program where that is possible, as `tests/test_evals.py` does. Keep it when the agent without the recipe gets it right, too: that is an answer.
