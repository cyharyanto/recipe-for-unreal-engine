"""Puts the planned camera path on the real walking surface, checks that it touches nothing, and writes it as a Level Sequence.

ARGS: the file that film.py path wrote. A path that bumps into something is refused, with the seconds at which it does."""

import json
import math
import unreal
import in_editor

SHOULDERS = 22  # centimetres to each side: how wide a grown-up is
BODY = (0, -50, -90)  # centimetres from the eye: head, shoulders, hips of somebody who walks


def smooth(values, spread):
    """A soft average over the neighbours, with the ends held."""
    reach, last = int(3 * spread), len(values) - 1
    weights = [math.exp(-0.5 * (i / spread) ** 2) for i in range(-reach, reach + 1)]
    return [sum(w * values[min(max(i + j - reach, 0), last)] for j, w in enumerate(weights)) / sum(weights) for i in range(len(values))]


def ground_under(x, y):
    height = in_editor.ground_height(x, y, above=2.15, below=-3, beside=sun)  # from below the roofs
    if height is None:
        raise RuntimeError(f"no ground at {x:.2f},{y:.2f}")
    return height


def bumps(places, fps, size, body):
    """{what is touched: [seconds]} for somebody of this size who moves through these places."""
    touched = {}
    for i in range(0, len(places) - 3, 3):
        for height in (size * part for part in body):
            hit = unreal.SystemLibrary.sphere_trace_single(
                sun,
                places[i] + unreal.Vector(0, 0, height),
                places[i + 3] + unreal.Vector(0, 0, height),
                size * SHOULDERS,
                unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                True,
                [],
                unreal.DrawDebugTrace.NONE,
                True,
            )
            if hit:
                actor = hit.to_tuple()[9]
                touched.setdefault(actor.get_actor_label() if actor else "?", []).append(round(i / fps, 1))
    return touched


def spin_through(poses, plan):
    """The flight into a thing or out of it, from the place where the camera would stand. It may pass through what it films."""
    centre, near = unreal.Vector(*(100 * k for k in plan["spin_at"])), 100 * plan["spin_near"]
    for i, (place, roll, pitch, yaw) in enumerate(poses):
        look, part = plan["spin_look"][i], plan["spin_near_part"][i]
        away = place - centre
        far = away.length()
        way = away / far
        if plan.get("spin_along"):  # the last of the way is straight on, so that the thing is met square and not from the side
            straight = unreal.Vector(*plan["spin_along"])
            way = way * (1 - part) + straight / straight.length() * part
            way = way / way.length()
        place = centre + way * (far * math.exp(-math.log(far / near) * part))
        toward = centre - place
        turn = (math.degrees(math.atan2(toward.y, toward.x)) - yaw + 180) % 360 - 180
        tilt = math.degrees(math.atan2(toward.z, math.hypot(toward.x, toward.y))) - pitch
        poses[i] = (place, roll + plan["spin_turn"][i], pitch + tilt * look, yaw + turn * look)


def set_up_camera(plan, place):
    camera = in_editor.find_actor("FilmCamera") or in_editor.actors.spawn_actor_from_class(unreal.CameraActor, place)
    camera.set_actor_label("FilmCamera")
    component = camera.camera_component
    component.set_field_of_view(plan["fov"])
    component.set_editor_property("aspect_ratio", 1.0)
    component.set_editor_property("constrain_aspect_ratio", False)
    in_editor.override_look(
        component,
        "post_process_settings",
        vignette_intensity=0.0,  # the effects of a lens are added after the crop, so each format gets its own
        scene_fringe_intensity=0.0,
        film_grain_intensity=0.0,
        motion_blur_amount=plan["shutter"],
        motion_blur_max=12.0,
    )
    return camera


def write_sequence(camera, poses, fps):
    path = in_editor.FILM_SEQUENCE
    if in_editor.assets.does_asset_exist(path):
        in_editor.assets.delete_asset(path)
    sequence = in_editor.load_or_create(path, unreal.LevelSequence, unreal.LevelSequenceFactoryNew)
    sequence.set_display_rate(unreal.FrameRate(fps, 1))
    sequence.set_playback_start(0)
    sequence.set_playback_end(len(poses))
    binding = sequence.add_possessable(camera)
    movement = binding.add_track(unreal.MovieScene3DTransformTrack).add_section()
    movement.set_start_frame_bounded(False)
    movement.set_end_frame_bounded(False)
    channels = movement.get_all_channels()
    for i, (place, roll, pitch, yaw) in enumerate(poses):
        for channel, value in zip(channels, (place.x, place.y, place.z, roll, pitch, yaw)):
            channel.add_key(unreal.FrameNumber(i), value, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    cut = sequence.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-1, len(poses) + 1)
    cut.set_camera_binding_id(sequence.get_binding_id(binding))
    in_editor.assets.save_loaded_asset(sequence)


with open(ARGS[0]) as file:
    plan = json.load(file)
sun = in_editor.find_actor("Sun")
if not sun:
    raise RuntimeError("The level has no actor that is called Sun. Run the world's scene script first.")
if "z" in plan:  # flies or drifts, and needs no ground
    eyes, body = plan["z"], (0,)
else:
    ground = [ground_under(x, y) for x, y in zip(plan["x"], plan["y"])]
    eyes, body = [height + plan["eye"] for height in smooth(ground, 0.16 * plan["fps"])], BODY
places = [unreal.Vector(x * 100, y * 100, (eye + bob) * 100) for x, y, eye, bob in zip(plan["x"], plan["y"], eyes, plan["bob"])]
touched = bumps(places, plan["fps"], plan["size"], body)
print("eyes from", round(min(eyes), 3), "to", round(max(eyes), 3), "m, bumped into", touched or "nothing")
if touched:
    raise RuntimeError(f"The camera would touch something, at these seconds: {touched}. Move the path in film.json.")
pitches = [
    math.degrees(math.atan2(z - eye, d)) + add for z, eye, d, add in zip(plan["target_z"], eyes, plan["target_d"], plan["pitch_add"])
]
poses = list(zip(places, plan["roll"], pitches, plan["yaw"]))
if plan.get("spin_at"):
    spin_through(poses, plan)
write_sequence(set_up_camera(plan, poses[0][0]), poses, plan["fps"])
in_editor.level.save_current_level()
print("frames", len(poses))
