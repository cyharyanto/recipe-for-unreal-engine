"""Runs in the editor. Puts the walk on the real walking surface, checks nothing is hit, and writes it as a Level Sequence."""

import json
import math
import unreal

R = PROJECT  # given by ue.py, like WORLD and ARGS
q = json.load(open(R + "Intermediate/film/path.json"))
N = len(q["x"])
fps = q["fps"]
L = unreal.SystemLibrary
V = unreal.Vector
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
acts = eas.get_all_level_actors()
me = [a for a in acts if a.get_actor_label() == "Sun"][0]


def down(x, y):
    h = L.line_trace_single(
        me,
        V(x * 100, y * 100, 215),
        V(x * 100, y * 100, -300),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True,
        [],
        unreal.DrawDebugTrace.NONE,
        True,
    )
    if not h:
        raise RuntimeError(f"no ground at {x:.2f},{y:.2f}")
    return h.to_tuple()[4].z / 100


z = [down(x, y) for x, y in zip(q["x"], q["y"])]


def smooth(a, s):
    k = [math.exp(-0.5 * (i / s) ** 2) for i in range(-int(3 * s), int(3 * s) + 1)]
    t = sum(k)
    h = len(k) // 2
    return [sum(w * a[min(max(i + j - h, 0), len(a) - 1)] for j, w in enumerate(k)) / t for i in range(len(a))]


e = smooth(z, 0.16 * fps)
pts = [V(q["x"][i] * 100, q["y"][i] * 100, (e[i] + q["eye"] + q["bob"][i]) * 100) for i in range(N)]
hits = {}
for i in range(0, N - 3, 3):  # shoulders and head against everything solid; 0.22 m radius
    for zz in (0, -50, -90):
        h = L.sphere_trace_single(
            me,
            pts[i] + V(0, 0, zz),
            pts[i + 3] + V(0, 0, zz),
            22,
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            True,
            [],
            unreal.DrawDebugTrace.NONE,
            True,
        )
        if h:
            a = h.to_tuple()[9]
            hits.setdefault(a.get_actor_label() if a else "?", []).append(round(i / fps, 1))
print("ground", round(min(z), 2), round(max(z), 2), "bumped into", hits or "nothing")
if hits:
    raise RuntimeError(f"The camera would touch something, at these seconds: {hits}. Move the path in film.json.")
pitch = [math.degrees(math.atan2(q["target_z"][i] - (e[i] + q["eye"]), q["target_d"][i])) + q["pitch_add"][i] for i in range(N)]
yaw, roll = list(q["yaw"]), list(q["roll"])
if q.get("spin_at"):  # a flight into a thing or out of it, from the place where the camera would stand; it may pass through what it films
    F = V(*(100 * k for k in q["spin_at"]))
    for i in range(N):
        away, look = pts[i] - F, q["spin_look"][i]
        far = away.length()
        part = q["spin_near_part"][i]
        way = away / far
        if q.get("spin_along"):  # the last of the way is straight on, so that the thing is met square and not from the side
            on = V(*q["spin_along"])
            way = way * (1 - part) + on / on.length() * part
            way = way / way.length()
        pts[i] = F + way * (far * math.exp(-math.log(far / (100 * q["spin_near"])) * part))
        to = F - pts[i]
        dy = (math.degrees(math.atan2(to.y, to.x)) - yaw[i] + 180) % 360 - 180
        yaw[i] += dy * look
        pitch[i] += (math.degrees(math.atan2(to.z, math.hypot(to.x, to.y))) - pitch[i]) * look
        roll[i] += q["spin_turn"][i]
A = "/Game/World/Film"
n = "Walk"
if unreal.EditorAssetLibrary.does_asset_exist(f"{A}/{n}"):
    unreal.EditorAssetLibrary.delete_asset(f"{A}/{n}")
s = unreal.AssetToolsHelpers.get_asset_tools().create_asset(n, A, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
s.set_display_rate(unreal.FrameRate(fps, 1))
s.set_playback_start(0)
s.set_playback_end(N)
cam = next((a for a in acts if a.get_actor_label() == "FilmCamera"), None) or eas.spawn_actor_from_class(unreal.CameraActor, pts[0])
cam.set_actor_label("FilmCamera")
c = cam.camera_component
c.set_field_of_view(q["fov"])
c.set_editor_property("aspect_ratio", 1.0)
c.set_editor_property("constrain_aspect_ratio", False)
S = c.get_editor_property("post_process_settings")
for k, v in dict(
    vignette_intensity=0.0, scene_fringe_intensity=0.0, motion_blur_amount=q["shutter"], motion_blur_max=12.0, film_grain_intensity=0.0
).items():
    S.set_editor_property("override_" + k, True)
    S.set_editor_property(k, v)  # lens effects are added after the crop, so each format gets its own
c.set_editor_property("post_process_settings", S)
b = s.add_possessable(cam)
tr = b.add_track(unreal.MovieScene3DTransformTrack)
sec = tr.add_section()
sec.set_start_frame_bounded(False)
sec.set_end_frame_bounded(False)
ch = sec.get_all_channels()
for i in range(N):
    for k, v in enumerate((pts[i].x, pts[i].y, pts[i].z, roll[i], pitch[i], yaw[i])):
        ch[k].add_key(unreal.FrameNumber(i), v, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
cut = s.add_track(unreal.MovieSceneCameraCutTrack).add_section()
cut.set_range(-1, N + 1)
cut.set_camera_binding_id(s.get_binding_id(b))
unreal.EditorAssetLibrary.save_loaded_asset(s)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
print("frames", N)
