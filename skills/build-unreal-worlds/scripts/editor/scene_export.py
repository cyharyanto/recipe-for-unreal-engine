"""Writes the finished level as it stands, whoever put a thing there: every shape once, and where each thing is at every moment.

ARGS: the folder to write to, the seconds between two moments, and the names of joints, such as foot_*, whose way is wanted.

The moments come from the film's sequence. The clock is really moved, and each place is read afterwards. Unreal's function that
tells an actor's places over time without that gave the same place for every moment, for what moves in a sequence inside another."""

import array
import fnmatch
import json
import math
import os
import unreal
import in_editor

folder, step, wanted_joints = ARGS[0], float(ARGS[1]), ARGS[2:]
MANY = 200_000  # triangles of a painted plant: a finer one is written as its coarse stand-in
scene, ask, lists = unreal.GeometryScript_SceneUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_List
timeline = unreal.LevelSequenceEditorBlueprintLibrary


def is_seen(component):
    actor = component.get_owner()
    if not component.is_visible() or component.get_editor_property("hidden_in_game") or actor.get_editor_property("hidden"):
        return False
    return not component.get_editor_property("is_editor_only")


def mesh_name(component):
    kind = "static_mesh" if isinstance(component, unreal.StaticMeshComponent) else "skeletal_mesh_asset"
    mesh = component.get_editor_property(kind)
    return mesh.get_path_name() if mesh else ""


def only(kind, answer):
    """Unreal answers some questions with several things. This is the one of a kind among them."""
    return next(part for part in (answer if isinstance(answer, tuple) else (answer,)) if isinstance(part, kind))


def copy_model(model, detail):
    shape, choice = unreal.DynamicMesh(), unreal.GeometryScriptMeshReadLOD(lod_type=detail)
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(model, shape, unreal.GeometryScriptCopyMeshFromAssetOptions(), choice)
    return shape


def write_shape(component, file):
    """The triangles of a component in its own space, in metres. People are taken in the pose that they have now.
    A model is taken as it was made. What Unreal keeps for drawing is a coarse stand-in when Nanite draws the model: one ground of
    436,464 triangles came out with 595, and up to 1.8 m beside the one that is seen. Only a painted plant of very many triangles
    is written as its stand-in: its place, its foot and its size are what is asked of it. Returns "exact", "coarse", or nothing
    when there is no shape."""
    detail, how = unreal.GeometryScriptLODType, "exact"
    if isinstance(component, unreal.InstancedStaticMeshComponent):  # one of the copies, and not all of them as one shape
        shape = copy_model(component.static_mesh, detail.SOURCE_MODEL)
        if shape.get_triangle_count() > MANY:
            shape, how = copy_model(component.static_mesh, detail.RENDER_DATA), "coarse"
    else:
        shape, choice = unreal.DynamicMesh(), unreal.GeometryScriptCopyMeshFromComponentOptions()
        if isinstance(component, unreal.StaticMeshComponent):
            choice.set_editor_property("requested_lod", unreal.GeometryScriptMeshReadLOD(lod_type=detail.SOURCE_MODEL))
        scene.copy_mesh_from_component(component, shape, choice, False)
    if not shape.get_triangle_count():
        return ""
    points = lists.convert_vector_list_to_array(only(unreal.GeometryScriptVectorList, ask.get_all_vertex_positions(shape, False)))
    triangles = lists.convert_triangle_list_to_array(only(unreal.GeometryScriptTriangleList, ask.get_all_triangle_indices(shape, False)))
    numbers, corners = array.array("f"), array.array("i")
    for p in points:
        numbers.extend((p.x / 100, p.y / 100, p.z / 100))
    for t in triangles:
        corners.extend((t.x, t.y, t.z))
    with open(file, "wb") as out:
        array.array("i", [len(points), len(triangles)]).tofile(out)
        numbers.tofile(out)
        corners.tofile(out)
    return how


def how_it_stirs(component):
    """What a material does to a thing that stays in its place: how far it moves the surface, in metres, and whether the picture runs."""
    worn = [m for m in component.get_materials() if m]
    reach = max((in_editor.declared_reach(m) for m in worn if in_editor.moves_its_points(m)), default=0.0)
    return {"stirs": reach / 100, "runs": any(in_editor.shows_time(m) for m in worn)}


def joints_of(component):
    if not isinstance(component, unreal.SkinnedMeshComponent):
        return []
    names = [str(component.get_bone_name(i)) for i in range(component.get_num_bones())]
    return [name for name in names if any(fnmatch.fnmatch(name, wanted) for wanted in wanted_joints)]


def in_metres(v):
    return [v.x / 100, v.y / 100, v.z / 100]


def placed(transform):
    p, r, s = transform.translation, transform.rotation, transform.scale3d
    return [*in_metres(p), r.x, r.y, r.z, r.w, s.x, s.y, s.z]


os.makedirs(folder, exist_ok=True)
for old in os.listdir(folder):
    os.remove(f"{folder}/{old}")
film = unreal.load_asset(in_editor.FILM_SEQUENCE) if in_editor.assets.does_asset_exist(in_editor.FILM_SEQUENCE) else None
moments = [0.0]
if film and step > 0:
    if not timeline.open_level_sequence(film):
        raise RuntimeError("The film's sequence does not open, so nothing that moves can be looked at.")
    rate = film.get_display_rate()
    rate = rate.numerator / rate.denominator
    length = film.get_playback_end() / rate
    moments = [i * step for i in range(max(1, math.ceil(length / step)))]  # the end itself lies outside the film


def go_to(second):
    if film and step > 0:
        timeline.set_current_time(round(second * rate))
        timeline.force_update()


go_to(0)
things, components, shapes, unread, eyes = [], [], {}, [], []
camera = in_editor.find_actor("FilmCamera")
for actor in in_editor.actors.get_all_level_actors():
    label = actor.get_actor_label()
    parts = [
        c
        for c in actor.get_components_by_class(unreal.MeshComponent)
        if isinstance(c, (unreal.StaticMeshComponent, unreal.SkinnedMeshComponent))
    ]
    parts = [c for c in parts if mesh_name(c) and is_seen(c)]
    for component in parts:
        posed = isinstance(component, unreal.SkinnedMeshComponent)
        shape = f"{label}/{component.get_name()}" if posed or isinstance(component, unreal.SplineMeshComponent) else mesh_name(component)
        if shape not in shapes:
            file = f"{len(shapes)}.bin"
            shapes[shape] = file, write_shape(component, f"{folder}/{file}")
        file, how = shapes[shape]
        if not how:
            unread.append(label)
            continue
        name = label if len(parts) == 1 else f"{label}/{component.get_name()}"
        entry = {"name": name, "shape": file, "how": how, "mesh": mesh_name(component).rsplit(".", 1)[-1], **how_it_stirs(component)}
        if isinstance(component, unreal.InstancedStaticMeshComponent):
            copies = [component.get_instance_transform(i, True) for i in range(component.get_instance_count())]
            entry["copies"] = [placed(only(unreal.Transform, t)) for t in copies]
        else:
            entry |= {"places": [], "joints": {name: [] for name in joints_of(component)}}
            components.append((component, entry["places"], entry["joints"]))
        things.append(entry)
for second in moments:
    go_to(second)
    if camera:
        eyes.append(in_metres(camera.get_actor_location()))
    for component, places, joints in components:
        places.append(placed(component.get_world_transform()))
        for name, way in joints.items():
            way.append(in_metres(component.get_socket_location(name)))
go_to(0)
for _, places, _ in components:  # what never moves is written once
    if all(place == places[0] for place in places):
        del places[1:]
with open(f"{folder}/scene.json", "w") as out:
    json.dump({"moments": moments, "eyes": eyes, "things": things, "unread": unread}, out)
print(f"{len(things)} things, {len(shapes)} shapes, {len(moments)} moments")
