# Time and hardware

Thinking runs side by side. Rendering waits for the one graphics card, and the person waits for the rendering. In one film about two thirds of the rendered minutes were thrown away. So care with time is part of the craft, and it is a matter of order more than of clever code.

## What should hold

1. **The person waits for work that was worth doing, and knows for how long.** A time that you give comes from something you measured, and you say so when it changes.
2. **A fault is found by the cheapest look that can show it.** Nothing is made in full while a smaller look could still say no.
3. **What did not change is not made again.** A repair costs as much as the part that it touches.
4. **Effort goes where the time goes.** What is slow is known from a measurement, before anything is made faster.
5. **Faster gives the same result.** Whatever a change for speed does to the picture is seen, and is agreed to by the person.
6. **The computer stays safe and usable.** The limits of the card and the memory are known before a long job starts, and a crash costs minutes.
7. **Waste is counted, with its reason.** What was thrown away tells which look came too late, and the next film throws away less.

## How to tell

- Before a long job you can say **which question it answers**, how long it takes, and from which small trial you know that. "Let us see" is a question for a draft.
- You can name **the slowest step** and its share of the whole.
- For every change that saves time there is **the same piece made both ways**, compared by numbers where it can be, and by eye.
- At the end you can say how much was made, how much of it is in the result, and why the rest is not.

## Ways to get there

These are examples. Use them, change them, or find better ones for your tools.

- **From cheap to dear.** Shapes on the processor, then a small draft in game quality, then single moments in full quality, then the whole. In the film tool: `render ... preview`, `spot`, `render`.
- **One piece before a thousand.** Run every step of the long job on one frame, the finishing too, and multiply.
- **In sections.** `film.py render NAME --in-sections SECONDS` starts the editor afresh for each part of a long film and keeps what is finished. A crash then costs one section. `filming.md` tells what makes the joins invisible.
- **One heavy job at a time on the card.** Research, writing and checks go on beside it. Work for the processor slows down other work for the processor, so count that in.
- **Watch the card.** `monitor.py report` tells what the last job took.
- **Let the right part do the work.** Python is good at giving orders. Work on every pixel or point belongs in a library, in `ffmpeg` or on the graphics card.
- **Compare with what is near, and give up early.** *For example: a plan for a crowd compared each walker with everybody on the street, four times a second, and finished walks that it would throw away. Looking only at who is near, and ending a hopeless walk at once, gave the same walks for a quarter of the work.*
- **Leave the person some of the processor.** Eight workers instead of all of them keep the computer usable while they are at it.
- **Bring into the level only what changed,** and gather small repairs before you set it up again. Setting up is easily forgotten in a plan, because no single step of it is long.
- **Look for these first,** because they cost much and are quickly mended: something made anew in every round that never changes; numbers that are larger than the picture needs; the whole picture written to memory again for each small step; geometry that nobody can see.

## Making a world lighter

What should hold: **the world fits the card and the memory with room to spare, and what the viewer sees is no worse for it.**

How to tell: you can name the three heaviest kinds of things, and say for each how large it ever gets in the picture. After each change, the same frame from before and after looks the same, and `monitor.py report` shows less.

- **Measure first, with everything in it.** A trial without the crowd says nothing about the crowd. Change one thing at a time.
- **Count pixels in the picture, and give a texture no more than that needs.** A thing of 20 cm at 1.8 m is about 140 pixels wide in a Full HD picture with a view of 74 degrees. The people of one street carried skins of 8192 pixels. *For example: `max_texture_size` of 2048 for skin and clothes and 4096 for large surfaces. The full pictures stay in the project, so it can be undone.*
- **Look at what exists many times, and at what is thin.** Hair in strands costs memory for each head, and once more for ray tracing. Fewer strands for those who stand far off, and hair kept out of ray tracing, are the first things to try.
- **Take away what nobody can see.** One scanned animal held about a million triangles that were hidden inside it. Where light then leaks through, a plain inner shell can take its place.
- **Know what your card is full of.** In a street with over a hundred people it held 22 to 24 of 24 GB in the final render, with textures limited to 6 GB. The crowd's shapes for ray tracing were what crashed it.
- **One editor for each project.** One that is still loading does not answer, and a script that takes this for "closed" starts another beside it. `ue.py launch` looks first.

*For example: 90 smaller textures and lighter hair in one street took the memory of the computer from 48 to 41 GB, and 13 test pictures from 320 to 193 seconds.*

A walk with the keys has about a sixtieth of a second for each picture, and the film of that street took some eighty times as long, at a higher quality. So a world that films well may be far too heavy to play. Nobody has measured that street in play; try it early when it matters.

## When to leave it alone

Code that takes seconds may stay slow and clear. Work that is half done is often finished sooner than it is made faster and begun again. And no gain in time is worth a look that was skipped: the near look before a long render is what saves the render.
