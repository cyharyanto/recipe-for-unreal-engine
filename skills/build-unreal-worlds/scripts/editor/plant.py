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
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("planted", n, "of", len(P), "kinds")
