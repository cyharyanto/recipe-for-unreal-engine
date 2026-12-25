"""Imports the texture sets and builds one shared surface material plus an instance per surface. Safe to run twice."""

import json
import os
import unreal

ROOT = PROJECT  # given by ue.py, like WORLD and ARGS
SRC = ROOT + "Source_Assets/textures/"
T = "/Game/World/Textures"
M = "/Game/World/Materials"
eal, L = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
X = unreal
DIM = json.load(open(WORLD + "texture_sizes.json"))


def tex(a, k):
    n = f"T_{a}_{k}"
    p = f"{T}/{n}"
    if eal.does_asset_exist(p):
        return unreal.load_asset(p)
    f = next((SRC + f"{a}_{k}.{e}" for e in ("jpg", "png") if os.path.exists(SRC + f"{a}_{k}.{e}")), None)
    if not f:
        return None
    t = unreal.AssetImportTask()
    t.filename = f
    t.destination_path = T
    t.destination_name = n
    t.automated = True
    t.replace_existing = True
    t.save = False
    at.import_asset_tasks([t])
    o = unreal.load_asset(p)
    if k == "nor_dx":
        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        o.set_editor_property("srgb", False)
    elif k != "Diffuse":
        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        o.set_editor_property("srgb", False)
    eal.save_loaded_asset(o)
    return o


CODE = """
float3 c = Tex; float l = dot(c, float3(.3,.59,.11)); c = max(lerp(l.xxx, c, Sat), 0);
c = pow(c / .18, Contrast) * .18 * Tint;
if (Mix > 0.5) { float w = saturate((VC.g - .5) * 3 + .5 + (Tex2R.r - .5) * 1.6); float3 c2 = Tex2 * Tint2; c = lerp(c, c2, w); Rough0 = lerp(Rough0, Tex2R.g, w); }
float br = dot(Brk, float3(.333,.333,.333)); float mc = dot(Mac, float3(.333,.333,.333));
br = saturate((br - .18) * 2.2 + .5 - .5); br = saturate(br); mc = saturate((mc - .1) * 2.4);
c *= lerp(1 - Var, 1 + Var, VC.r); c *= lerp(1 - Macro, 1 + Macro, mc);
if (Mix < 0.5) { float d = saturate(VC.g * 1.5 - .25 + (br - .5) * .9); c *= lerp(float3(1,1,1), DirtCol, d * DirtAmt); }
float lm = smoothstep(.52, .66, VC.b * .75 + (br - .5) * .8 + (mc - .5) * .3); c = lerp(c, LichCol * (.55 + .9 * br), lm * LichAmt);
Rough = saturate(lerp(Rough0 * RMul + RAdd, (Rough0 * RMul + RAdd) * .6, VC.a * Polish)); return c;
"""
SC = dict(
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
VE = dict(Tint=(1, 1, 1), Tint2=(1, 1, 1), DirtCol=(0.45, 0.38, 0.3), LichCol=(0.42, 0.43, 0.34))


def master():
    p = f"{M}/M_Surface"
    if eal.does_asset_exist(p):
        m = unreal.load_asset(p)
        L.delete_all_material_expressions(m)
    else:
        m = at.create_asset("M_Surface", M, unreal.Material, unreal.MaterialFactoryNew())
    e = lambda c, x, y: L.create_material_expression(m, getattr(X, "MaterialExpression" + c), x, y)
    S, V = {}, {}
    for i, (k, v) in enumerate(SC.items()):
        n = e("ScalarParameter", -1500, i * 70)
        n.set_editor_property("parameter_name", k)
        n.set_editor_property("default_value", v)
        S[k] = n
    for i, (k, v) in enumerate(VE.items()):
        n = e("VectorParameter", -1500, 1000 + i * 160)
        n.set_editor_property("parameter_name", k)
        n.set_editor_property("default_value", unreal.LinearColor(*v, 1))
        V[k] = n
    uv0 = e("TextureCoordinate", -1500, -300)
    sw = e("StaticSwitchParameter", -1200, -300)
    sw.set_editor_property("parameter_name", "GrainAlongU")
    sw.set_editor_property("default_value", False)
    fl = e("Custom", -1350, -380)
    fl.set_editor_property("code", "return UV.yx;")
    fl.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", "UV")
    fl.set_editor_property("inputs", [ci])
    L.connect_material_expressions(uv0, "", fl, "UV")
    L.connect_material_expressions(fl, "", sw, "True")
    L.connect_material_expressions(uv0, "", sw, "False")

    def mul(a, b, x, y):
        n = e("Multiply", x, y)
        L.connect_material_expressions(a, "", n, "A")
        L.connect_material_expressions(b, "", n, "B")
        return n

    uv = mul(sw, S["Scale"], -1000, -300)
    uv2 = mul(uv0, S["Scale2"], -1000, -150)
    wp = e("WorldPosition", -1500, 1700)
    wm = e("Custom", -1200, 1700)
    wm.set_editor_property("code", "float3 a = abs(N); float2 q = a.z > .6 ? P.xy : (a.x > a.y ? P.yz : P.xz); return q / 100.0;")
    wm.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    a, b = unreal.CustomInput(), unreal.CustomInput()
    a.set_editor_property("input_name", "P")
    b.set_editor_property("input_name", "N")
    wm.set_editor_property("inputs", [a, b])
    vn = e("VertexNormalWS", -1500, 1850)
    L.connect_material_expressions(wp, "", wm, "P")
    L.connect_material_expressions(vn, "", wm, "N")
    k1, k2 = e("Constant", -1200, 1850), e("Constant", -1200, 1950)
    k1.set_editor_property("r", 0.55)
    k2.set_editor_property("r", 0.13)
    ST = unreal.MaterialSamplerType

    def ts(name, a, k, uvn, y, st):
        n = e("TextureSampleParameter2D", -700, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("texture", tex(a, k))
        n.set_editor_property("sampler_type", st)
        n.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        L.connect_material_expressions(uvn, "", n, "UVs")
        return n

    d = ts("Diffuse", "rock_boulder_dry", "Diffuse", uv, -400, ST.SAMPLERTYPE_COLOR)
    n0 = ts("Normal", "rock_boulder_dry", "nor_dx", uv, -100, ST.SAMPLERTYPE_NORMAL)
    r = ts("Roughness", "rock_boulder_dry", "Rough", uv, 200, ST.SAMPLERTYPE_MASKS)
    ao = ts("AO", "rock_boulder_dry", "AO", uv, 350, ST.SAMPLERTYPE_MASKS)
    d2 = ts("Diffuse2", "gravel_ground_01", "Diffuse", uv2, 500, ST.SAMPLERTYPE_COLOR)
    n2 = ts("Normal2", "gravel_ground_01", "nor_dx", uv2, 800, ST.SAMPLERTYPE_NORMAL)
    r2 = ts("Roughness2", "gravel_ground_01", "Rough", uv2, 1000, ST.SAMPLERTYPE_MASKS)
    bk = ts("BreakUp", "worn_mossy_plasterwall", "Diffuse", mul(wm, k1, -1000, 1700), 1300, ST.SAMPLERTYPE_COLOR)
    mc = ts("Macro", "worn_mossy_plasterwall", "Diffuse", mul(wm, k2, -1000, 1900), 1600, ST.SAMPLERTYPE_COLOR)
    vc = e("VertexColor", -700, 1900)
    c = e("Custom", -200, 0)
    c.set_editor_property(
        "code",
        CODE.replace("Rough0 = lerp", "R0 = lerp").replace("Rough0", "R0").replace("float3 c = Tex;", "float R0 = RoughT; float3 c = Tex;"),
    )
    c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = (
        [
            ("Tex", d, "RGB"),
            ("RoughT", r, "R"),
            ("Tex2", d2, "RGB"),
            ("Tex2R", r2, "RGB"),
            ("Brk", bk, "RGB"),
            ("Mac", mc, "RGB"),
        ]
        + [(k, S[k], "") for k in SC if k not in ("Scale", "Scale2", "NStr")]
        + [(k, V[k], "") for k in VE]
    )
    lst = []
    for k, *_ in ins + [("VC",)]:
        q = unreal.CustomInput()
        q.set_editor_property("input_name", k)
        lst.append(q)
    c.set_editor_property("inputs", lst)
    o = unreal.CustomOutput()
    o.set_editor_property("output_name", "Rough")
    o.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    c.set_editor_property("additional_outputs", [o])
    for k, n, out in ins:
        if not L.connect_material_expressions(n, out, c, k):
            print("no link", k)
    ap = e("AppendVector", -450, 1900)
    L.connect_material_expressions(vc, "", ap, "A")
    L.connect_material_expressions(vc, "A", ap, "B")
    if not L.connect_material_expressions(ap, "", c, "VC"):
        print("no link VC")
    nn = e("Custom", -200, 600)
    nn.set_editor_property(
        "code",
        "float3 n = N1; if (Mix > .5) { float w = saturate((G - .5) * 3 + .5 + (H - .5) * 1.6); n = lerp(N1, N2, w); } return normalize(float3(n.xy * S, max(n.z, .05)));",
    )
    nn.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    lst = []
    links = [
        ("N1", n0, "RGB"),
        ("N2", n2, "RGB"),
        ("Mix", S["Mix"], ""),
        ("G", vc, "G"),
        ("H", r2, "R"),
        ("S", S["NStr"], ""),
    ]
    for k, *_ in links:
        q = unreal.CustomInput()
        q.set_editor_property("input_name", k)
        lst.append(q)
    nn.set_editor_property("inputs", lst)
    for k, n, out in links:
        if not L.connect_material_expressions(n, out, nn, k):
            print("no link", k)
    L.connect_material_property(c, "", MP.MP_BASE_COLOR)
    print("rough", L.connect_material_property(c, "Rough", MP.MP_ROUGHNESS))
    L.connect_material_property(nn, "", MP.MP_NORMAL)
    L.connect_material_property(ao, "R", MP.MP_AMBIENT_OCCLUSION)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    L.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def inst(name, parent, a, a2=None, grain=False, **kw):
    p = f"{M}/MI_{name}"
    i = (
        unreal.load_asset(p)
        if eal.does_asset_exist(p)
        else at.create_asset("MI_" + name, M, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    )
    L.set_material_instance_parent(i, parent)
    for s, k in (("Diffuse", "Diffuse"), ("Normal", "nor_dx"), ("Roughness", "Rough"), ("AO", "AO")):
        t = tex(a, k)
        if t:
            L.set_material_instance_texture_parameter_value(i, s, t)
        if a2 and k != "AO":
            L.set_material_instance_texture_parameter_value(i, s + "2", tex(a2, k))
    kw.setdefault("Scale", 1 / DIM[a])
    kw["Mix"] = 1.0 if a2 else 0.0
    if a2:
        kw.setdefault("Scale2", 1 / DIM[a2])
    for k, v in kw.items():
        if k in SC:
            L.set_material_instance_scalar_parameter_value(i, k, v)
        else:
            L.set_material_instance_vector_parameter_value(i, k, unreal.LinearColor(*v, 1))
    L.set_material_instance_static_switch_parameter_value(i, "GrainAlongU", grain)
    L.update_material_instance(i)
    eal.save_loaded_asset(i)


P = json.load(open(WORLD + "surfaces.json"))
mm = unreal.load_asset(f"{M}/M_Surface") if "keep" in ARGS and eal.does_asset_exist(f"{M}/M_Surface") else master()
for k, v in P.items():
    inst(k, mm, **{q: (tuple(z) if isinstance(z, list) else z) for q, z in v.items()})
print("instances", len(P))


def simple(name, build):
    p = f"{M}/MI_{name}"
    m = unreal.load_asset(p) if eal.does_asset_exist(p) else at.create_asset("MI_" + name, M, unreal.Material, unreal.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    build(m)
    m.set_editor_property("used_with_nanite", True)
    L.recompile_material(m)
    eal.save_loaded_asset(m)


def ex(m, c, x=-400, y=0, **k):
    n = L.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), x, y)
    for a, b in k.items():
        n.set_editor_property(a, b)
    return n


def hl(m, code, ins, typ="CMOT_FLOAT3", y=0):
    n = ex(m, "Custom", -200, y, code=code, output_type=getattr(unreal.CustomMaterialOutputType, typ))
    l = []
    for k, *_ in ins:
        q = unreal.CustomInput()
        q.set_editor_property("input_name", k)
        l.append(q)
    n.set_editor_property("inputs", l)
    for k, s, o in ins:
        L.connect_material_expressions(s, o, n, k)
    return n


def glass(
    m,
):  # opaque on purpose: dark room, a muslin half-curtain (green channel) and a clean reflection of the street
    vc = ex(m, "VertexColor")
    uv = ex(m, "TextureCoordinate", -400, 200)
    c = hl(
        m,
        "float f = .5 + .5 * sin(UV.x * 95 + 1.6 * sin(UV.x * 23) + .5 * sin(UV.y * 3)); float3 cur = float3(.33,.31,.26) * (.25 + .75 * f) * (.8 + .2 * sin(UV.y * 400) * sin(UV.x * 400)); float3 room = float3(.022,.017,.012) * (.5 + .5 * sin(UV.x * 7 + 1)) * step(.45, frac(UV.y * 2.6)) + .006; return lerp(room, cur * .95, VC.g);",
        [("UV", uv, ""), ("VC", vc, "")],
    )
    r = ex(m, "Constant", -200, 300, r=0.045)
    s = ex(m, "Constant", -200, 380, r=0.55)
    L.connect_material_property(c, "", MP.MP_BASE_COLOR)
    L.connect_material_property(r, "", MP.MP_ROUGHNESS)
    L.connect_material_property(s, "", MP.MP_SPECULAR)


def sign(m):
    d = ex(m, "TextureSample", texture=tex("sign", "Diffuse"))
    r = ex(m, "Constant", -200, 300, r=0.62)
    L.connect_material_property(d, "RGB", MP.MP_BASE_COLOR)
    L.connect_material_property(r, "", MP.MP_ROUGHNESS)


def lampglass(m):  # truly see-through, unlike the shop windows: thin dusty panes, dirtier into the corners
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)
    uv = ex(m, "TextureCoordinate", -700, 200)
    br = ex(m, "TextureSample", -500, 300, texture=tex("worn_mossy_plasterwall", "Diffuse"))
    L.connect_material_expressions(uv, "", br, "UVs")
    o = hl(
        m,
        "float2 e = min(frac(UV), 1 - frac(UV)); float edge = exp(-min(e.x, e.y) / .07); return saturate(.05 + .3 * edge + .16 * smoothstep(.35, .7, B.g));",
        [("UV", uv, ""), ("B", br, "RGB")],
        "CMOT_FLOAT1",
        200,
    )
    c = ex(m, "Constant3Vector", -200, 0, constant=unreal.LinearColor(0.34, 0.33, 0.29, 1))
    r = ex(m, "Constant", -200, 400, r=0.08)
    s = ex(m, "Constant", -200, 480, r=0.5)
    for n, q in ((c, MP.MP_BASE_COLOR), (o, MP.MP_OPACITY), (r, MP.MP_ROUGHNESS), (s, MP.MP_SPECULAR)):
        L.connect_material_property(n, "", q)


simple("Glass", glass)
simple("LampGlass", lampglass)
simple("Sign", sign)
