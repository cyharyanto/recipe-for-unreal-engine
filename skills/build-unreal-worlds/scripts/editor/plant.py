"""Plants the instance lists as painted foliage (replacing what this script planted before)."""

import asyncio
import json
import unreal

R = PROJECT  # given by ue.py, like WORLD and ARGS
P = json.load(open(R + "Source_Assets/gen/plants.json"))
S = json.load(open(WORLD + "scan_sizes.json"))
eal = unreal.EditorAssetLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
D = "/Game/World/Foliage"
IFA = unreal.InstancedFoliageActor
MEL = unreal.MaterialEditingLibrary


farthest = {}  # for each material the farthest that the wind bends any plant that wears it, in centimetres


def bends(mesh, tall):
    """Several plants of different height may share a material, so the tallest decides. It follows WIND in import_scans.py: sway
    grows with height, flutter does not."""
    for s in mesh.get_editor_property("static_materials"):
        m = s.get_editor_property("material_interface")
        if isinstance(m, unreal.MaterialInstanceConstant):
            sway, flutter = (MEL.get_material_instance_scalar_parameter_value(m, k) for k in ("WindAmp", "Flutter"))
            farthest[m] = max(farthest.get(m, 0), 1 + 100 * (1.5 * sway * max(tall, 0) ** 1.35 + flutter))


def say_how_far():
    """Without it Unreal hides pieces of a plant that has bent away from its place. whole.py checks that nothing was forgotten."""
    for m, reach in farthest.items():
        own = m.get_editor_property("base_property_overrides")
        own.set_editor_property("override_max_world_position_offset_displacement", True)
        own.set_editor_property("max_world_position_offset_displacement", reach)
        m.set_editor_property("base_property_overrides", own)
        MEL.update_material_instance(m)
        eal.save_loaded_asset(m)


for p in eal.list_assets(D, False) if eal.does_directory_exist(D) else []:
    IFA.remove_all_instances(w, unreal.load_asset(p))
n = 0
for k, L in P.items():
    p = f"{D}/FT_{k}"
    f = (
        unreal.load_asset(p)
        if eal.does_asset_exist(p)
        else at.create_asset("FT_" + k, D, unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
    )
    f.set_editor_property("mesh", unreal.load_asset(S[k]["path"]))
    h = S[k]["hi"][2]
    bends(unreal.load_asset(S[k]["path"]), h * max((q[6] for q in L), default=1))
    small = h < 0.6
    b = f.get_editor_property("body_instance")
    b.set_editor_property("collision_enabled", unreal.CollisionEnabled.NO_COLLISION)
    f.set_editor_property("body_instance", b)
    f.set_editor_property("world_position_offset_disable_distance", 2500 if small else 9000)
    f.set_editor_property("cast_shadow", True)
    f.set_editor_property("affect_distance_field_lighting", False)
    f.set_editor_property("affect_dynamic_indirect_lighting", not small)
    eal.save_loaded_asset(f)
    IFA.add_instances(
        w,
        f,
        [
            unreal.Transform(
                unreal.Vector(q[0] * 100, q[1] * 100, q[2] * 100),
                unreal.Rotator(pitch=q[4], yaw=q[3], roll=q[5]),
                unreal.Vector(q[6], q[6], q[6]),
            )
            for q in L
        ],
    )
    n += len(L)
    await asyncio.sleep(0)
say_how_far()
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("planted", n, "of", len(P), "kinds")
