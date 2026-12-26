"""Turns a film plan into one camera pose per frame. film.py explains the fields of a plan."""

import dataclasses

import numpy as np
from scipy.interpolate import PchipInterpolator as Curve
from scipy.ndimage import gaussian_filter1d

from intent import Viewer


def soft_step(x):
    """From 0 to 1, with a start and an end that nobody feels."""
    x = np.clip(x, 0, 1)
    return x**3 * (10 - 15 * x + 6 * x * x)


def plan_camera(film, viewer=Viewer()):
    """One camera pose per frame: smoothed, with soft footfalls and the slight unsteadiness of a hand, or none of it on a tripod.
    Whoever flies or drifts has no footfalls, and its path says how high it is: [seconds, x, y, z]."""
    walks = viewer.moves == "walks"
    eye = film.get("eye", viewer.eye_m)
    size = dataclasses.replace(viewer, eye_m=eye).size  # an ant takes the steps of an ant
    fps, hand, ease = film["fps"], film.get("hand", 1.0), film.get("ease", 0.5)
    rest = film.get("rest", 1.0 if hand else 0.0)
    path = np.array(film["path"], float)
    if path.shape[1] != (3 if walks else 4):
        raise SystemExit(f"Somebody who {viewer.moves} has a path of [seconds, x, y{'' if walks else ', z'}].")
    t = np.arange(int(path[-1, 0] * fps)) / fps

    def smooth(values, seconds):
        return gaussian_filter1d(values, seconds * fps, axis=0, mode="nearest")

    place = smooth(Curve(path[:, 0], path[:, 1:])(t), 0.9 * ease)
    speed = np.linalg.norm(np.gradient(place, 1 / fps, axis=0), axis=1)
    pace = speed / size  # as it feels to somebody of this size
    if "gaze" in film:
        yaw, target_z, target_d = hold_gaze(np.array(film["gaze"], float), t, place[:, :2])
    else:
        yaw, target_z, target_d = (smooth(line, ease) for line in glide_look(np.array(film["look"], float), t, place))
    steps = np.cumsum(pace) / fps / 0.68  # one step of a grown-up is about 0.68 m
    walking = walks * hand * gaussian_filter1d(np.clip(pace / 1.2, 0, 1), 0.3 * fps)
    rng = np.random.default_rng(7)

    def hand_tremor(seconds, degrees):
        n = gaussian_filter1d(rng.normal(size=len(t) + 400), seconds * fps)[200:-200]
        return hand * n / n.std() * degrees

    def body_drift(seconds, size):
        n = gaussian_filter1d(rng.normal(size=len(t) + 800), seconds * fps)[400:-400]
        return standing * n / n.std() * size

    sway = np.sin(np.pi * steps) * walking
    standing = rest * gaussian_filter1d(1 - np.clip(pace / 0.8, 0, 1), 0.35 * fps)  # nobody stands like a post
    weight, lean = body_drift(0.8, 0.010 * size), body_drift(0.9, 0.006 * size)  # metres: from one leg to the other, and to and fro
    breath = 0.003 * size * standing * np.sin(2 * np.pi * t / 3.7)
    side = 0.009 * size * sway + weight
    ahead = np.radians(yaw)
    pose = dict(
        x=place[:, 0] - side * np.sin(ahead) + lean * np.cos(ahead),
        y=place[:, 1] + side * np.cos(ahead) + lean * np.sin(ahead),
        bob=-0.011 * size * walking * np.cos(2 * np.pi * steps) + breath,
        yaw=yaw + hand_tremor(0.5, 0.22) + 0.12 * sway + body_drift(0.55, 0.32),
        target_z=target_z,
        target_d=target_d,
        pitch_add=hand_tremor(0.45, 0.18) + 0.1 * walking * np.cos(2 * np.pi * steps + 0.6) + body_drift(0.6, 0.22),
        roll=hand_tremor(0.7, 0.15) + 0.12 * sway + body_drift(0.9, 0.14),
    )
    print(describe_pace(t, speed, yaw, fps))
    if not walks:
        pose["z"] = place[:, 2]
    flight = film.get("spin") or {}
    if flight:
        pose |= spin_progress(flight, t)
    return {
        **{k: v.tolist() for k, v in pose.items()},
        "spin_at": flight.get("into") or flight.get("out_of"),
        "spin_near": flight.get("near", 0.3),
        "spin_along": flight.get("along"),
        "fps": fps,
        "eye": eye,
        "size": size,
        "fov": film["fov_deg"],
        "shutter": film.get("shutter", 0.5),
    }


def describe_pace(t, speed, yaw, fps):
    turning = np.abs(np.gradient(yaw, 1 / fps))
    pace = f"{np.median(speed[speed > 0.4]):.2f}" if (speed > 0.4).any() else "under 0.4"
    return (
        f"{len(t)} frames, {len(t) / fps:.1f} s, {speed.sum() / fps:.1f} m. Pace {pace} m/s, "
        f"at most {speed.max():.2f}. Fastest turn {turning.max():.0f} degrees a second, at {t[turning.argmax()]:.1f} s."
    )


def glide_look(look, t, place):
    """The eyes glide from point to point, without resting. Returns the direction, and the height and distance of what is seen."""
    seen_from = np.c_[np.interp(look[:, 0], t, place[:, 0]), np.interp(look[:, 0], t, place[:, 1])]
    toward = look[:, 1:3] - seen_from
    direction = np.degrees(np.unwrap(np.arctan2(toward[:, 1], toward[:, 0])))
    return [Curve(look[:, 0], values)(t) for values in (direction, look[:, 3], np.hypot(*toward.T))]


def spin_progress(plan, t):
    """How far the turn, the approach and the look have come in every frame. One curve from rest to rest, fastest at the cut."""
    start, peak, end = plan["from"], plan["fastest"], plan["until"]
    part = (peak - start) / (end - start)
    if not 0.2 <= part <= 0.8:
        raise SystemExit("The spin is fastest too close to one of its ends. Keep 'fastest' between a fifth and four fifths of the way.")
    a = 2.0
    b = a * (1 - part) / part  # u^a (1-u)^b is highest at a / (a + b)
    u = np.linspace(0, 1, 4001)
    speed = u**a * (1 - u) ** b
    done = np.r_[0, np.cumsum((speed[1:] + speed[:-1]) / 2)]
    done /= done[-1]
    s, middle = (np.interp((moment - start) / (end - start), u, done) for moment in (t, peak))
    if "into" in plan:
        return dict(
            spin_turn=plan["turn"] * s, spin_near_part=np.clip(s / middle, 0, 1), spin_look=soft_step((t - start) / (0.75 * (peak - start)))
        )
    return dict(
        spin_turn=plan["turn"] * (s - 1),
        spin_near_part=np.clip((1 - s) / (1 - middle), 0, 1),
        spin_look=soft_step((end - t) / (0.6 * (end - peak))),
    )


def hold_gaze(points, t, place):
    """As people look about: the eyes hold one point while the body walks past it, then the head turns to the next. Returns the same as glide_look."""
    away = points[:, None, 2:4] - place[None]  # from every place on the way to every point
    yaw, far, height = np.degrees(np.arctan2(away[..., 1], away[..., 0])), np.hypot(away[..., 0], away[..., 1]), points[:, 4]
    out = [np.unwrap(np.radians(yaw[0])) * 180 / np.pi, far[0], np.full(len(t), height[0])]
    for k in range(1, len(points)):
        u = np.clip((t - points[k - 1, 1]) / max(points[k, 0] - points[k - 1, 1], 1e-6), 0, 1)
        w = soft_step(u)
        start = np.searchsorted(t, points[k - 1, 1])
        turn = np.unwrap(np.radians(yaw[k])) * 180 / np.pi
        turn += 360 * np.round((out[0][min(start, len(t) - 1)] - turn[min(start, len(t) - 1)]) / 360)  # the short way round
        out = [out[0] * (1 - w) + turn * w, out[1] * (1 - w) + far[k] * w, out[2] * (1 - w) + height[k] * w]
    return out[0], out[2], out[1]
