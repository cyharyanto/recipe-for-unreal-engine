"""What moves stays whole. Unreal hides what it thinks is covered, and judges that by the place where a thing was before its material moved it.
A material that moves its points therefore says how far it can move them. Without that, pieces of the thing vanish at the far end of
the movement. This looks at everything in the level and stops when a moving material does not say it. ARGS: none."""

import unreal
import in_editor


def declared_reach(material):
    """How far a material says that it moves things, in centimetres. An instance may say it itself, or leave it to its parent."""
    while isinstance(material, unreal.MaterialInstance):
        own = material.get_editor_property("base_property_overrides")
        if own.get_editor_property("override_max_world_position_offset_displacement"):
            return own.get_editor_property("max_world_position_offset_displacement")
        material = material.get_editor_property("parent")
    return material.get_editor_property("max_world_position_offset_displacement") if material else 0.0


def moves_its_points(material):
    base = material.get_base_material()
    offset = unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET
    return bool(base and in_editor.materials.get_material_property_input_node(base, offset))


worn_by = {}  # each material once, with one actor that wears it
for actor in in_editor.actors.get_all_level_actors():
    for component in actor.get_components_by_class(unreal.MeshComponent):
        for material in component.get_materials():
            if material:
                worn_by.setdefault(material, actor.get_actor_label())
moving = {material: actor for material, actor in worn_by.items() if moves_its_points(material)}
silent = {}
for material, actor in moving.items():
    if declared_reach(material) <= 0:
        silent.setdefault(actor, []).append(material.get_name())
if silent:
    raise RuntimeError(
        "These move, and do not say how far, so pieces of them can vanish: "
        + "; ".join(f"{actor}: {', '.join(sorted(names)[:12])}" for actor, names in silent.items())
        + ". Set max_world_position_offset_displacement on the material to the farthest movement, in centimetres. Plants get it from plant.py."
    )
print(f"{len(moving)} moving materials, and all of them say how far")
