"""Imports scanned models. ARGS: model names, and with them "force" (import again), "remake" (the shared materials), "retex" (the cut-outs).

Plants get the material with wind and with light through their leaves. Props keep the material they were scanned with. What is
already there is skipped. The sizes of all models end up in Source_Assets/gen/scan_sizes.json, for the generators."""

import asyncio
import json
import os
import unreal
import in_editor

MODELS = PROJECT + "Source_Assets/models/"
CUT_OUTS = PROJECT + "Source_Assets/cutouts/"
SIZES = PROJECT + "Source_Assets/gen/scan_sizes.json"
MATERIALS, SCANS = "/Game/World/Materials", "/Game/World/Scans"
WORDS = {"force", "remake", "retex"}
Property = unreal.MaterialProperty
UNNAMED_WIND = (0.03, 1.8, 0.003)  # sway, speed and flutter for a plant that scans.json does not name
# Metres. W: the point, O: the foot of the plant. The sway grows with height, and leaves flutter besides.
WIND = """float t = Time; float3 p = W / 100.0; float h = max(p.z - O.z / 100.0, 0); float ph = dot(O.xy, float2(.013, .017));
float gust = .55 + .45 * sin(t * .43 + p.x * .11 + p.y * .07) * sin(t * .19 + p.y * .05); float sway = Amp * gust * pow(h, 1.35) * (sin(t * Freq + ph) * .7 + sin(t * Freq * 2.3 + ph * 2) * .3 + .5);
float3 o = float3(-.35, .94, 0) * sway; o += Flut * gust * min(h * 3, 1) * float3(sin(t * 5.1 + dot(p, float3(9, 7, 5))), sin(t * 4.3 + dot(p, float3(6, 11, 8))), sin(t * 6.2 + dot(p, float3(8, 5, 10)))); return o * 100.0;"""
# No two plants have quite the same colour.
VARY = "return C * lerp(.78, 1.18, R) * lerp(float3(1.06,.98,.8), float3(.95,1.02,1.0), frac(R * 7.3));"


def shared_material(for_leaves):
    """The one material behind all leaves, or behind all bark. Every model gets an instance with its own pictures and wind."""
    path = f"{MATERIALS}/{'M_Leaf' if for_leaves else 'M_Bark'}"
    if in_editor.assets.does_asset_exist(path) and "remake" not in ARGS:
        return unreal.load_asset(path)
    material = in_editor.load_or_create(path, unreal.Material, unreal.MaterialFactoryNew)
    graph = in_editor.materials
    graph.delete_all_material_expressions(material)

    def number(name, value, y):
        return in_editor.add_node(material, "ScalarParameter", -900, y, parameter_name=name, default_value=value)

    def colour(name, value, x, y):
        return in_editor.add_node(material, "VectorParameter", x, y, parameter_name=name, default_value=unreal.LinearColor(*value, 1))

    def product(one, output, other, x, y):
        node = in_editor.add_node(material, "Multiply", x, y)
        graph.connect_material_expressions(one, output, node, "A")
        graph.connect_material_expressions(other, "", node, "B")
        return node

    picture = in_editor.add_node(material, "TextureSampleParameter2D", -600, -100, parameter_name="Diffuse")
    tinted = product(picture, "RGB", colour("Tint", (1, 1, 1), -900, -200), -300, -100)
    chance = in_editor.add_node(material, "PerInstanceRandom", -600, -300)
    varied = in_editor.add_code_node(material, VARY, [("C", tinted, ""), ("R", chance, "")], x=-150, y=-150)
    relief = in_editor.add_node(
        material,
        "TextureSampleParameter2D",
        -600,
        200,
        parameter_name="Normal",
        texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"),
        sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
    )
    at_rest = unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS
    wind = in_editor.add_code_node(
        material,
        WIND,
        [
            ("W", in_editor.add_node(material, "WorldPosition", -900, 700, world_position_shader_offset=at_rest), ""),
            ("O", in_editor.add_node(material, "ObjectPositionWS", -900, 800), ""),
            ("Time", in_editor.add_node(material, "Time", -900, 900), ""),
            ("Amp", number("WindAmp", 0.012, 1000), ""),
            ("Freq", number("WindFreq", 1.3, 1060), ""),
            ("Flut", number("Flutter", 0.004 if for_leaves else 0.0, 1120), ""),
        ],
        x=-300,
        y=700,
    )
    results = [
        (varied, "", Property.MP_BASE_COLOR),
        (relief, "RGB", Property.MP_NORMAL),
        (number("Rough", 0.62 if for_leaves else 0.85, 400), "", Property.MP_ROUGHNESS),
        (number("Spec", 0.3, 460), "", Property.MP_SPECULAR),
        (wind, "", Property.MP_WORLD_POSITION_OFFSET),
    ]
    if for_leaves:
        material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        material.set_editor_property("two_sided", True)
        material.set_editor_property("opacity_mask_clip_value", 0.4)
        light_through = product(varied, "", colour("Through", (0.85, 1.0, 0.35), -600, 550), -100, 500)
        results += [(picture, "A", Property.MP_OPACITY_MASK), (light_through, "", Property.MP_SUBSURFACE_COLOR)]
    for node, output, target in results:
        graph.connect_material_property(node, output, target)
    for use in ("used_with_nanite", "used_with_instanced_static_meshes"):
        material.set_editor_property(use, True)
    graph.recompile_material(material)
    in_editor.assets.save_loaded_asset(material)
    return material


def first_match(rules, model, otherwise):
    """Names in scans.json match by part, and the first match wins."""
    return next((rule for part, rule in rules.items() if part in model), otherwise)


def cut_out(stem):
    """Colour and mask in one picture, as fetch_assets.py joined them. None when this material has none."""
    file = f"{CUT_OUTS}{stem}_rgba.png"
    if not os.path.exists(file):
        return None
    path = f"{SCANS}/cutouts/T_{stem}"
    if not in_editor.assets.does_asset_exist(path) or "retex" in ARGS:
        in_editor.import_file(file, f"{SCANS}/cutouts", f"T_{stem}")
        texture = unreal.load_asset(path)
        for setting, value in dict(
            compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT,
            mip_gen_settings=unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP,
            do_scale_mips_for_alpha_coverage=True,  # or the leaves grow thin in the distance
            alpha_coverage_thresholds=unreal.Vector4(0, 0, 0, 0.4),
        ).items():
            texture.set_editor_property(setting, value)
        in_editor.assets.save_loaded_asset(texture)
    return unreal.load_asset(path)


class ScannedModel:
    """One model as its glTF file describes it, and the assets that came from it."""

    def __init__(self, name):
        self.name, self.folder = name, f"{SCANS}/{name}"
        self.file = f"{MODELS}{name}/{name}.gltf"
        with open(self.file) as file:
            self.description = json.load(file)

    def assets(self, kind):
        found = map(unreal.load_asset, in_editor.assets.list_assets(self.folder, True))
        return [asset for asset in found if isinstance(asset, kind)]

    def bring_in(self):
        options = in_editor.model_import(with_materials=True, nanite=True)
        in_editor.import_file(self.file, self.folder, options=options)

    def picture_name(self, reference):
        """The file name, without its ending, of the picture that a material refers to."""
        source = self.description["textures"][reference["index"]]["source"]
        return os.path.splitext(os.path.basename(self.description["images"][source]["uri"]))[0]

    def texture(self, reference):
        """The imported texture for a reference. Unreal changes the names a little, so they are compared by their beginning too."""
        if not reference:
            return None
        wanted = self.picture_name(reference).lower()
        textures = {t.get_name().lower(): t for t in self.assets(unreal.Texture2D)}
        return next((t for name, t in textures.items() if wanted in name or name.split("-")[0] in wanted), None)


def plant_material(model, entry):
    """An instance of the shared leaf or bark material for one material of the model."""
    leaves = entry.get("alphaMode", "OPAQUE") != "OPAQUE" or model.name in RULES["always_cut_out"]
    colour = entry["pbrMetallicRoughness"].get("baseColorTexture")
    diffuse, normal = model.texture(colour), model.texture(entry.get("normalTexture"))
    if leaves:
        diffuse = cut_out(model.picture_name(colour).split("_diff")[0]) or diffuse
    if not diffuse:
        raise RuntimeError(f"{model.name}: no colour texture arrived for {entry['name']}")
    material = in_editor.load_or_create(
        f"{model.folder}/MI_{entry['name']}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew
    )
    edit = in_editor.materials
    edit.set_material_instance_parent(material, LEAVES if leaves else BARK)
    edit.set_material_instance_texture_parameter_value(material, "Diffuse", diffuse)
    if normal:
        edit.set_material_instance_texture_parameter_value(material, "Normal", normal)
    sway, speed, flutter = first_match(RULES["wind"], model.name, UNNAMED_WIND)
    for name, value in (("WindAmp", sway), ("WindFreq", speed), ("Flutter", flutter if leaves else 0.0)):
        edit.set_material_instance_scalar_parameter_value(material, name, value)
    tint = first_match(RULES["tint"], model.name, (1, 1, 1))
    edit.set_material_instance_vector_parameter_value(material, "Tint", unreal.LinearColor(*tint, 1))
    if leaves:
        edit.set_material_instance_vector_parameter_value(material, "Through", unreal.LinearColor(0.7, 0.88, 0.55, 1))
    edit.update_material_instance(material)
    in_editor.assets.save_loaded_asset(material)
    return material


def dress(mesh, materials):
    """Gives every slot of a plant its material. Slots carry the material's name, sometimes with something in front."""
    for slot, entry in enumerate(mesh.get_editor_property("static_materials")):
        wanted = str(entry.get_editor_property("imported_material_slot_name")).lower()
        material = materials.get(wanted) or next((m for name, m in materials.items() if wanted.endswith(name)), None)
        if not material:
            raise RuntimeError(f"{mesh.get_name()}: no material fits the slot {wanted}")
        mesh.set_material(slot, material)


def keep_leaf_area(mesh):
    """Nanite makes leaves smaller in the distance, and a tree grows bald, unless it is told to keep their area."""
    settings, keep = mesh.get_editor_property("nanite_settings"), unreal.NaniteShapePreservation.PRESERVE_AREA
    if settings.get_editor_property("shape_preservation") != keep:
        settings.set_editor_property("shape_preservation", keep)
        mesh.set_editor_property("nanite_settings", settings)


def size_of(mesh):
    """Where the mesh is and what box it fills, in metres."""
    box = mesh.get_bounding_box()
    corners = {key: [corner.x / 100, corner.y / 100, corner.z / 100] for key, corner in (("lo", box.min), ("hi", box.max))}
    return {"path": mesh.get_path_name(), **corners}


with open(WORLD + "scans.json") as file:
    RULES = json.load(file)  # which models are props, how each kind moves in the wind, and its tint
LEAVES, BARK = shared_material(for_leaves=True), shared_material(for_leaves=False)
sizes = {}
if os.path.exists(SIZES):
    with open(SIZES) as file:
        sizes = json.load(file)
for name in [n for n in ARGS if n not in WORDS]:
    model, is_plant = ScannedModel(name), not any(part in name for part in RULES["props"])
    if not model.assets(unreal.StaticMesh) or "force" in ARGS:
        model.bring_in()
        await asyncio.sleep(0)
    materials = {m["name"].lower(): plant_material(model, m) for m in model.description["materials"]} if is_plant else {}
    for mesh in model.assets(unreal.StaticMesh):
        if is_plant:
            dress(mesh, materials)
            keep_leaf_area(mesh)
        sizes[mesh.get_name()] = size = size_of(mesh)
        print(" ", mesh.get_name(), [round(100 * (high - low)) for low, high in zip(size["lo"], size["hi"])], "cm")
    in_editor.assets.save_directory(model.folder, only_if_is_dirty=True)
with open(SIZES, "w") as file:
    json.dump(sizes, file, indent=1)
