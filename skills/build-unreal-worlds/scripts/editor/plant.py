"""Plants the instance lists as painted foliage, in place of what this script planted before."""

import asyncio
import json
import unreal
import in_editor

FOLDER = "/Game/World/Foliage"
LOW = 0.6  # metres: what is lower stops moving nearby and gives no indirect light, because there is so much of it


def wind_reach(material, height):
    """The farthest that the wind bends a plant of this height, in centimetres. It follows WIND in import_scans.py: sway grows
    with height, flutter does not."""
    sway, flutter = (in_editor.materials.get_material_instance_scalar_parameter_value(material, name) for name in ("WindAmp", "Flutter"))
    return 1 + 100 * (1.5 * sway * max(height, 0) ** 1.35 + flutter)


def declare_reach(material, centimetres):
    """Without it Unreal hides pieces of a plant that has bent away from its place. check_moving_materials.py finds what was forgotten."""
    own = material.get_editor_property("base_property_overrides")
    own.set_editor_property("override_max_world_position_offset_displacement", True)
    own.set_editor_property("max_world_position_offset_displacement", centimetres)
    material.set_editor_property("base_property_overrides", own)
    in_editor.materials.update_material_instance(material)
    in_editor.assets.save_loaded_asset(material)


def foliage_kind(name, mesh, height):
    kind = in_editor.load_or_create(
        f"{FOLDER}/FT_{name}", unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory
    )
    body = kind.get_editor_property("body_instance")
    body.set_editor_property("collision_enabled", unreal.CollisionEnabled.NO_COLLISION)
    for setting, value in dict(
        mesh=mesh,
        body_instance=body,
        world_position_offset_disable_distance=2500 if height < LOW else 9000,
        cast_shadow=True,
        affect_distance_field_lighting=False,
        affect_dynamic_indirect_lighting=height >= LOW,
    ).items():
        kind.set_editor_property(setting, value)
    in_editor.assets.save_loaded_asset(kind)
    return kind


def placed(plant):
    x, y, z, yaw, pitch, roll, scale = plant
    return unreal.Transform(
        unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll), unreal.Vector(scale, scale, scale)
    )


with open(PROJECT + "Source_Assets/gen/plants.json") as file:
    plants = json.load(file)
with open(WORLD + "scan_sizes.json") as file:
    models = json.load(file)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
foliage = unreal.InstancedFoliageActor
if in_editor.assets.does_directory_exist(FOLDER):
    for path in in_editor.assets.list_assets(FOLDER, False):
        foliage.remove_all_instances(world, unreal.load_asset(path))
reach = {}  # several plants of different height may share a material, so the tallest decides
for name, instances in plants.items():
    mesh, height = unreal.load_asset(models[name]["path"]), models[name]["hi"][2]
    foliage.add_instances(world, foliage_kind(name, mesh, height), [placed(plant) for plant in instances])
    tallest = height * max((plant[6] for plant in instances), default=1)
    for slot in mesh.get_editor_property("static_materials"):
        material = slot.get_editor_property("material_interface")
        if isinstance(material, unreal.MaterialInstanceConstant):
            reach[material] = max(reach.get(material, 0), wind_reach(material, tallest))
    await asyncio.sleep(0)
for material, centimetres in reach.items():
    declare_reach(material, centimetres)
in_editor.level.save_current_level()
print("planted", sum(map(len, plants.values())), "of", len(plants), "kinds")
