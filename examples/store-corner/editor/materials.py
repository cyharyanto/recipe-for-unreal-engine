"""Imports the texture sets and builds one shared surface material plus an instance per surface. Safe to run twice.

ARGS: "keep" leaves the shared material as it is and renews only the instances."""

import json
import os
import unreal
import in_editor
from in_editor import add_code_node, add_node

PICTURES = PROJECT + "Source_Assets/textures/"
SHARED = f"{in_editor.MATERIALS}/M_Surface"
graph = in_editor.materials
Property, Sampler = unreal.MaterialProperty, unreal.MaterialSamplerType

# What a surface in surfaces.json can say, and what holds when it does not. Vertex colours carry the rest: see kit/parts.py.
NUMBERS = dict(
    Scale=1.0,
    Sat=1.0,
    Contrast=1.0,
    Var=0.25,
    Macro=0.12,
    DirtAmt=0.6,
    LichAmt=0.5,
    RMul=1.0,
    RAdd=0.0,
    Polish=0.6,
    NStr=1.0,
    Mix=0.0,
    Scale2=1.0,
)
COLOURS = dict(Tint=(1, 1, 1), Tint2=(1, 1, 1), DirtCol=(0.45, 0.38, 0.3), LichCol=(0.42, 0.43, 0.34))
COLOUR = """
float R0 = RoughT; float3 c = Tex; float l = dot(c, float3(.3,.59,.11)); c = max(lerp(l.xxx, c, Sat), 0);
c = pow(c / .18, Contrast) * .18 * Tint;
if (Mix > 0.5) { float w = saturate((VC.g - .5) * 3 + .5 + (Tex2R.r - .5) * 1.6); float3 c2 = Tex2 * Tint2; c = lerp(c, c2, w); R0 = lerp(R0, Tex2R.g, w); }
float br = dot(Brk, float3(.333,.333,.333)); float mc = dot(Mac, float3(.333,.333,.333));
br = saturate((br - .18) * 2.2); mc = saturate((mc - .1) * 2.4);
c *= lerp(1 - Var, 1 + Var, VC.r); c *= lerp(1 - Macro, 1 + Macro, mc);
if (Mix < 0.5) { float d = saturate(VC.g * 1.5 - .25 + (br - .5) * .9); c *= lerp(float3(1,1,1), DirtCol, d * DirtAmt); }
float lm = smoothstep(.52, .66, VC.b * .75 + (br - .5) * .8 + (mc - .5) * .3); c = lerp(c, LichCol * (.55 + .9 * br), lm * LichAmt);
Rough = saturate(lerp(R0 * RMul + RAdd, (R0 * RMul + RAdd) * .6, VC.a * Polish)); return c;
"""
RELIEF = "float3 n = N1; if (Mix > .5) { float w = saturate((G - .5) * 3 + .5 + (H - .5) * 1.6); n = lerp(N1, N2, w); } return normalize(float3(n.xy * S, max(n.z, .05)));"
FROM_THREE_SIDES = "float3 a = abs(N); float2 q = a.z > .6 ? P.xy : (a.x > a.y ? P.yz : P.xz); return q / 100.0;"
# A dark room, a muslin half-curtain (green channel) and a clean reflection of the street.
SHOP_WINDOW = "float f = .5 + .5 * sin(UV.x * 95 + 1.6 * sin(UV.x * 23) + .5 * sin(UV.y * 3)); float3 cur = float3(.33,.31,.26) * (.25 + .75 * f) * (.8 + .2 * sin(UV.y * 400) * sin(UV.x * 400)); float3 room = float3(.022,.017,.012) * (.5 + .5 * sin(UV.x * 7 + 1)) * step(.45, frac(UV.y * 2.6)) + .006; return lerp(room, cur * .95, VC.g);"
DUSTY_PANE = "float2 e = min(frac(UV), 1 - frac(UV)); float edge = exp(-min(e.x, e.y) / .07); return saturate(.05 + .3 * edge + .16 * smoothstep(.35, .7, B.g));"


def texture(name, kind):
    """One picture of a texture set, imported when it is not there yet. None when the set has no such picture."""
    asset = f"T_{name}_{kind}"
    path = f"{in_editor.TEXTURES}/{asset}"
    if in_editor.assets.does_asset_exist(path):
        return unreal.load_asset(path)
    file = next((f for f in (f"{PICTURES}{name}_{kind}.{ending}" for ending in ("jpg", "png")) if os.path.exists(f)), None)
    if not file:
        return None
    in_editor.import_file(file, in_editor.TEXTURES, asset)
    picture = unreal.load_asset(path)
    if kind != "Diffuse":
        packing = unreal.TextureCompressionSettings
        packed = packing.TC_NORMALMAP if kind == "nor_dx" else packing.TC_MASKS
        in_editor.set_properties(picture, compression_settings=packed, srgb=False)
    in_editor.assets.save_loaded_asset(picture)
    return picture


def multiply(material, one, other, x, y):
    node = add_node(material, "Multiply", x, y)
    graph.connect_material_expressions(one, "", node, "A")
    graph.connect_material_expressions(other, "", node, "B")
    return node


def add_parameters(material):
    """{name: node} for everything that an instance can set."""
    nodes = {}
    for i, (name, value) in enumerate(NUMBERS.items()):
        nodes[name] = add_node(material, "ScalarParameter", -1500, i * 70, parameter_name=name, default_value=value)
    for i, (name, value) in enumerate(COLOURS.items()):
        colour = unreal.LinearColor(*value, 1)
        nodes[name] = add_node(material, "VectorParameter", -1500, 1000 + i * 160, parameter_name=name, default_value=colour)
    return nodes


def add_pictures(material, given):
    """{name: node} for the pictures: two texture sets, and two that break up what would repeat."""
    plain = add_node(material, "TextureCoordinate", -1500, -300)
    turned = add_code_node(material, "return UV.yx;", [("UV", plain, "")], "CMOT_FLOAT2", -1350, -380)
    grain = add_node(material, "StaticSwitchParameter", -1200, -300, parameter_name="GrainAlongU", default_value=False)
    graph.connect_material_expressions(turned, "", grain, "True")
    graph.connect_material_expressions(plain, "", grain, "False")
    first, second = multiply(material, grain, given["Scale"], -1000, -300), multiply(material, plain, given["Scale2"], -1000, -150)
    place, facing = add_node(material, "WorldPosition", -1500, 1700), add_node(material, "VertexNormalWS", -1500, 1850)
    in_world = add_code_node(material, FROM_THREE_SIDES, [("P", place, ""), ("N", facing, "")], "CMOT_FLOAT2", -1200, 1700)
    near = multiply(material, in_world, add_node(material, "Constant", -1200, 1850, r=0.55), -1000, 1700)
    wide = multiply(material, in_world, add_node(material, "Constant", -1200, 1950, r=0.13), -1000, 1900)
    colour, relief, mask = Sampler.SAMPLERTYPE_COLOR, Sampler.SAMPLERTYPE_NORMAL, Sampler.SAMPLERTYPE_MASKS
    nodes = {}
    for name, texture_set, kind, where, y, sampler in (
        ("Diffuse", "rock_boulder_dry", "Diffuse", first, -400, colour),
        ("Normal", "rock_boulder_dry", "nor_dx", first, -100, relief),
        ("Roughness", "rock_boulder_dry", "Rough", first, 200, mask),
        ("AO", "rock_boulder_dry", "AO", first, 350, mask),
        ("Diffuse2", "gravel_ground_01", "Diffuse", second, 500, colour),
        ("Normal2", "gravel_ground_01", "nor_dx", second, 800, relief),
        ("Roughness2", "gravel_ground_01", "Rough", second, 1000, mask),
        ("BreakUp", "worn_mossy_plasterwall", "Diffuse", near, 1300, colour),
        ("Macro", "worn_mossy_plasterwall", "Diffuse", wide, 1600, colour),
    ):
        nodes[name] = add_node(
            material,
            "TextureSampleParameter2D",
            -700,
            y,
            parameter_name=name,
            texture=texture(texture_set, kind),
            sampler_type=sampler,
            sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS,
        )
        graph.connect_material_expressions(where, "", nodes[name], "UVs")
    return nodes


def build_shared_material():
    material = in_editor.load_or_create(SHARED, unreal.Material, unreal.MaterialFactoryNew)
    graph.delete_all_material_expressions(material)
    given = add_parameters(material)
    seen = add_pictures(material, given)
    painted = add_node(material, "VertexColor", -700, 1900)
    all_four = add_node(material, "AppendVector", -450, 1900)
    graph.connect_material_expressions(painted, "", all_four, "A")
    graph.connect_material_expressions(painted, "A", all_four, "B")
    colour = add_code_node(
        material,
        COLOUR,
        [
            ("Tex", seen["Diffuse"], "RGB"),
            ("RoughT", seen["Roughness"], "R"),
            ("Tex2", seen["Diffuse2"], "RGB"),
            ("Tex2R", seen["Roughness2"], "RGB"),
            ("Brk", seen["BreakUp"], "RGB"),
            ("Mac", seen["Macro"], "RGB"),
            *((name, node, "") for name, node in given.items() if name not in ("Scale", "Scale2", "NStr")),
            ("VC", all_four, ""),
        ],
        x=-200,
    )
    roughness = unreal.CustomOutput()
    in_editor.set_properties(roughness, output_name="Rough", output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    colour.set_editor_property("additional_outputs", [roughness])
    relief = add_code_node(
        material,
        RELIEF,
        [
            ("N1", seen["Normal"], "RGB"),
            ("N2", seen["Normal2"], "RGB"),
            ("Mix", given["Mix"], ""),
            ("G", painted, "G"),
            ("H", seen["Roughness2"], "R"),
            ("S", given["NStr"], ""),
        ],
        x=-200,
        y=600,
    )
    for node, output, what in (
        (colour, "", Property.MP_BASE_COLOR),
        (colour, "Rough", Property.MP_ROUGHNESS),
        (relief, "", Property.MP_NORMAL),
        (seen["AO"], "R", Property.MP_AMBIENT_OCCLUSION),
    ):
        if not graph.connect_material_property(node, output, what):
            raise RuntimeError(f"M_Surface: nothing arrives at {what}")
    in_editor.set_properties(material, used_with_nanite=True, used_with_instanced_static_meshes=True)
    graph.recompile_material(material)
    in_editor.assets.save_loaded_asset(material)
    return material


def build_surface(name, shared, a, a2=None, grain=False, **values):
    """One surface of surfaces.json. a: its texture set; a2: a second one that shows where the vertex colour says so."""
    path = f"{in_editor.MATERIALS}/MI_{name}"
    surface = in_editor.load_or_create(path, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew)
    graph.set_material_instance_parent(surface, shared)
    for slot, kind in (("Diffuse", "Diffuse"), ("Normal", "nor_dx"), ("Roughness", "Rough"), ("AO", "AO")):
        picture = texture(a, kind)
        if picture:
            graph.set_material_instance_texture_parameter_value(surface, slot, picture)
        if a2 and kind != "AO":
            graph.set_material_instance_texture_parameter_value(surface, slot + "2", texture(a2, kind))
    values = {"Scale": 1 / sizes[a], "Mix": 1.0 if a2 else 0.0, **({"Scale2": 1 / sizes[a2]} if a2 else {}), **values}
    for setting, value in values.items():
        if setting in NUMBERS:
            graph.set_material_instance_scalar_parameter_value(surface, setting, value)
        else:
            graph.set_material_instance_vector_parameter_value(surface, setting, unreal.LinearColor(*value, 1))
    graph.set_material_instance_static_switch_parameter_value(surface, "GrainAlongU", grain)
    graph.update_material_instance(surface)
    in_editor.assets.save_loaded_asset(surface)


def build_own_material(name, fill):
    """A surface that needs a graph of its own. fill(material) returns {property: (node, output)}."""
    material = in_editor.load_or_create(f"{in_editor.MATERIALS}/MI_{name}", unreal.Material, unreal.MaterialFactoryNew)
    graph.delete_all_material_expressions(material)
    for what, (node, output) in fill(material).items():
        graph.connect_material_property(node, output, what)
    material.set_editor_property("used_with_nanite", True)
    graph.recompile_material(material)
    in_editor.assets.save_loaded_asset(material)


def shop_window(material):
    """Opaque on purpose: what is behind the panes is painted on them."""
    painted, where = add_node(material, "VertexColor", -400), add_node(material, "TextureCoordinate", -400, 200)
    return {
        Property.MP_BASE_COLOR: (add_code_node(material, SHOP_WINDOW, [("UV", where, ""), ("VC", painted, "")], x=-200), ""),
        Property.MP_ROUGHNESS: (add_node(material, "Constant", -200, 300, r=0.045), ""),
        Property.MP_SPECULAR: (add_node(material, "Constant", -200, 380, r=0.55), ""),
    }


def painted_sign(material):
    return {
        Property.MP_BASE_COLOR: (add_node(material, "TextureSample", -400, texture=texture("sign", "Diffuse")), "RGB"),
        Property.MP_ROUGHNESS: (add_node(material, "Constant", -200, 300, r=0.62), ""),
    }


def lantern_glass(material):
    """Truly see-through, unlike the shop windows: thin dusty panes, dirtier into the corners."""
    in_editor.set_properties(
        material,
        blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT,
        translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
        two_sided=True,
    )
    where = add_node(material, "TextureCoordinate", -700, 200)
    dust = add_node(material, "TextureSample", -500, 300, texture=texture("worn_mossy_plasterwall", "Diffuse"))
    graph.connect_material_expressions(where, "", dust, "UVs")
    return {
        Property.MP_BASE_COLOR: (add_node(material, "Constant3Vector", -200, 0, constant=unreal.LinearColor(0.34, 0.33, 0.29, 1)), ""),
        Property.MP_OPACITY: (
            add_code_node(material, DUSTY_PANE, [("UV", where, ""), ("B", dust, "RGB")], "CMOT_FLOAT1", -200, 200),
            "",
        ),
        Property.MP_ROUGHNESS: (add_node(material, "Constant", -200, 400, r=0.08), ""),
        Property.MP_SPECULAR: (add_node(material, "Constant", -200, 480, r=0.5), ""),
    }


with open(WORLD + "texture_sizes.json") as file:
    sizes = json.load(file)  # metres that one picture covers
with open(WORLD + "surfaces.json") as file:
    surfaces = json.load(file)
keep = "keep" in ARGS and in_editor.assets.does_asset_exist(SHARED)
shared = unreal.load_asset(SHARED) if keep else build_shared_material()
for name, facts in surfaces.items():
    build_surface(name, shared, **facts)
for name, fill in (("Glass", shop_window), ("LampGlass", lantern_glass), ("Sign", painted_sign)):
    build_own_material(name, fill)
print("surfaces", len(surfaces))
