"""Imports generated meshes to /Game/World/Meshes. Safe to run twice. ARGS: manifest names joined by commas, then optional mesh names."""

import json
import unreal
import in_editor

GENERATED = PROJECT + "Source_Assets/gen/"
MESHES, SURFACES, GREYS = "/Game/World/Meshes", "/Game/World/Materials", "/Game/World/Grey"
DETAILED = 2000  # triangles: from here on a mesh is worth Nanite
HEAVY = 60_000  # triangles: from here on the version for ray tracing and collision keeps only a part of them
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


def grey_material(surface):
    """A plain colour, for the first look at the proportions and for a surface that has no material yet."""
    path = f"{GREYS}/M_{surface}"
    if in_editor.assets.does_asset_exist(path):
        return unreal.load_asset(path)
    material = in_editor.load_or_create(path, unreal.Material, unreal.MaterialFactoryNew)
    colour = in_editor.add_node(material, "Constant3Vector", -300, 0, constant=unreal.LinearColor(*GREY.get(surface, (0.5, 0.5, 0.5)), 1))
    roughness = in_editor.add_node(material, "Constant", -300, 200, r=0.25 if surface == "Glass" else 0.85)
    in_editor.materials.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    in_editor.materials.connect_material_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    in_editor.materials.recompile_material(material)
    in_editor.assets.save_loaded_asset(material)
    return material


def material_for(surface):
    path = f"{SURFACES}/MI_{surface}"
    return unreal.load_asset(path) if finished and in_editor.assets.does_asset_exist(path) else grey_material(surface)


def import_mesh(name, triangles):
    options = in_editor.model_import(with_materials=False, nanite=triangles > DETAILED, recompute_normals=False)
    came_in = in_editor.import_file(f"{GENERATED}{name}.glb", MESHES, name, options)
    mesh = next((asset for asset in map(unreal.load_asset, came_in) if isinstance(asset, unreal.StaticMesh)), None)
    if not mesh:
        raise RuntimeError(f"{name} was not imported. What came in: {came_in}")
    return mesh


def surfaces_of(mesh):
    return [str(slot.get_editor_property("imported_material_slot_name")) for slot in mesh.get_editor_property("static_materials")]


def dress(mesh):
    for slot, surface in enumerate(surfaces_of(mesh)):
        material = material_for(surface)
        if mesh.get_material(slot) != material:
            mesh.set_material(slot, material)


def set_fallback(mesh, triangles):
    """How much of the mesh is kept for ray tracing and for what feet touch. Each change rebuilds the mesh, so only when needed."""
    settings, share = mesh.get_editor_property("nanite_settings"), 1.0 if triangles < HEAVY else 0.12
    if abs(settings.get_editor_property("fallback_percent_triangles") - share) > 1e-3:
        settings.set_editor_property("fallback_percent_triangles", share)
        mesh.set_editor_property("nanite_settings", settings)


def size_error(mesh, lowest, highest):
    """The largest difference in metres between the corners that were generated and those that arrived."""
    box = mesh.get_bounding_box()
    arrived = [box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z]
    return max(abs(a / 100 - b) for a, b in zip(arrived, lowest + highest))


manifests, *only = ARGS
finished = "greybox" not in manifests
for manifest in manifests.split(","):
    with open(GENERATED + manifest) as file:
        entries = json.load(file)
    for entry in entries:
        name, triangles = entry["name"], entry["tris"]
        if only and name not in only:
            continue
        mesh = import_mesh(name, triangles)
        dress(mesh)
        mesh.get_editor_property("body_setup").set_editor_property(
            "collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        )
        if finished and triangles > DETAILED and name != "CN_Walk":
            set_fallback(mesh, triangles)
        in_editor.assets.save_loaded_asset(mesh)
        error = size_error(mesh, entry["min"], entry["max"])
        print(name, mesh.get_path_name(), "slots", surfaces_of(mesh), f"worst size error m {error:.4f}")
