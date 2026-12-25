"""What moves stays whole. Unreal hides what it thinks is covered, and judges that by the place where a thing was before its material moved it.
A material that moves its points therefore says how far it can move them. Without that, pieces of the thing vanish at the far end of
the movement. This looks at everything in the level and stops when a moving material does not say it. ARGS: none."""

import unreal

L, MOVE = unreal.MaterialEditingLibrary, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET


def reach(m):
    """How far a material says that it moves things, in centimetres. An instance may say it itself, or leave it to its parent."""
    while isinstance(m, unreal.MaterialInstance):
        own = m.get_editor_property("base_property_overrides")
        if own.get_editor_property("override_max_world_position_offset_displacement"):
            return own.get_editor_property("max_world_position_offset_displacement")
        m = m.get_editor_property("parent")
    return m.get_editor_property("max_world_position_offset_displacement") if m else 0.0


seen, silent, moving = set(), {}, 0
for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for part in actor.get_components_by_class(unreal.MeshComponent):
        for m in part.get_materials():
            if not m or m.get_path_name() in seen:
                continue
            seen.add(m.get_path_name())
            base = m.get_base_material()
            if base and L.get_material_property_input_node(base, MOVE):
                moving += 1
                if reach(m) <= 0:
                    silent.setdefault(actor.get_actor_label(), []).append(m.get_name())
if silent:
    raise RuntimeError(
        "These move, and do not say how far, so pieces of them can vanish: "
        + "; ".join(f"{who}: {', '.join(sorted(names)[:12])}" for who, names in silent.items())
        + ". Set max_world_position_offset_displacement on the material to the farthest movement, in centimetres. Plants get it from plant.py."
    )
print(f"{moving} moving materials, and all of them say how far")
