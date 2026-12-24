"""Imports scanned models. ARGS: model names. Plants get the wind and leaf-light material; props keep their scanned one. Skips what is already there."""

import asyncio
import json
import os
import unreal

R = PROJECT + "Source_Assets/models/"
eal, L = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty
M = "/Game/World/Materials"
WIND = """float t = Time; float3 p = W / 100.0; float h = max(p.z - O.z / 100.0, 0); float ph = dot(O.xy, float2(.013, .017));
float gust = .55 + .45 * sin(t * .43 + p.x * .11 + p.y * .07) * sin(t * .19 + p.y * .05); float sway = Amp * gust * pow(h, 1.35) * (sin(t * Freq + ph) * .7 + sin(t * Freq * 2.3 + ph * 2) * .3 + .5);
float3 o = float3(-.35, .94, 0) * sway; o += Flut * gust * min(h * 3, 1) * float3(sin(t * 5.1 + dot(p, float3(9, 7, 5))), sin(t * 4.3 + dot(p, float3(6, 11, 8))), sin(t * 6.2 + dot(p, float3(8, 5, 10)))); return o * 100.0;"""


def ex(m, c, x=-600, y=0, **k):
    n = L.create_material_expression(m, getattr(unreal, "MaterialExpression" + c), x, y)
    for a, b in k.items():
        n.set_editor_property(a, b)
    return n


def master(leaf):
    n = "M_Leaf" if leaf else "M_Bark"
    p = f"{M}/{n}"
    if eal.does_asset_exist(p) and "remake" not in ARGS:
        return unreal.load_asset(p)
    m = unreal.load_asset(p) if eal.does_asset_exist(p) else at.create_asset(n, M, unreal.Material, unreal.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    ST = unreal.MaterialSamplerType
    sp = lambda k, v, y: ex(m, "ScalarParameter", -900, y, parameter_name=k, default_value=v)
    tn = ex(m, "VectorParameter", -900, -200, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    d = ex(m, "TextureSampleParameter2D", -600, -100, parameter_name="Diffuse")
    c = ex(m, "Multiply", -300, -100)
    L.connect_material_expressions(d, "RGB", c, "A")
    L.connect_material_expressions(tn, "", c, "B")
    rnd = ex(m, "PerInstanceRandom", -600, -300)
    v = ex(
        m,
        "Custom",
        -150,
        -150,
        code="return C * lerp(.78, 1.18, R) * lerp(float3(1.06,.98,.8), float3(.95,1.02,1.0), frac(R * 7.3));",
        output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    q = [unreal.CustomInput(), unreal.CustomInput()]
    q[0].set_editor_property("input_name", "C")
    q[1].set_editor_property("input_name", "R")
    v.set_editor_property("inputs", q)
    L.connect_material_expressions(c, "", v, "C")
    L.connect_material_expressions(rnd, "", v, "R")
    L.connect_material_property(v, "", MP.MP_BASE_COLOR)
    nt = ex(
        m,
        "TextureSampleParameter2D",
        -600,
        200,
        parameter_name="Normal",
        texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"),
        sampler_type=ST.SAMPLERTYPE_NORMAL,
    )
    L.connect_material_property(nt, "RGB", MP.MP_NORMAL)
    r = sp("Rough", 0.62 if leaf else 0.85, 400)
    L.connect_material_property(r, "", MP.MP_ROUGHNESS)
    s = sp("Spec", 0.3, 460)
    L.connect_material_property(s, "", MP.MP_SPECULAR)
    w = ex(m, "Custom", -300, 700, code=WIND, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    I = [
        (
            "W",
            ex(
                m,
                "WorldPosition",
                -900,
                700,
                world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
            ),
            "",
        ),
        ("O", ex(m, "ObjectPositionWS", -900, 800), ""),
        ("Time", ex(m, "Time", -900, 900), ""),
        ("Amp", sp("WindAmp", 0.012, 1000), ""),
        ("Freq", sp("WindFreq", 1.3, 1060), ""),
        ("Flut", sp("Flutter", 0.004 if leaf else 0.0, 1120), ""),
    ]
    lst = []
    for k, *_ in I:
        q = unreal.CustomInput()
        q.set_editor_property("input_name", k)
        lst.append(q)
    w.set_editor_property("inputs", lst)
    for k, n_, o in I:
        if not L.connect_material_expressions(n_, o, w, k):
            print("no link", k)
    L.connect_material_property(w, "", MP.MP_WORLD_POSITION_OFFSET)
    if leaf:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", 0.4)
        L.connect_material_property(d, "A", MP.MP_OPACITY_MASK)
        st = ex(
            m,
            "VectorParameter",
            -600,
            550,
            parameter_name="Through",
            default_value=unreal.LinearColor(0.85, 1.0, 0.35, 1),
        )
        u = ex(m, "Multiply", -100, 500)
        L.connect_material_expressions(v, "", u, "A")
        L.connect_material_expressions(st, "", u, "B")
        L.connect_material_property(u, "", MP.MP_SUBSURFACE_COLOR)
    for k in ("used_with_nanite", "used_with_instanced_static_meshes"):
        m.set_editor_property(k, True)
    L.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


leafm, barkm = master(True), master(False)
RULES = json.load(open(WORLD + "scans.json"))  # which models are props, how each kind moves in the wind, and its tint
PROPS, WINDY, TINT = RULES["props"], RULES["wind"], RULES["tint"]
TAB = PROJECT + "Source_Assets/gen/scan_sizes.json"
sizes = json.load(open(TAB)) if os.path.exists(TAB) else {}
for n in ARGS:
    if n in ("remake", "retex", "force"):
        continue
    D = f"/Game/World/Scans/{n}"
    prop = any(w in n for w in PROPS)
    done = [a for a in eal.list_assets(D, True) if isinstance(unreal.load_asset(a), unreal.StaticMesh)]
    if not done or "force" in ARGS:
        pl = unreal.InterchangeGenericAssetsPipeline()
        pl.material_pipeline.set_editor_property("import_materials", True)
        pl.mesh_pipeline.set_editor_property("build_nanite", True)
        pl.mesh_pipeline.set_editor_property("collision", False)
        ov = unreal.InterchangePipelineStackOverride()
        ov.add_pipeline(pl)
        t = unreal.AssetImportTask()
        t.filename = R + n + "/" + n + ".gltf"
        t.destination_path = D
        t.automated = True
        t.replace_existing = True
        t.save = False
        t.options = ov
        at.import_asset_tasks([t])
        await asyncio.sleep(0)
    objs = [unreal.load_asset(a) for a in eal.list_assets(D, True)]
    tx = {o.get_name().lower(): o for o in objs if isinstance(o, unreal.Texture2D)}
    g = json.load(open(R + n + "/" + n + ".gltf"))
    if not prop:
        wa = next((v for k, v in WINDY.items() if k in n), (0.03, 1.8, 0.003))
        mi = {}
        for i, q in enumerate(g["materials"]):
            leaf = q.get("alphaMode", "OPAQUE") != "OPAQUE" or n in RULES["always_cut_out"]
            pb = q["pbrMetallicRoughness"]
            im = lambda r: os.path.splitext(os.path.basename(g["images"][g["textures"][r["index"]]["source"]]["uri"]))[0].lower()
            f = lambda r: next((o for k, o in tx.items() if im(r) in k or k.split("-")[0] in im(r)), None) if r else None
            p = f"{D}/MI_{q['name']}"
            m = (
                unreal.load_asset(p)
                if eal.does_asset_exist(p)
                else at.create_asset("MI_" + q["name"], D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            )
            L.set_material_instance_parent(m, leafm if leaf else barkm)
            a, b = f(pb.get("baseColorTexture")), f(q.get("normalTexture"))
            cn = os.path.basename(g["images"][g["textures"][pb["baseColorTexture"]["index"]]["source"]]["uri"]).split("_diff")[0]
            rf = R + "../cutouts/" + cn + "_rgba.png"
            if leaf and os.path.exists(rf):
                rp = "/Game/World/Scans/cutouts/T_" + cn
                if not eal.does_asset_exist(rp) or "retex" in ARGS:
                    t = unreal.AssetImportTask()
                    t.filename = rf
                    t.destination_path = "/Game/World/Scans/cutouts"
                    t.destination_name = "T_" + cn
                    t.automated = True
                    t.replace_existing = True
                    at.import_asset_tasks([t])
                    o = unreal.load_asset(rp)
                    o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
                    o.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                    o.set_editor_property("do_scale_mips_for_alpha_coverage", True)
                    o.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.4))
                    eal.save_loaded_asset(o)
                a = unreal.load_asset(rp)
            if a:
                L.set_material_instance_texture_parameter_value(m, "Diffuse", a)
            else:
                print("no colour texture", n, q["name"], list(tx))
            if b:
                L.set_material_instance_texture_parameter_value(m, "Normal", b)
            for k, v in zip(("WindAmp", "WindFreq", "Flutter"), wa):
                L.set_material_instance_scalar_parameter_value(m, k, v if (leaf or k != "Flutter") else 0.0)
            tn = next((v for k, v in TINT.items() if k in n), (1, 1, 1))
            L.set_material_instance_vector_parameter_value(m, "Tint", unreal.LinearColor(*tn, 1))
            leaf and L.set_material_instance_vector_parameter_value(m, "Through", unreal.LinearColor(0.7, 0.88, 0.55, 1))
            L.update_material_instance(m)
            eal.save_loaded_asset(m)
            mi[q["name"].lower()] = m
    for sm in [o for o in objs if isinstance(o, unreal.StaticMesh)]:
        if not prop:
            for k, s in enumerate(sm.get_editor_property("static_materials")):
                nm = str(s.get_editor_property("imported_material_slot_name")).lower()
                m = mi.get(nm) or next((v for q, v in mi.items() if nm.endswith(q)), None)
                if m:
                    sm.set_material(k, m)
                else:
                    print("slot?", n, nm)
        b = sm.get_bounding_box()
        sizes[sm.get_name()] = dict(
            path=sm.get_path_name(),
            lo=[b.min.x / 100, b.min.y / 100, b.min.z / 100],
            hi=[b.max.x / 100, b.max.y / 100, b.max.z / 100],
        )
        ns = sm.get_editor_property("nanite_settings")
        print(" ", sm.get_name(), [round(getattr(b.max, k) - getattr(b.min, k)) for k in "xyz"], "cm")
        if not prop and ns.get_editor_property("shape_preservation") != unreal.NaniteShapePreservation.PRESERVE_AREA:
            ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)
            sm.set_editor_property("nanite_settings", ns)
    eal.save_directory(D, only_if_is_dirty=True)
json.dump(sizes, open(TAB, "w"), indent=1)
