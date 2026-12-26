"""What moves stays whole. Unreal hides what it thinks is covered, and judges that by the place where a thing was before its material moved it.
A material that moves its points therefore says how far it can move them. Without that, pieces of the thing vanish at the far end of
the movement. This looks at everything in the level and stops when a moving material does not say it. ARGS: none."""

import unreal
import in_editor


worn_by = {}  # each material once, with one actor that wears it
for actor in in_editor.actors.get_all_level_actors():
    for component in actor.get_components_by_class(unreal.MeshComponent):
        for material in component.get_materials():
            if material:
                worn_by.setdefault(material, actor.get_actor_label())
moving = {material: actor for material, actor in worn_by.items() if in_editor.moves_its_points(material)}
silent = {}
for material, actor in moving.items():
    if in_editor.declared_reach(material) <= 0:
        silent.setdefault(actor, []).append(material.get_name())
if silent:
    raise RuntimeError(
        "These move, and do not say how far, so pieces of them can vanish: "
        + "; ".join(f"{actor}: {', '.join(sorted(names)[:12])}" for actor, names in silent.items())
        + ". Set max_world_position_offset_displacement on the material to the farthest movement, in centimetres. Plants get it from plant.py."
    )
print(f"{len(moving)} moving materials, and all of them say how far")
