"""Names what will jump wherever two sections of a film join. Unreal's time starts from zero with every render, so a material that reads
it by itself begins its movement anew. It looks into the materials of the level, and not into functions that they call. ARGS: none."""

import in_editor

alone = {}
for material, actor in in_editor.materials_in_level().items():
    if in_editor.shows_time(material) and not in_editor.reads_film_clock(material):
        alone.setdefault(material.get_base_material().get_name(), actor)
if alone:
    print("These materials keep a time of their own and jump at each join: " + "; ".join(f"{m} on {a}" for m, a in sorted(alone.items())))
    print("Use in_editor.film_clock in place of the node Time, or make sure that nobody sees them at a join.")
else:
    print("Every material that changes with time follows the clock of the film.")
