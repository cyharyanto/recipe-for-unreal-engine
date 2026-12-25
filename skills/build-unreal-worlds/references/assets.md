# Assets, AI and credit

## Where pictures and sound come from

Final images, video and audio come from a pipeline that can be inspected and repeated. What counts is what put out the final pixels or samples.

| How it was made | What to do |
|---|---|
| An agent writes something that can be opened, checked and corrected (code, a 3D model, a vector drawing, MIDI), and a renderer or synthesiser turns it into the result | use it, after the checks for its format |
| An AI model derives something from an original: a voice from a text, a gait or an expression from footage or a picture | welcome when the person wants it: label the file, and keep the original and the prompt |
| An AI model puts out a whole image, video or sound as the final work | the person's own choice, with the same label and the same records |
| A renderer makes a film or picture from a scene that holds such a piece | the result is a render; its credits name the piece |

Sources written with AI meet the bar of any other work: valid in their format, right in proportion or in their notes, and usable in ordinary tools.

When something is missing, say so and offer a scan, a model made in code, or another design. Direct AI media is the person's own choice, for example for a dream world that is meant to look like one.

An AI upscaler or an AI noise filter also puts out the final pixels, so its result carries the label too.

## Generated, with a way back

Generative AI opens doors: a voice, the way a horse walks, an actor's expression. The recipe asks for one thing in return, that somebody else can follow, judge and redo what was done. So four things are kept for every generated piece:

| Keep | For a voice | For a movement |
|---|---|---|
| **The original** | the text that is spoken | the footage, picture or model that it starts from |
| **The prompt** | how it should be said, and the voice | what should happen, and how |
| **The tool** | name, version and settings | the same |
| **The result that was used** | the sound file | the clip or the animation |

- **Keep the result as well,** because the same prompt can give another answer tomorrow. The original and the prompt let people review it and make a new one; the file keeps the film the same.
- **Put the label in the asset itself,** in its name and, where the format allows, inside the file. Then nobody takes it for a real recording. `AI_voice_countdown.wav` says it at first sight.
- **A render from the scene stands on its own,** as a compiled program does whose code was written with AI. Its credits name the generated pieces.
- **Originals have owners too.** Footage and pictures are listed like every other asset, and a person in them has agreed to this use.

## The list

Every world has an `assets.csv`. `scripts/asset_list.py` checks it.

| Column | Holds |
|---|---|
| `name`, `kind`, `size`, `changes` | what it is, and what was done to it |
| `source`, `author`, `licence` | where it comes from, who made it, on what terms |
| `origin` | `made` by people, `code`, `engine`, or `ai-media` |
| `ai_tool`, `ai_source`, `ai_prompt` | for AI media: the tool, the original that it was derived from, and the prompt, each as text or as the file that holds it |
| `ai_label` | for AI media: how the file itself says so |
| `ai_training`, `ai_training_consent` | `no`, or `yes` with who agreed to what |

`scripts/film.py` writes the credits beside the film, and they name every generated piece. The list shows what was declared. When something looks doubtful, ask.

## Training

Training AI on anyone's work requires their recorded yes, for that named use. This covers the person's worlds, references, recordings and session logs, and every asset. **Limit:** without that yes the answer is no, also where a licence would allow it.

## Sources

- [Poly Haven](https://polyhaven.com/license) is CC0. Its [API](https://polyhaven.com/our-api) asks for a client name of your own and a visible credit; the fetcher gives both. Use the API and leave the web pages alone.
- Ask before you use another source. Buying, signing up and accepting terms are the person's to do.
- **Limit:** other people's files stay out of this repository. It holds links, authors and licences.
