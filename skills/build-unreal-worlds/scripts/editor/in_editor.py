"""What scripts inside the editor have in common. ue.py sends it along with every script:  import in_editor"""

import asyncio
import os
import unreal

assets = unreal.EditorAssetLibrary
materials = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

FILM_SEQUENCE = "/Game/World/Film/Walk"  # where the camera path lies as a Level Sequence
VIEW = "View_"  # the cameras of world.json's views carry this in front of their name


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
    for name, value in properties.items():
        node.set_editor_property(name, value)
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
