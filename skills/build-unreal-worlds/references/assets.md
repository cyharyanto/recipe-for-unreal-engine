# Assets, AI and credit

## Where pictures and sound come from

Final images, video and audio come from a pipeline that can be inspected and repeated. What counts is what put out the final pixels or samples.

| How it was made | What to do |
|---|---|
| An agent writes something that can be opened, checked and corrected (code, a 3D model, a vector drawing, MIDI), and a renderer or synthesiser turns it into the result | use it, after the checks for its format |
| An AI model puts out the image, video or sound directly | use it when the person asks for it, and label it |
| A normal render that contains such a piece | the label goes with it and names the piece |

Sources written with AI meet the bar of any other work: valid in their format, right in proportion or in their notes, and usable in ordinary tools.

When something is missing, say so and offer a scan, a model made in code, or another design. Direct AI media is the person's own choice, for example for a dream world that is meant to look like one.

An AI upscaler or an AI noise filter also puts out the final pixels, so its result carries the label too.

## The list

Every world has an `assets.csv`. `scripts/asset_list.py` checks it.

| Column | Holds |
|---|---|
| `name`, `kind`, `size`, `changes` | what it is, and what was done to it |
| `source`, `author`, `licence` | where it comes from, who made it, on what terms |
| `origin` | `made` by people, `code`, `engine`, or `ai-media` |
| `ai_tool`, `ai_label` | for AI media: which tool, and the label people will read |
| `ai_training`, `ai_training_consent` | `no`, or `yes` with who agreed to what |

`scripts/film.py` writes the label into the film's file and the credits beside it. The list shows what was declared. When something looks doubtful, ask.

## Training

Training AI on anyone's work requires their recorded yes, for that named use. This covers the person's worlds, references, recordings and session logs, and every asset. **Limit:** without that yes the answer is no, also where a licence would allow it.

## Sources

- [Poly Haven](https://polyhaven.com/license) is CC0. Its [API](https://polyhaven.com/our-api) asks for a client name of your own and a visible credit; the fetcher gives both. Use the API and leave the web pages alone.
- Ask before you use another source. Buying, signing up and accepting terms are the person's to do.
- **Limit:** other people's files stay out of this repository. It holds links, authors and licences.
