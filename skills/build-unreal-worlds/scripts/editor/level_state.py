"""Writes down how every part of the open level stands: place, turn, size, collision, shape and materials. ARGS: the file to write.

Where a film moves things, all of them are looked at in its first moment. Otherwise a level whose clock had been moved, and the same one
after a restart, would be compared at two different moments."""

import asyncio
import json
import os
import unreal
import in_editor

(file,) = ARGS
STRANDS = getattr(unreal, "GroomComponent", ())  # hair and fur, when that part of the engine is switched on
SHAPES = ((unreal.StaticMeshComponent, "static_mesh"), (unreal.SkeletalMeshComponent, "skeletal_mesh_asset"))


def name_of(asset):
    """A material that is made while the level runs has another name each time, so it counts as none."""
    return asset.get_path_name() if asset and not isinstance(asset, unreal.MaterialInstanceDynamic) else None


def state_of(part):
    """Hair of strands follows the skin by itself. After a restart Unreal reports another place for it, while the pictures show it where it was,
    so its place and turn say nothing and are left out."""
    where, strands = part.get_world_transform(), isinstance(part, STRANDS)
    return {
        "place": None if strands else where.translation.to_tuple(),
        "turn": None if strands else where.rotation.to_tuple(),
        "size": where.scale3d.to_tuple(),
        "collision": str(part.get_collision_enabled()),
        "visible": part.is_visible(),
        "shape": next((name_of(part.get_editor_property(field)) for kind, field in SHAPES if isinstance(part, kind)), None),
        "materials": [name_of(m) for m in part.get_materials()],
    }


timeline = unreal.LevelSequenceEditorBlueprintLibrary
film = unreal.load_asset(in_editor.FILM_SEQUENCE) if in_editor.assets.does_asset_exist(in_editor.FILM_SEQUENCE) else None
if film:
    timeline.open_level_sequence(film)
    timeline.set_current_time(0)
    for _ in range(3):  # what hangs on a joint follows its pose one look later
        timeline.force_update()
        await asyncio.sleep(1)
parts = {}
for actor in in_editor.actors.get_all_level_actors():
    for part in actor.get_components_by_class(unreal.MeshComponent):
        parts[f"{actor.get_actor_label()} ({actor.get_name()}) / {part.get_name()}"] = state_of(part)
if film:
    timeline.close_level_sequence()
os.makedirs(os.path.dirname(file), exist_ok=True)
with open(file, "w") as out:
    json.dump({"editor": os.getpid(), "level": in_editor.level.get_current_level().get_path_name(), "parts": parts}, out)
print(len(parts), "parts are written down")
