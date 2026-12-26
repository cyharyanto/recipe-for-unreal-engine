"""Builds the level from what has been imported. ARGS: the mesh prefix (GB_ or CN_), then what is already built besides the meshes.
Only touches actors tagged GEN, so hand-placed actors survive."""

import json
import math
import random
import unreal
import in_editor

GAME_MODE = "/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode"
VIEW_ANGLE = 70.0
STAND_INS = {  # grey piece: what replaces it once that is built
    "GB_Shop": "CN_Shop",
    "GB_Neighbour": "CN_Store",
    "GB_Gates": "CN_Gates",
    "GB_Trees": "CN_Plants",
    "GB_Props": "props",
}
ONLY_TOUCHED = ("CN_Walk", "GB_Wall")  # what feet and shoulders meet, and nobody sees
ONLY_SEEN = ("CN_Street", "CN_Ground", "CN_Wall", "CN_Fence", "CN_Litter")
prefix, *built = ARGS
finished = prefix != "GB_"


def read(path):
    with open(path) as file:
        return json.load(file)


def open_level():
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if not editor.get_editor_world().get_path_name().startswith(in_editor.LEVEL):
        exists = in_editor.assets.does_asset_exist(in_editor.LEVEL)
        (in_editor.level.load_level if exists else in_editor.level.new_level)(in_editor.LEVEL)
    for actor in in_editor.actors.get_all_level_actors():
        if actor.actor_has_tag("GEN"):
            in_editor.actors.destroy_actor(actor)


def spawn(kind, label, place=(0, 0, 0), turn=(0, 0, 0)):
    """place in centimetres; turn is (pitch, yaw, roll) in degrees."""
    pitch, yaw, roll = turn
    actor = in_editor.actors.spawn_actor_from_class(kind, unreal.Vector(*place), unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll))
    actor.set_actor_label(label)
    actor.tags = ["GEN"]
    return actor


def spawn_mesh(label, mesh, place=(0, 0, 0), turn=(0, 0, 0)):
    actor = spawn(unreal.StaticMeshActor, label, place, turn)
    actor.static_mesh_component.set_static_mesh(unreal.load_asset(mesh))
    return actor


def spawn_meshes():
    """The finished pieces, with the grey ones in place of whatever is not built yet."""
    found = {path.split(".")[-1]: path for path in in_editor.assets.list_assets(in_editor.MESHES, False)}
    names = [name for name in found if name.startswith(prefix)]
    if finished:
        names += ["GB_Wall"] + [grey for grey, own in STAND_INS.items() if own not in found and own not in built]
    for name in sorted(names):
        component = spawn_mesh(name, found[name]).static_mesh_component
        if finished and name in ONLY_TOUCHED:
            component.set_visibility(False)
            component.set_editor_property("cast_shadow", False)
        if name in ONLY_SEEN:
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)


def spawn_sun_and_sky():
    facts = world["sun"]
    sun = spawn(unreal.DirectionalLight, "Sun", (0, 0, 2000), (-facts["altitude_deg"], facts["azimuth_deg"] + 180, 0))
    light = sun.light_component
    light.set_mobility(unreal.ComponentMobility.MOVABLE)
    in_editor.set_properties(light, intensity=110000.0, atmosphere_sun_light=True, light_source_angle=0.545)
    air = spawn(unreal.SkyAtmosphere, "Atmosphere").get_component_by_class(unreal.SkyAtmosphereComponent)
    air.set_editor_property("sky_luminance_factor", unreal.LinearColor(0.62, 0.84, 1.16, 1))  # matched to the reference skies
    sky = spawn(unreal.SkyLight, "SkyLight", (0, 0, 1000)).light_component
    sky.set_mobility(unreal.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", True)
    return sun


def set_look():
    """Exposure as on a camera in sunlight, global illumination by Lumen, and a lens with few faults."""
    volume = spawn(unreal.PostProcessVolume, "Look")
    volume.set_editor_property("unbound", True)
    in_editor.override_look(
        volume,
        "settings",
        auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,
        auto_exposure_apply_physical_camera_exposure=True,
        camera_iso=100.0,
        camera_shutter_speed=125.0,
        depth_of_field_fstop=13.0,
        auto_exposure_bias=1.1,
        local_exposure_highlight_contrast_scale=0.8,
        local_exposure_shadow_contrast_scale=0.62,
        local_exposure_detail_strength=1.0,
        lumen_scene_lighting_quality=2.0,
        lumen_final_gather_quality=2.0,
        lumen_max_trace_distance=40000.0,
        dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.LUMEN,
        reflection_method=unreal.ReflectionMethod.LUMEN,
        bloom_intensity=0.35,
        vignette_intensity=0.2,
        motion_blur_amount=0.0,
        film_grain_intensity=0.1,
        scene_fringe_intensity=0.12,
    )


def ground(x, y):
    """The height of the ground in centimetres."""
    height = in_editor.ground_height(x, y, above=2.2, below=-5, beside=sun)
    if height is None:
        raise RuntimeError(f"There is no ground at {x}, {y}.")
    return height * 100


def spawn_views():
    """A camera for every view of world.json. Without a height of its own it stands at eye level."""
    for name, view in world["views"].items():
        x, y = view["at"]
        z = view["z"] * 100 if "z" in view else ground(x, y) + eye_height
        eye = unreal.Vector(x * 100, y * 100, z)
        turn = unreal.MathLibrary.find_look_at_rotation(eye, unreal.Vector(*(100 * k for k in view["look"])))
        camera = spawn(unreal.CameraActor, in_editor.VIEW + name, (x * 100, y * 100, z), (turn.pitch, turn.yaw, 0)).camera_component
        camera.set_field_of_view(VIEW_ANGLE)
        camera.set_editor_property("constrain_aspect_ratio", False)
        print(name, "eye", round(z / 100, 2), f"pitch {turn.pitch:.1f}")
    x, y = world["views"]["1_entry"]["at"]
    spawn(unreal.PlayerStart, "Start", (x * 100, y * 100, ground(x, y) + 100), (0, 95, 0))


def place_props():
    scans = read(WORLD + "scan_sizes.json")
    deck = read(PROJECT + "Source_Assets/gen/levels.json")["deck"] * 100
    chance = random.Random(world["seed"])
    for i, prop in enumerate(world["props"]):
        x, y = prop["at"]
        scale = prop.get("s", 1.0)
        z = (deck if prop["on"] == "deck" else ground(x, y)) + prop.get("up", 0) * 100
        parts = [scan for scan in scans.values() if f"/Scans/{prop['m']}/" in scan["path"]]
        base = min(scan["lo"][2] for scan in parts) * 100 * scale
        for k, scan in enumerate(parts):
            turn = (0, prop["yaw"], prop.get("lean", 0))
            actor = spawn_mesh(f"{prop['m']}_{i}_{k}", scan["path"], (x * 100, y * 100, z - base), turn)
            actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        if prop.get("grow"):
            rim = z + max(scan["hi"][2] for scan in parts) * 100 * scale - 4
            leaves = [scan for name, scan in scans.items() if name.startswith("periwinkle_plant_0")]
            plant_pot(f"pot_plant_{i}", (x * 100, y * 100, rim), leaves, chance)


def plant_pot(label, rim, leaves, chance):
    """Four plants out of one pot, each turned and tilted by chance, and each standing on its own middle."""
    x, y, z = rim
    for j in range(4):
        scan = chance.choice(leaves)
        middle_x, middle_y = ((scan["lo"][n] + scan["hi"][n]) * 50 for n in (0, 1))
        yaw = chance.uniform(0, 360)
        scale = chance.uniform(0.75, 1.05)
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        dx, dy = chance.uniform(-6, 6), chance.uniform(-6, 6)
        place = (x + dx - (middle_x * c - middle_y * s) * scale, y + dy - (middle_x * s + middle_y * c) * scale, z)
        actor = spawn_mesh(f"{label}_{j}", scan["path"], place, (chance.uniform(-10, 10), yaw, chance.uniform(-10, 10)))
        actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        actor.set_actor_enable_collision(False)


def add_ambience():
    folder = in_editor.WORLD_CONTENT + "/Sound"
    if not in_editor.assets.does_asset_exist(folder + "/ambience"):
        in_editor.import_file(PROJECT + "Source_Assets/sound/ambience.wav", folder, "ambience")
    sound = unreal.load_asset(folder + "/ambience")
    sound.set_editor_property("looping", True)
    in_editor.assets.save_loaded_asset(sound)
    speaker = spawn(unreal.AmbientSound, "Ambience", (0, 500, 200)).audio_component
    speaker.set_sound(sound)
    in_editor.set_properties(speaker, allow_spatialization=False, volume_multiplier=0.55)


world = read(WORLD + "world.json")
eye_height = read(WORLD + "dimensions.json")["eye_height"]["v"] / 10
open_level()
spawn_meshes()
sun = spawn_sun_and_sky()
set_look()
spawn_views()
if finished and "props" in built:
    place_props()
if finished:
    add_ambience()
settings = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_world_settings()
settings.set_editor_property("default_game_mode", unreal.load_asset(GAME_MODE).generated_class())
in_editor.level.save_current_level()
print("actors", sum(actor.actor_has_tag("GEN") for actor in in_editor.actors.get_all_level_actors()))
