# Building the pieces

## Geometry

- Generate it outside Unreal, in Python, and import it as glTF. A street of two thousand stones takes seconds, and its checks run without the engine.
- Work in metres on Unreal's axes: x north, y east, z up. `kit.mesh` swaps the axes on writing, and sizes arrive in the engine to within a millimetre.
- Use a fixed random seed. The same facts then give the same bytes, which lets you prove that a tidy-up changed nothing.
- **Name every part that people will notice** with `Mesh.piece("...")`, and say in `joins.json` what it must meet. A gap over 10 mm fails the build.
- Run pipes and rails along `bent()`, so that corners are bends.
- Compute heights as one smooth function of the plan. A height taken from the nearest point of a street jumps on the inside of a bend, and made a hidden step of 0.4 m.
- Separate what is seen from what is touched. Feet walk on a smooth hidden surface; otherwise a walker climbs every loose stone.

## Into Unreal

`ue.py world FOLDER` names the world folder once for each project. From then on every script reads the facts as they are at that moment. Then, in this order, with `ue.py run scripts/editor/...`:

1. **`import_scans.py MODEL...`** brings in what `fetch_assets.py` downloaded. It writes the size of every model to `Source_Assets/gen/scan_sizes.json`. Copy that file into the world folder: planting is worked out from it, without Unreal.
2. **`import_meshes.py MANIFEST.json`** brings in what a generator listed with `write_manifest`. A surface gets the material `MI_` with its name from `/Game/World/Materials`, and plain grey as long as there is none.
3. **The world's own scene script** builds the level. The tools count on finding in it:

   | In the level | Who needs it |
   |---|---|
   | the level itself at `/Game/World/World` | the film |
   | a directional light called `Sun` | the camera's path, the height of the ground |
   | a camera `View_...` for each view of `world.json` | `look.py`, `light_check.py`, `frame_rate.py` |
   | ground with collision | the visitor, the camera's path |

4. **`plant.py`** plants the lists in `Source_Assets/gen/plants.json`, and **`visitor.py`** makes the walking person.

A generator runs with `WORLD_DIR` (the world folder), `WORLD_PROJECT` (the Unreal project) and the skill's `scripts` in `PYTHONPATH`. `examples/store-corner/build.py` does all of this in order, and `editor/scene.py` and `editor/materials.py` beside it are a level and a set of materials to start from.

**Keep the place and its mood apart.** Ground, buildings, trees and furniture are one layer; sun, haze, traffic, people, wear and sound are another. Each has its own facts and its own folder in the level, so that either can be changed or made again without the other. *For example: tag every actor with its layer, and let another hour of the day be another file, instead of another copy of the city. A tag for what the person changed by hand keeps a rebuild away from it.*

## How builders do it

- Pavers take a curve by fanning the courses and slipping in extra ones on the outside.
- Boundaries change along their length: rails, a broken wall, a gate. A rail ends at a post.
- Water leaves a roof by gutter, outlet, bend, straps and shoe, and every one of them touches the next.
- A kerb runs along the whole edge between road and walk. It goes down at a crossing and comes up again, follows each bend, and does not end in the air. Follow every edge from end to end with a check, because nobody looks at all of them.
- A sign, a lantern and a shelf each hang from something that you can see or guess.

## Materials and wear

- One shared surface material with tint, dirt, lichen and polish from the vertex colours goes a long way.
- Give each thing its own material. A lantern that borrowed the shop window's glass showed a tiny painted room.
- Nanite draws solid surfaces. See-through glass goes in a small mesh of its own.
- After you write or change a material, see it in a picture and look for `Failed to compile Material` in the project's newest `Saved/Logs`. The script that made it can end well while the material is broken.
- Measure colour against the reference pictures: hue and saturation of the sky and the grass. Generated grass tends to be too saturated.
- **Look at a colour for what it may be taken for.** Cloth in the colour of skin reads as skin, and a dark hedge as a hole. Judge it small and in motion, as the viewer meets it.

## Planting

- Scans can sit metres away from their own pivot. Turn and tilt around the foot of the plant, then check that every foot is on the ground as it is drawn.
- Poly Haven's model packages come without the cut-out masks for leaves. `fetch_assets.py` adds them.
- Plant in clumps with causes: wet hollows, wall feet, the lee of a gate. Even scatter looks like a game.

## People, animals and traffic

What should hold: **everyone in the scene seems to have somewhere to be, and no two go about it in the same way.** Figures that keep one pace on one line look like a machine, however good each of them is.

- **A reason.** Somebody comes from one place and goes to another, and stops for a cause: a telephone, a seller, shade, a friend, a light that is red.
- **A pace of their own.** Age, a heavy bag, the heat and the hour decide it. Some hurry past the others. People who belong together walk together, and not in step.
- **An eye for the way.** They step aside for a post, a puddle, a stall and each other, and slow down before a kerb. They do it in time, as somebody does who has seen it.
- **The habits of the place.** Where do people cross, how close do they pass, what do they carry, where do they wait? Films of people walking in that place at that hour answer this better than a general idea of a street.
- **Something to do.** Whoever stands has a reason, and it shows in the hands: they eat, serve, sweep, talk, look at a telephone, wait for the light and watch it. One pose that lasts for the whole look reads as a figure put there.
- **They notice the viewer.** Somebody steps aside, looks up or walks towards them. In one street the best moment for a reviewer was a woman who gave way in time. "It is the only moment when I exist for anybody."
- **They come as close as strangers do.** A plan that keeps everybody far from the viewer empties the street around them. *For example: in one street the camera kept 2.3 m to itself, and 2 people were within 20 m. With 0.95 m there were 7 to 18, and fewer figures in all.*
- **What makes them known.** An escort is known by its flashing lights and its sirens, a delivery rider by the box. Without that sign the viewer sees only traffic.

The same holds for a flock on a hill and for cars in a queue, each in its own way.

How to tell: watch one spot for some minutes, from above and at eye level. The paces differ, some stand still, and you can say why. Nobody walks through anything, and nobody does the same thing again while you look. Then ask somebody who knows the place whether people move like that there.

*For example: draw up a plan for each figure from a fixed seed, with its way, its pace and its stops. Settle in that plan who gives way to whom, so that the same facts give the same street and a check can run without the engine.*

## People seen from all sides

What should hold: **a person holds up from every side and at every step, and belongs to this place.** Their clothes fit the body and the hour, and the foot that carries them stays where it stands.

- **One body for many parts.** The same person can walk, ride and wait. Different clothes, bags and things in the hand keep the viewer from meeting them twice.
- **Clothes follow the body.** They keep a small gap, hang from what carries them and fold where the body bends. Look at them in the middle of a step, because everything fits at rest.
- **The planted foot stands still.** Measure how fast it moves backwards under the body, and set the pace of the animation so that this equals the speed of the walk. Otherwise people skate.
- **Few bodies, many people.** Ready-made people come in small numbers. Deal out clothes, hair, glasses and bags so that neighbours differ, and so that nobody seems to come by twice. Look at every face in the light of the scene and beside photographs of the place, because ready-made skin may be much paler or darker than that of the people there.
- **Whoever sits is measured on their own body.** A clip fits the skeleton it was made for. On a taller body the engine lifts the hips, and the person floats above the seat with both feet in the air.
- **What is thin is seen where the viewer passes.** Hair, straps and glasses can look right in the editor and vanish in the film. *For example, with Nanite: let it keep the area of the shape, as `import_scans.py` does for leaves, and draw thin sheets from both sides.*

*For example: a MetaHuman's body was taken out of the engine, clothes were cut around its measured sections, and the result was used for walkers, riders and bystanders. At 1.75 m/s its foot moved at 1.89 m/s, so the animation was played at 0.93 of its speed. This carried at walking distance. A blind reviewer still called the people modelled: the hair, the skin and the way the arms hang are open.*

**Limit:** read the licence of a character before its body leaves the engine. The files stay out of this repository, and nobody's face is used without their yes.

## Light and sound

- **Settle the light of the whole before the detail.** Put a view beside photographs of such a place at that hour, and compare how bright the sky is against the ground, how deep the shade is and what colour the distance has. A few quick trials of sun, sky, haze and exposure show which way to go, and every surface is judged in that light afterwards.
- Set the sun for the view that matters. Late morning left the wall at the bend in shade, and just after midday lit it.
- Confirm global illumination with `light_check.py`. It measures the shade of one view with and without it, and stops when there is no difference.
- **At night, give what glows a real light.** In a small trial, a hedge full of glowing bulbs did not light what stood around it.
- Confirm that sound plays, and say whether a person has listened to it.
