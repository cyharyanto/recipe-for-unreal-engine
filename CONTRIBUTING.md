# Contributing

You are welcome here, with or without an agent, and whether or not you write code. The goal is that anyone can describe a world and have it built, so a report from somebody who tried is worth as much as a new tool.

## What helps most

- **Tell how it went.** Build a place, and open an issue with what you asked for, what came out, what you had to correct and how long it took. Failures teach the most.
- **Try it where we have not:** another assistant or model, another graphics card, Windows without WSL, Linux, macOS.
- **Bring back a lesson.** Something surprised you, and it would surprise the next person too.
- **Pick an entry from the [roadmap](ROADMAP.md).** Open an issue first when it is large, so that nobody works on it twice.

Your world stays yours. Please send the general lesson, and keep private pictures, names and places out of issues and pull requests, because they are public and permanent.

## How to send a change

1. Fork the repository, and make a branch for one purpose.
2. Make the change with its test and its text. [AGENTS.md](AGENTS.md) holds the standards. Your agent reads it by itself; for a person, "What a change has to respect" is the part that matters most.
3. Run `scripts/check.sh`. It needs no Unreal, and `python3 skills/build-unreal-worlds/scripts/doctor.py --contribute` tells what is missing.
4. Open a pull request. Say what changes for somebody who builds a world, how you checked it and what you could not check. "Not tried in Unreal" is a fine answer when it is true.

A person reads every pull request and decides. Its title and text become the commit, so they may be edited before the merge.

## Working with an agent

Most of this recipe was written with one. **You stand for what you send:** read it, understand it, and be ready to answer questions about it. The commit names people, and no agents.

## Your rights, and everyone else's

**There is no contributor agreement to sign.** You keep the copyright in your work, and it comes in under the same [MIT licence](LICENSE) under which it goes out.

Please confirm that you have the right to send it. Put this as the last line of the pull request's text:

```text
Signed-off-by: Your Name <you@example.com>
```

With it you agree to the [Developer Certificate of Origin](https://developercertificate.org), one short page. In plain words: I made this, or I may pass it on under this licence, and I know that it stays public.

- **The line belongs in the text of the pull request.** All its commits are pressed into one, and only that text is kept.
- **A person signs, never an agent.** An agent leaves the line for you.
- **The address may be the private one that GitHub gives you,** ending in `users.noreply.github.com`.
- **When you work for somebody,** make sure that they agree.

Third-party files stay out, such as models, textures, fonts, photographs and Epic's content. Name and link them instead, as [assets.md](skills/build-unreal-worlds/references/assets.md) describes.
