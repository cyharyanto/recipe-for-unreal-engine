"""What scripts inside the editor have in common. ue.py sends it along with every script:  import in_editor"""

import asyncio
import os
import unreal

assets = unreal.EditorAssetLibrary
materials = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

WORLD_CONTENT = "/Game/World"  # everything that is built for this world lies below it
LEVEL = WORLD_CONTENT + "/World"
MESHES, MATERIALS, TEXTURES = WORLD_CONTENT + "/Meshes", WORLD_CONTENT + "/Materials", WORLD_CONTENT + "/Textures"
FILM_SEQUENCE = WORLD_CONTENT + "/Film/Walk"  # where the camera path lies as a Level Sequence
FILM_CLOCK = MATERIALS + "/MPC_FilmClock"  # tells the materials at which second of the film a render began
VIEW = "View_"  # the cameras of world.json's views carry this in front of their name


def object_path(asset):
    """The path of the thing inside an asset, which some of Unreal's settings want: /Game/A/B becomes /Game/A/B.B"""
    return f"{asset}.{asset.rsplit('/', 1)[1]}"


def set_properties(thing, **properties):
    for name, value in properties.items():
        thing.set_editor_property(name, value)


def override_look(owner, settings_name, **values):
    """Sets values of a camera's or a volume's post-process settings, which count only when each is also marked as overridden."""
    settings = owner.get_editor_property(settings_name)
    for name, value in values.items():
        set_properties(settings, **{"override_" + name: True, name: value})
    owner.set_editor_property(settings_name, settings)


def find_actor(label):
    """The actor in the open level with this label, or None."""
    return next((a for a in actors.get_all_level_actors() if a.get_actor_label() == label), None)


def view_cameras():
    """{view name: camera}, in the order of their names."""
    cameras = {a.get_actor_label(): a for a in actors.get_all_level_actors() if isinstance(a, unreal.CameraActor)}
    return {label.removeprefix(VIEW): cameras[label] for label in sorted(cameras) if label.startswith(VIEW)}


def load_or_create(path, kind, factory):
    """The asset at this path. When there is none yet, a new one of this class."""
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)
    folder, name = path.rsplit("/", 1)
    return asset_tools.create_asset(name, folder, kind, factory())


def import_file(file, folder, name=None, options=None, save=False):
    """Imports one file into a content folder, in place of what is there. Returns the paths of what came in."""
    task = unreal.AssetImportTask()
    task.filename, task.destination_path = file, folder
    if name:
        task.destination_name = name
    task.automated, task.replace_existing, task.save = True, True, save
    if options:
        task.options = options
    asset_tools.import_asset_tasks([task])
    return list(task.imported_object_paths)


def model_import(with_materials, nanite, recompute_normals=None):
    """How a model comes in. Collision is never made on import: what can be touched is decided by the world."""
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.material_pipeline.set_editor_property("import_materials", with_materials)
    pipeline.mesh_pipeline.set_editor_property("build_nanite", nanite)
    pipeline.mesh_pipeline.set_editor_property("collision", False)
    if recompute_normals is not None:
        pipeline.common_meshes_properties.set_editor_property("recompute_normals", recompute_normals)
    stack = unreal.InterchangePipelineStackOverride()
    stack.add_pipeline(pipeline)
    return stack


def add_node(material, kind, x=0, y=0, **properties):
    """A node in a material's graph, such as add_node(m, "Constant", r=0.5)."""
    node = materials.create_material_expression(material, getattr(unreal, "MaterialExpression" + kind), x, y)
    set_properties(node, **properties)
    return node


def add_code_node(material, code, inputs, returns="CMOT_FLOAT3", x=0, y=0):
    """A node with shader code. inputs: [(name in the code, node, output of that node)]."""
    node = add_node(material, "Custom", x, y, code=code, output_type=getattr(unreal.CustomMaterialOutputType, returns))
    slots = []
    for name, *_ in inputs:
        slot = unreal.CustomInput()
        slot.set_editor_property("input_name", name)
        slots.append(slot)
    node.set_editor_property("inputs", slots)
    for name, source, output in inputs:
        if not materials.connect_material_expressions(source, output, node, name):
            raise RuntimeError(f"{material.get_name()}: nothing arrives at {name!r}")
    return node


def film_clock(material, x=0, y=0):
    """The seconds of the film, as a node, for everything in a material that moves or changes. Unreal's own node Time counts from the
    start of each render. With it alone, flags, leaves and screens jump wherever two sections of a film join."""
    if not assets.does_asset_exist(FILM_CLOCK):
        start = unreal.CollectionScalarParameter()
        set_properties(start, parameter_name="Start", default_value=0.0)
        clock = load_or_create(FILM_CLOCK, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew)
        clock.set_editor_property("scalar_parameters", [start])
        assets.save_loaded_asset(clock)
    since_start = add_node(material, "Time", x - 300, y)
    start = add_node(material, "CollectionParameter", x - 300, y + 80, collection=unreal.load_asset(FILM_CLOCK), parameter_name="Start")
    seconds = add_node(material, "Add", x, y)
    for node, slot in ((since_start, "A"), (start, "B")):
        materials.connect_material_expressions(node, "", seconds, slot)
    return seconds


def reads_film_clock(material):
    nodes = materials.get_material_expressions(material.get_base_material())
    collections = [n.get_editor_property("collection") for n in nodes if isinstance(n, unreal.MaterialExpressionCollectionParameter)]
    return any(c and c.get_path_name() == object_path(FILM_CLOCK) for c in collections)


def set_film_clock(seconds):
    """Says at which second of the film the next render begins. Without a material that asks for it, there is nothing to set."""
    if not assets.does_asset_exist(FILM_CLOCK):
        return
    clock = unreal.load_asset(FILM_CLOCK)
    (start,) = clock.get_editor_property("scalar_parameters")
    if start.get_editor_property("default_value") != seconds:
        start.set_editor_property("default_value", seconds)
        clock.set_editor_property("scalar_parameters", [start])


# Metres. W: the point, O: the foot of the plant. The sway grows with height, and leaves flutter besides.
WIND = """float t = Time; float3 p = W / 100.0; float h = max(p.z - O.z / 100.0, 0); float ph = dot(O.xy, float2(.013, .017));
float gust = .55 + .45 * sin(t * .43 + p.x * .11 + p.y * .07) * sin(t * .19 + p.y * .05); float sway = Amp * gust * pow(h, 1.35) * (sin(t * Freq + ph) * .7 + sin(t * Freq * 2.3 + ph * 2) * .3 + .5);
float3 o = float3(-.35, .94, 0) * sway; o += Flut * gust * min(h * 3, 1) * float3(sin(t * 5.1 + dot(p, float3(9, 7, 5))), sin(t * 4.3 + dot(p, float3(6, 11, 8))), sin(t * 6.2 + dot(p, float3(8, 5, 10)))); return o * 100.0;"""


def wind_reach(material, height):
    """The farthest that WIND bends a plant of this height, in centimetres. Sway grows with height, flutter does not."""
    sway, flutter = (materials.get_material_instance_scalar_parameter_value(material, name) for name in ("WindAmp", "Flutter"))
    return 1 + 100 * (1.5 * sway * max(height, 0) ** 1.35 + flutter)


def declared_reach(material):
    """How far a material says that it moves things, in centimetres. An instance may say it itself, or leave it to its parent."""
    while isinstance(material, unreal.MaterialInstance):
        own = material.get_editor_property("base_property_overrides")
        if own.get_editor_property("override_max_world_position_offset_displacement"):
            return own.get_editor_property("max_world_position_offset_displacement")
        material = material.get_editor_property("parent")
    return material.get_editor_property("max_world_position_offset_displacement") if material else 0.0


def moves_its_points(material):
    base = material.get_base_material()
    offset = unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET
    return bool(base and materials.get_material_property_input_node(base, offset))


def shows_time(material):
    """Does the picture on the surface change with time, as on running water, a screen or a flame?"""
    base = material.get_base_material()
    nodes = materials.get_material_expressions(base) if base else []
    return any(isinstance(node, (unreal.MaterialExpressionTime, unreal.MaterialExpressionPanner)) for node in nodes)


def materials_in_level():
    """Every material that something in the open level wears, once, with one actor that wears it."""
    worn_by = {}
    for actor in actors.get_all_level_actors():
        for component in actor.get_components_by_class(unreal.MeshComponent):
            for material in component.get_materials():
                if material:
                    worn_by.setdefault(material, actor.get_actor_label())
    return worn_by


def ground_height(x, y, above, below, beside):
    """The height in metres of the first solid thing under a place, looked for between two heights. None when there is none.
    `beside` is any actor of the level; Unreal asks for one."""
    hit = unreal.SystemLibrary.line_trace_single(
        beside,
        unreal.Vector(x * 100, y * 100, above * 100),
        unreal.Vector(x * 100, y * 100, below * 100),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        [],
        unreal.DrawDebugTrace.NONE,
        True,
    )
    return hit.to_tuple()[4].z / 100 if hit else None


def keep_speed_in_background():
    """An editor whose window is not in front slows down, and what is measured there with it. This holds until the editor closes."""
    settings = unreal.load_object(None, "/Script/UnrealEd.Default__EditorPerformanceSettings")
    settings.set_editor_property("bThrottleCPUWhenNotForeground", False)


async def take_picture(file, camera, width, height, delay=1.0, patience=30):
    """What a camera sees, as a PNG file. Raises when none arrives within `patience` seconds."""
    if os.path.exists(file):
        os.remove(file)  # an old picture must not pass for a new one
    task = unreal.AutomationLibrary.take_high_res_screenshot(width, height, file, camera, delay=delay, force_game_view=True)
    for _ in range(patience * 10):
        await asyncio.sleep(0.1)
        if task.is_task_done() and os.path.exists(file):
            return
    raise RuntimeError(f"No picture arrived from {camera.get_actor_label()}.")
