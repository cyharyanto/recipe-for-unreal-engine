"""Writes down how every part of the open level stands: place, turn, size, collision, shape and materials. ARGS: the file to write."""

import json
import os
import unreal
import in_editor

(file,) = ARGS
SHAPES = ((unreal.StaticMeshComponent, "static_mesh"), (unreal.SkeletalMeshComponent, "skeletal_mesh_asset"))


def name_of(asset):
    """A material that is made while the level runs has another name each time, so it counts as none."""
    return asset.get_path_name() if asset and not isinstance(asset, unreal.MaterialInstanceDynamic) else None


def state_of(part):
    where = part.get_world_transform()
    return {
        "place": where.translation.to_tuple(),
        "turn": where.rotation.to_tuple(),
        "size": where.scale3d.to_tuple(),
        "collision": str(part.get_collision_enabled()),
        "visible": part.is_visible(),
        "shape": next((name_of(part.get_editor_property(field)) for kind, field in SHAPES if isinstance(part, kind)), None),
        "materials": [name_of(m) for m in part.get_materials()] if isinstance(part, unreal.MeshComponent) else [],
    }


parts = {}
for actor in in_editor.actors.get_all_level_actors():
    for part in actor.get_components_by_class(unreal.PrimitiveComponent):
        parts[f"{actor.get_actor_label()} ({actor.get_name()}) / {part.get_name()}"] = state_of(part)
os.makedirs(os.path.dirname(file), exist_ok=True)
with open(file, "w") as out:
    json.dump({"editor": os.getpid(), "level": in_editor.level.get_current_level().get_path_name(), "parts": parts}, out)
print(len(parts), "parts are written down")
