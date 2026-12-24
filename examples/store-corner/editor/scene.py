"""Builds the level from what has been imported. ARGS[0]: mesh prefix (GB_ or CN_). Only touches actors tagged GEN, so hand-placed actors survive."""

import json
import math
import unreal

ROOT = PROJECT  # given by ue.py, like WORLD and ARGS
W = json.load(open(WORLD + "world.json"))
MAP = "/Game/World/World"
pre = ARGS[0]
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cur = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
if not cur.startswith(MAP):
    les.load_level(MAP) if eal.does_asset_exist(MAP) else les.new_level(MAP)
for a in eas.get_all_level_actors():
    if a.actor_has_tag("GEN"):
        eas.destroy_actor(a)


def spawn(cls, name, loc=(0, 0, 0), rot=(0, 0, 0)):
    """rot is (pitch, yaw, roll) in degrees"""
    a = eas.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]))
    a.set_actor_label(name)
    a.tags = ["GEN"]
    return a


have = {p.split(".")[-1]: p for p in eal.list_assets("/Game/World/Meshes", False)}
if pre == "GB_":
    use = [n for n in have if n.startswith("GB_")]
else:  # finished pieces, with the grey-box standing in for whatever is not built yet
    stand = {
        "GB_Shop": "CN_Shop",
        "GB_Neighbour": "CN_Store",
        "GB_Gates": "CN_Gates",
        "GB_Trees": "CN_Plants",
        "GB_Props": "props",
    }
    use = ["GB_Wall"] + [n for n in have if n.startswith("CN_")] + [g for g, c in stand.items() if c not in have and c not in ARGS]
for n in sorted(use):
    a = spawn(unreal.StaticMeshActor, n)
    c = a.static_mesh_component
    c.set_static_mesh(unreal.load_asset(have[n]))
    if n in ("CN_Walk", "GB_Wall") and pre != "GB_":
        c.set_visibility(False)
        c.set_editor_property("cast_shadow", False)  # what feet and shoulders touch
    if n in ("CN_Street", "CN_Ground", "CN_Wall", "CN_Fence", "CN_Litter"):
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
s = W["sun"]
sun = spawn(unreal.DirectionalLight, "Sun", (0, 0, 2000), (-s["altitude_deg"], s["azimuth_deg"] + 180, 0))
c = sun.light_component
c.set_mobility(unreal.ComponentMobility.MOVABLE)
c.set_editor_property("intensity", 110000.0)
c.set_editor_property("atmosphere_sun_light", True)
c.set_editor_property("light_source_angle", 0.545)
at_ = spawn(unreal.SkyAtmosphere, "Atmosphere").get_component_by_class(unreal.SkyAtmosphereComponent)
at_.set_editor_property("sky_luminance_factor", unreal.LinearColor(0.62, 0.84, 1.16, 1))  # matched to the reference skies
sk = spawn(unreal.SkyLight, "SkyLight", (0, 0, 1000)).light_component
sk.set_mobility(unreal.ComponentMobility.MOVABLE)
sk.set_editor_property("real_time_capture", True)
pp = spawn(unreal.PostProcessVolume, "Look")
pp.set_editor_property("unbound", True)
S = pp.get_editor_property("settings")


def setp(k, v):
    S.set_editor_property("override_" + k, True)
    S.set_editor_property(k, v)


setp("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
setp("auto_exposure_apply_physical_camera_exposure", True)
setp("camera_iso", 100.0)
setp("camera_shutter_speed", 125.0)
setp("depth_of_field_fstop", 13.0)
setp("auto_exposure_bias", 1.1)
setp("local_exposure_highlight_contrast_scale", 0.8)
setp("local_exposure_shadow_contrast_scale", 0.62)
setp("local_exposure_detail_strength", 1.0)
setp("lumen_scene_lighting_quality", 2.0)
setp("lumen_final_gather_quality", 2.0)
setp("lumen_max_trace_distance", 40000.0)
setp("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN)
setp("reflection_method", unreal.ReflectionMethod.LUMEN)
setp("bloom_intensity", 0.35)
setp("vignette_intensity", 0.2)
setp("motion_blur_amount", 0.0)
setp("film_grain_intensity", 0.1)
setp("scene_fringe_intensity", 0.12)
pp.set_editor_property("settings", S)


def ground(x, y):
    h = unreal.SystemLibrary.line_trace_single(
        sun,
        unreal.Vector(x * 100, y * 100, 220),
        unreal.Vector(x * 100, y * 100, -500),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        [],
        unreal.DrawDebugTrace.NONE,
        True,
    )
    return h.to_tuple()[4].z if h else None


FOV = 70.0
for k, v in W["views"].items():
    x, y = v["at"]
    z = v["z"] * 100 if "z" in v else ground(x, y) + 165
    L = [q * 100 for q in v["look"]]
    r = unreal.MathLibrary.find_look_at_rotation(unreal.Vector(x * 100, y * 100, z), unreal.Vector(*L))
    cam = spawn(unreal.CameraActor, "View_" + k, (x * 100, y * 100, z), (r.pitch, r.yaw, 0))
    cam.camera_component.set_field_of_view(FOV)
    cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
    print(k, "eye", round(z / 100, 2), "pitch %.1f" % r.pitch)
x, y = W["views"]["1_entry"]["at"]
spawn(unreal.PlayerStart, "Start", (x * 100, y * 100, ground(x, y) + 100), (0, 95, 0))
if pre != "GB_" and "props" in ARGS:
    S = json.load(open(WORLD + "scan_sizes.json"))
    D = json.load(open(WORLD + "dimensions.json"))
    deck = json.load(open(ROOT + "Source_Assets/gen/levels.json"))["deck"] * 100
    rnd = __import__("random").Random(W["seed"])
    for i, p in enumerate(W["props"]):
        x, y = p["at"]
        q = p.get("s", 1.0)
        z = (deck if p["on"] == "deck" else ground(x, y)) + p.get("up", 0) * 100
        parts = [v for v in S.values() if f"/Scans/{p['m']}/" in v["path"]]
        base = min(v["lo"][2] for v in parts) * 100 * q
        for k, v in enumerate(parts):
            a = spawn(unreal.StaticMeshActor, f"{p['m']}_{i}_{k}", (x * 100, y * 100, z - base), (0, p["yaw"], 0))
            a.static_mesh_component.set_static_mesh(unreal.load_asset(v["path"]))
            a.set_actor_scale3d(unreal.Vector(q, q, q))
            if "lean" in p:
                a.set_actor_rotation(unreal.Rotator(pitch=0, yaw=p["yaw"], roll=p["lean"]), False)
        if p.get("grow"):
            top = z + max(v["hi"][2] for v in parts) * 100 * q - 4
            for j in range(4):
                v = rnd.choice([v for k, v in S.items() if k.startswith("periwinkle_plant_0")])
                c = [(v["lo"][n] + v["hi"][n]) * 50 for n in (0, 1)]
                yw = rnd.uniform(0, 360)
                s_ = rnd.uniform(0.75, 1.05)
                co, si = math.cos(math.radians(yw)), math.sin(math.radians(yw))
                dx, dy = rnd.uniform(-6, 6), rnd.uniform(-6, 6)
                a = spawn(
                    unreal.StaticMeshActor,
                    f"pot_plant_{i}_{j}",
                    (x * 100 + dx - (c[0] * co - c[1] * si) * s_, y * 100 + dy - (c[0] * si + c[1] * co) * s_, top),
                    (rnd.uniform(-10, 10), yw, rnd.uniform(-10, 10)),
                )
                a.static_mesh_component.set_static_mesh(unreal.load_asset(v["path"]))
                a.set_actor_scale3d(unreal.Vector(s_, s_, s_))
                a.set_actor_enable_collision(False)
if pre != "GB_":
    sp = "/Game/World/Sound/ambience"
    if not eal.does_asset_exist(sp):
        t = unreal.AssetImportTask()
        t.filename = ROOT + "Source_Assets/sound/ambience.wav"
        t.destination_path = "/Game/World/Sound"
        t.destination_name = "ambience"
        t.automated = True
        t.replace_existing = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    sw = unreal.load_asset(sp)
    sw.set_editor_property("looping", True)
    eal.save_loaded_asset(sw)
    a = spawn(unreal.AmbientSound, "Ambience", (0, 500, 200))
    c = a.audio_component
    c.set_sound(sw)
    c.set_editor_property("allow_spatialization", False)
    c.set_editor_property("volume_multiplier", 0.55)
ws = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_world_settings()
ws.set_editor_property("default_game_mode", unreal.load_asset("/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode").generated_class())
les.save_current_level()
print("actors", sum(a.actor_has_tag("GEN") for a in eas.get_all_level_actors()))
