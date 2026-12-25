"""ARGS: manifest name, then optional mesh names. Imports generated GLBs to /Game/World/Meshes. Safe to run twice."""

import json
import os
import unreal

ROOT = PROJECT  # given by ue.py, like WORLD and ARGS
DST = "/Game/World/Meshes"
eal = unreal.EditorAssetLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
infos = [j for q in ARGS[0].split(",") for j in json.load(open(ROOT + "Source_Assets/gen/" + q))]
only = set(ARGS[1:])
FINE = "greybox" not in ARGS[0]
GREY = {
    "Grass": (0.17, 0.2, 0.13),
    "Street": (0.2, 0.2, 0.21),
    "Render": (0.6, 0.57, 0.5),
    "Roof": (0.3, 0.3, 0.32),
    "Trim": (0.24, 0.1, 0.09),
    "Glass": (0.05, 0.06, 0.07),
    "Timber": (0.3, 0.25, 0.2),
    "Stone": (0.27, 0.26, 0.25),
    "Boards": (0.5, 0.5, 0.46),
    "Hedge": (0.09, 0.13, 0.07),
    "Tree": (0.07, 0.1, 0.06),
}


def grey(slot):
    p = "/Game/World/Grey/M_" + slot
    if eal.does_asset_exist(p):
        return unreal.load_asset(p)
    m = at.create_asset("M_" + slot, "/Game/World/Grey", unreal.Material, unreal.MaterialFactoryNew())
    L = unreal.MaterialEditingLibrary
    c = L.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    c.set_editor_property("constant", unreal.LinearColor(*GREY.get(slot, (0.5, 0.5, 0.5)), 1))
    r = L.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200)
    r.set_editor_property("r", 0.25 if slot == "Glass" else 0.85)
    L.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    L.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def surf(slot):
    p = "/Game/World/Materials/MI_" + slot
    return unreal.load_asset(p) if FINE and eal.does_asset_exist(p) else grey(slot)


for i in infos:
    n = i["name"]
    if only and n not in only:
        continue
    pl = unreal.InterchangeGenericAssetsPipeline()
    pl.material_pipeline.set_editor_property("import_materials", False)
    pl.mesh_pipeline.set_editor_property("build_nanite", i["tris"] > 2000)
    pl.mesh_pipeline.set_editor_property("collision", False)
    pl.common_meshes_properties.set_editor_property("recompute_normals", False)
    ov = unreal.InterchangePipelineStackOverride()
    ov.add_pipeline(pl)
    t = unreal.AssetImportTask()
    t.filename = ROOT + "Source_Assets/gen/" + n + ".glb"
    t.destination_path = DST
    t.destination_name = n
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = ov
    at.import_asset_tasks([t])
    sm = next(
        (unreal.load_asset(p) for p in t.imported_object_paths if isinstance(unreal.load_asset(p), unreal.StaticMesh)),
        None,
    )
    if not sm:
        print("IMPORT FAILED", n, list(t.imported_object_paths))
        continue
    mats = sm.get_editor_property("static_materials")
    for k, s in enumerate(mats):
        m = surf(str(s.get_editor_property("imported_material_slot_name")))
        (sm.get_material(k) == m) or sm.set_material(k, m)
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    if FINE and i["tris"] > 2000 and n not in ("CN_Walk",):
        ns = sm.get_editor_property("nanite_settings")
        want = 1.0 if i["tris"] < 60000 else 0.12
        if abs(ns.get_editor_property("fallback_percent_triangles") - want) > 1e-3:
            ns.set_editor_property("fallback_percent_triangles", want)
            sm.set_editor_property("nanite_settings", ns)  # each change rebuilds the mesh
    eal.save_loaded_asset(sm)
    b = sm.get_bounding_box()
    lo = [b.min.x, b.min.y, b.min.z]
    hi = [b.max.x, b.max.y, b.max.z]
    err = max(abs(p / 100 - q) for p, q in zip(lo + hi, i["min"] + i["max"]))
    print(
        n,
        sm.get_path_name(),
        "slots",
        [str(s.get_editor_property("imported_material_slot_name")) for s in mats],
        "worst size error m %.4f" % err,
    )
